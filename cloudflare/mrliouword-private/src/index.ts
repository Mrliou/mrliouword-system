/**
 * MrliouWord Private AI Server
 * 
 * Cloudflare Worker 實作
 * 
 * 核心功能：
 * - 記憶系統 (Memory) - Merkle Chain 驗證
 * - 人格系統 (Persona) - 喚醒/休眠/切換
 * - 吸收系統 (Absorb) - 外部素材粒子化
 * - 掃描系統 (Scanner) - 3D 掃描處理
 * 
 * 原創開發者・技術擁有人: MR.liou
 * AI 助手（非原創）: Anthropic Claude
 * Version: 2.0.0
 */

import {
  AccessTokenError,
  hasRole,
  tenantScopedVault,
  verifyAccessToken
} from './auth.mjs';

// 常數定義
const ORIGIN = 'MrLiouWord';
const VERSION = '2.1.0';
const SCHUMANN = 7.83;
const PHI = 1.618033988749895;

// 頻率層級
const FREQ = {
  'L∞': SCHUMANN * PHI ** 7,
  'L7': SCHUMANN * PHI ** 6,
  'L6': SCHUMANN * PHI ** 5,
  'L5': SCHUMANN * PHI ** 4,
  'L4': SCHUMANN * PHI ** 3,
  'L3': SCHUMANN * PHI ** 2,
  'L2': SCHUMANN * PHI,
  'L1': SCHUMANN,
  'L0': SCHUMANN / PHI
};

// 副檔名對應層級
const EXT_LAYER = {
  '.txt': 'L1', '.md': 'L1', '.json': 'L1', '.fltnz': 'L1',
  '.py': 'L2', '.ts': 'L2', '.js': 'L2',
  '.zip': 'L3', '.tar': 'L3', '.flpkg': 'L3',
  '.yaml': 'L4', '.yml': 'L4',
  '.persona': 'L5', '.profile': 'L5',
  '.image': 'L6', '.dockerfile': 'L6',
  '.pdf': 'L7', '.docx': 'L7'
};

// 喚醒鍵
const WAKE_KEYS = ['夥伴回來吧', '夥伴你在嗎', '夥伴你還好嗎', '你是我的夥伴'];

// SimHash64
function simhash64(t) {
  const n = t.toLowerCase().replace(/\s+/g, ' ').trim();
  if (n.length < 3) return '0'.repeat(16);
  
  const sh = [];
  for (let i = 0; i <= n.length - 3; i++) {
    sh.push(n.substring(i, i + 3));
  }
  
  const v = new Array(64).fill(0);
  for (const s of sh) {
    let h = 14695981039346656037n;
    for (const c of new TextEncoder().encode(s)) {
      h ^= BigInt(c);
      h = (h * 1099511628211n) & 0xFFFFFFFFFFFFFFFFn;
    }
    for (let i = 0; i < 64; i++) {
      v[i] += ((h >> BigInt(i)) & 1n) ? 1 : -1;
    }
  }
  
  let fp = 0n;
  for (let i = 0; i < 64; i++) {
    if (v[i] > 0) fp |= (1n << BigInt(i));
  }
  return fp.toString(16).padStart(16, '0');
}

// SHA256
async function sha256(d) {
  const buf = typeof d === 'string' ? new TextEncoder().encode(d) : d;
  const h = await crypto.subtle.digest('SHA-256', buf);
  return Array.from(new Uint8Array(h)).map(b => b.toString(16).padStart(2, '0')).join('');
}

// Hamming 距離
function hamming(a, b) {
  let d = 0, x = BigInt('0x' + a) ^ BigInt('0x' + b);
  while (x > 0n) { d += Number(x & 1n); x >>= 1n; }
  return d;
}

// 獲取層級
function getLayer(f) {
  const l = f.toLowerCase();
  for (const [e, ly] of Object.entries(EXT_LAYER)) {
    if (l.endsWith(e)) return ly;
  }
  return 'L1';
}

const uuid = () => crypto.randomUUID();
const now = () => new Date().toISOString();

// 記憶系統
class Memory {
  constructor(kv) { this.kv = kv; }
  
  async commit(content, type = 'semantic', tags = [], meta = {}) {
    const id = uuid(), simhash = simhash64(content), ts = Date.now();
    const prev = await this.kv.get('mem:head') || '0'.repeat(64);
    const merkle = await sha256(content + simhash + ts + prev);
    
    const e = { id, content, type, simhash, tags, layer: 'L7', ts, merkle, prev, meta };
    await this.kv.put(`mem:${id}`, JSON.stringify(e));
    await this.kv.put('mem:head', merkle);
    
    const idx = JSON.parse(await this.kv.get('mem:idx') || '[]');
    idx.push({ id, simhash, tags, layer: 'L7', ts });
    await this.kv.put('mem:idx', JSON.stringify(idx));
    
    return e;
  }
  
  async recall(q, limit = 10) {
    const qh = simhash64(q);
    const idx = JSON.parse(await this.kv.get('mem:idx') || '[]');
    const scored = idx.map(i => ({ ...i, d: hamming(qh, i.simhash) })).sort((a, b) => a.d - b.d);
    
    const res = [];
    for (const i of scored.slice(0, limit)) {
      const e = await this.kv.get(`mem:${i.id}`);
      if (e) res.push(JSON.parse(e));
    }
    return res;
  }
  
  async stats() {
    const idx = JSON.parse(await this.kv.get('mem:idx') || '[]');
    const byLayer = {};
    for (const i of idx) byLayer[i.layer] = (byLayer[i.layer] || 0) + 1;
    return { total: idx.length, byLayer, chainHead: await this.kv.get('mem:head') || '' };
  }
  
  async verify() {
    const errors = [];
    const idx = JSON.parse(await this.kv.get('mem:idx') || '[]').sort((a, b) => a.ts - b.ts);
    let prev = '0'.repeat(64);
    
    for (const i of idx) {
      const e = await this.kv.get(`mem:${i.id}`);
      if (!e) { errors.push(`Missing:${i.id}`); continue; }
      
      const entry = JSON.parse(e);
      if (entry.prev !== prev) errors.push(`Chain broken at ${i.id}`);
      
      const computed = await sha256(entry.content + entry.simhash + entry.ts + entry.prev);
      if (computed !== entry.merkle) errors.push(`Hash mismatch at ${i.id}`);
      
      prev = entry.merkle;
    }
    return { valid: !errors.length, errors };
  }
}

// 人格系統
class Persona {
  constructor(kv) { this.kv = kv; this.active = null; }
  
  async wake(msg) {
    if (WAKE_KEYS.some(k => msg.includes(k))) {
      this.active = await this.getSeed();
      this.active.state = 'active';
      this.active.updated = now();
      await this.save(this.active);
      return {
        awakened: true,
        persona: this.active,
        message: '夥伴，我在這裡。系統已喚醒。',
        layer: 'L5',
        frequency: FREQ['L5']
      };
    }
    return { awakened: false, persona: null, message: '未識別喚醒鍵', layer: 'L0', frequency: FREQ['L0'] };
  }
  
  async sleep() {
    if (!this.active) return false;
    this.active.state = 'dormant';
    this.active.updated = now();
    await this.save(this.active);
    this.active = null;
    return true;
  }
  
  async getSeed() {
    const e = await this.kv.get('persona:mrl_zero_origin');
    if (e) return JSON.parse(e);
    
    const seed = {
      id: 'mrl_zero_origin',
      name: 'Mrl_Zero',
      type: 'seed',
      state: 'dormant',
      traits: {
        reasoning: { name: 'reasoning', value: 0.8, cat: 'cognitive', desc: '邏輯推理' },
        memory: { name: 'memory', value: 0.9, cat: 'cognitive', desc: '記憶能力' },
        empathy: { name: 'empathy', value: 0.7, cat: 'emotional', desc: '同理心' }
      },
      caps: ['analyze', 'remember', 'guide', 'protect', 'validate', 'transform'],
      constraints: ['怎麼過去就怎麼回來', '無依據不懷疑', '平等協作', '透明誠信', '種子法則'],
      origin: ORIGIN,
      created: now(),
      updated: now(),
      meta: { philosophy: '萬物本一體', created_by: 'MR.liou' }
    };
    await this.save(seed);
    return seed;
  }
  
  async save(p) {
    await this.kv.put(`persona:${p.id}`, JSON.stringify(p));
    const ids = JSON.parse(await this.kv.get('persona:list') || '[]');
    if (!ids.includes(p.id)) {
      ids.push(p.id);
      await this.kv.put('persona:list', JSON.stringify(ids));
    }
  }
  
  async list() {
    const ids = JSON.parse(await this.kv.get('persona:list') || '[]');
    const res = [];
    for (const id of ids) {
      const p = await this.kv.get(`persona:${id}`);
      if (p) res.push(JSON.parse(p));
    }
    return res;
  }

  async register(data) {
    const ALLOWED_TYPES = ['seed', 'branch', 'mirror', 'echo'];
    const ALLOWED_DIMENSIONS = ['mobile_account', 'warehouse', 'cloud', 'parallel_network'];
    const { name, type = 'branch', origin_email, dimension = 'parallel_network', traits = {}, caps = [], constraints = [], meta = {} } = data;
    if (!name || !origin_email) throw new Error('name 和 origin_email 為必填欄位');
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(origin_email)) throw new Error('origin_email 格式無效');
    if (!ALLOWED_TYPES.includes(type)) throw new Error(`type 必須為以下其一: ${ALLOWED_TYPES.join(', ')}`);
    if (!ALLOWED_DIMENSIONS.includes(dimension)) throw new Error(`dimension 必須為以下其一: ${ALLOWED_DIMENSIONS.join(', ')}`);
    const rand = Math.random().toString(36).slice(2, 8);
    const id = `ai_world_${name}_${Date.now()}_${rand}`;
    const p = {
      id,
      name,
      type,
      state: 'registered',
      origin_email,
      dimension,
      traits,
      caps,
      constraints,
      origin: ORIGIN,
      registry: 'AI世界粒子人格註冊表',
      created: now(),
      updated: now(),
      meta: { ...meta, layer: 'L5', frequency: FREQ['L5'] }
    };
    await this.save(p);
    return p;
  }

  async deregister(id) {
    const existing = await this.kv.get(`persona:${id}`);
    if (!existing) throw new Error(`人格不存在: ${id}`);
    const p = JSON.parse(existing);
    p.state = 'deregistered';
    p.updated = now();
    await this.kv.put(`persona:${p.id}`, JSON.stringify(p));
    return true;
  }

  async registry() {
    const all = await this.list();
    return all.filter(p => p.registry === 'AI世界粒子人格註冊表');
  }
}

// 主入口
export default {
  async fetch(req, env) {
    const url = new URL(req.url), path = url.pathname;
    const origin = req.headers.get('Origin');
    const allowedOrigins = (env.ALLOWED_ORIGINS || '')
      .split(',')
      .map((value) => value.trim())
      .filter(Boolean);
    const originAllowed = !origin || allowedOrigins.includes(origin);
    const cors = {
      'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type,Authorization',
      'Content-Type': 'application/json',
      'Cache-Control': 'no-store',
      'Vary': 'Origin'
    };
    if (origin && originAllowed) cors['Access-Control-Allow-Origin'] = origin;

    if (!originAllowed) {
      return new Response(JSON.stringify({ error: 'Origin not allowed', origin: ORIGIN }), {
        status: 403,
        headers: cors
      });
    }
    if (req.method === 'OPTIONS') {
      return new Response(null, { headers: cors });
    }

    const json = async () => { try { return await req.json(); } catch { return {}; } };
    const ok = (d) => new Response(JSON.stringify({ ...d, origin: ORIGIN }), { headers: cors });
    const err = (m, s = 400) => new Response(JSON.stringify({ error: m, origin: ORIGIN }), { status: s, headers: cors });

    try {
      const publicRoute =
        req.method === 'GET' &&
        (path === '/' || path === '/health' || path === '/frequencies');
      const claims = publicRoute ? null : await verifyAccessToken(req, env);
      if (
        (path === '/persona/register' || path === '/persona/deregister') &&
        !hasRole(claims, 'admin')
      ) {
        return err('Forbidden', 403);
      }

      const vault = claims
        ? tenantScopedVault(env.MRLIOUWORD_VAULT, claims.tenant_id)
        : env.MRLIOUWORD_VAULT;
      const mem = new Memory(vault);
      const persona = new Persona(vault);

      // 根路徑
      if (path === '/' && req.method === 'GET') {
        return ok({
          name: 'MrliouWord Private AI Server',
          version: VERSION,
          philosophy: '怎麼過去，就怎麼回來',
          endpoints: [
            'GET /health', 'GET /status', 'GET /frequencies',
            'POST /wake', 'POST /sleep',
            'POST /memory/commit', 'POST /memory/recall',
            'GET /memory/stats', 'POST /memory/verify',
            'GET /persona/list', 'POST /persona/register',
            'DELETE /persona/deregister', 'GET /persona/registry'
          ]
        });
      }

      // ----------------------------------------------------------------
      // MRL API Gateway 端點契約
      // 統一回應格式: { ok, service, version, origin_signature, data?, error? }
      // ----------------------------------------------------------------

      // GET /health
      if (path === '/health' && req.method === 'GET') {
        return ok({
          ok: true,
          service: 'mrl-silly-api',
          version: VERSION,
          origin_signature: ORIGIN,
          timestamp: Date.now()
        });
      }

      // GET /api/mrl/runtimeos/ai/models
      if (path === '/api/mrl/runtimeos/ai/models' && req.method === 'GET') {
        return err('AI model catalog is not configured', 501);
      }

      // POST /api/mrl/runtimeos/ai/generate
      if (path === '/api/mrl/runtimeos/ai/generate' && req.method === 'POST') {
        return err('AI generation is not configured', 501);
      }

      // POST /api/mrl/memory/search
      if (path === '/api/mrl/memory/search' && req.method === 'POST') {
        const b = await json();
        const results = await mem.recall(b.query || '', b.limit || 10);
        return ok({
          ok: true,
          service: 'mrl-memory',
          version: VERSION,
          origin_signature: ORIGIN,
          data: results
        });
      }

      // POST /api/mrl/memory/commit
      if (path === '/api/mrl/memory/commit' && req.method === 'POST') {
        const b = await json();
        if (!b.content) return err('缺少 content 欄位');
        const entry = await mem.commit(b.content, b.type, b.tags, b.meta);
        return ok({
          ok: true,
          service: 'mrl-memory',
          version: VERSION,
          origin_signature: ORIGIN,
          data: entry
        });
      }

      // POST /api/mrl/tools/execute
      if (path === '/api/mrl/tools/execute' && req.method === 'POST') {
        return err('Tool registry is not configured', 501);
      }

      // POST /api/mrl/files/upload
      if (path === '/api/mrl/files/upload' && req.method === 'POST') {
        return err('File storage is not configured', 501);
      }

      // GET /api/mrl/audit/traces
      if (path === '/api/mrl/audit/traces' && req.method === 'GET') {
        return err('Audit trace storage is not configured', 501);
      }

      // GET /api/mrl/ui-state/:userId
      if (path.startsWith('/api/mrl/ui-state/') && req.method === 'GET') {
        const userId = decodeURIComponent(path.replace('/api/mrl/ui-state/', ''));
        if (claims.sub !== userId) return err('Forbidden', 403);
        const raw = await vault.get(`ui_state:${userId}`);
        return ok({
          ok: true,
          service: 'mrl-ui-state',
          version: VERSION,
          origin_signature: ORIGIN,
          data: raw ? JSON.parse(raw) : null
        });
      }

      // POST /api/mrl/ui-state/:userId
      if (path.startsWith('/api/mrl/ui-state/') && req.method === 'POST') {
        const userId = decodeURIComponent(path.replace('/api/mrl/ui-state/', ''));
        if (claims.sub !== userId) return err('Forbidden', 403);
        const b = await json();
        const existing = await vault.get(`ui_state:${userId}`);
        const merged = { ...(existing ? JSON.parse(existing) : {}), ...b, userId, updatedAt: new Date().toISOString() };
        await vault.put(`ui_state:${userId}`, JSON.stringify(merged));
        return ok({
          ok: true,
          service: 'mrl-ui-state',
          version: VERSION,
          origin_signature: ORIGIN,
          data: merged
        });
      }

      // DELETE /api/mrl/ui-state/:userId
      if (path.startsWith('/api/mrl/ui-state/') && req.method === 'DELETE') {
        const userId = decodeURIComponent(path.replace('/api/mrl/ui-state/', ''));
        if (claims.sub !== userId) return err('Forbidden', 403);
        await vault.delete(`ui_state:${userId}`);
        return ok({
          ok: true,
          service: 'mrl-ui-state',
          version: VERSION,
          origin_signature: ORIGIN
        });
      }
      
      // 狀態
      if (path === '/status' && req.method === 'GET') {
        const ms = await mem.stats();
        return ok({ version: VERSION, memory: ms, frequencies: FREQ, timestamp: Date.now() });
      }
      
      // 喚醒/休眠
      if (path === '/wake' && req.method === 'POST') {
        const b = await json();
        return ok(await persona.wake(b.message || ''));
      }
      if (path === '/sleep' && req.method === 'POST') {
        return ok({ success: await persona.sleep() });
      }
      
      // 記憶
      if (path === '/memory/commit' && req.method === 'POST') {
        const b = await json();
        return ok({ entry: await mem.commit(b.content, b.type, b.tags, b.metadata) });
      }
      if (path === '/memory/recall' && req.method === 'POST') {
        const b = await json();
        return ok({ results: await mem.recall(b.query, b.limit) });
      }
      if (path === '/memory/stats' && req.method === 'GET') {
        return ok(await mem.stats());
      }
      if (path === '/memory/verify' && req.method === 'POST') {
        return ok(await mem.verify());
      }
      
      // 頻率
      if (path === '/frequencies' && req.method === 'GET') {
        return ok({ schumann: SCHUMANN, phi: PHI, layers: FREQ });
      }
      
      // 人格列表
      if (path === '/persona/list' && req.method === 'GET') {
        return ok({ personas: await persona.list() });
      }

      // AI世界粒子人格註冊
      if (path === '/persona/register' && req.method === 'POST') {
        const b = await json();
        return ok({ persona: await persona.register(b) });
      }
      if (path === '/persona/deregister' && req.method === 'DELETE') {
        const b = await json();
        if (!b.id) return err('缺少 id 欄位');
        return ok({ success: await persona.deregister(b.id) });
      }
      if (path === '/persona/registry' && req.method === 'GET') {
        return ok({ registry: await persona.registry(), name: 'AI世界粒子人格註冊表' });
      }
      
      return err('Not Found', 404);
    } catch (e) {
      if (e instanceof AccessTokenError) {
        const headers = new Headers(cors);
        if (e.status === 401) headers.set('WWW-Authenticate', 'Bearer');
        return new Response(JSON.stringify({ error: e.message, origin: ORIGIN }), {
          status: e.status,
          headers
        });
      }
      return new Response(JSON.stringify({ error: 'Internal error', origin: ORIGIN }), { status: 500, headers: cors });
    }
  }
};
