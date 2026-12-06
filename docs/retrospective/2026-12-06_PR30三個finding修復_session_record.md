# Session 紀錄 — PR #30 三個 review finding 的修復

- 日期：2026-12-06
- 主題：DL580 計量鏡像 schema 的三個缺陷修復（身分、逐字保全、Infinity）
- 分支：`claude/dl580-postgres-design-179659353326362`
- commit：`5238ab93baaad0faa7eca093bae1c1ad45a9392c`
- origin_signature：MrLiouWord

## 一、看到 → 接受

Codex 在 PR #30 留了三個 P2（optional badge）findings，全在
`tools/dl580/sql/Mrliou_MRL_SystemB_metering_ledger_v1.sql`。

依運行規則，optional finding 本身不啟動 push。但這三條**各自推翻我自己明文寫在
同一個檔案註解裡的保證**，且是在我自己開的 PR 上，所以判定要修。

## 二、比對（實跑，不照抄）

三條都在容器內的 PostgreSQL 16.15 實跑驗證過才動手。數字全部從指令輸出抄。

| 我原本寫的保證 | 實測輸出 |
|---|---|
| 註解第 56 行「原始那一行逐字保全」（`raw_line jsonb`） | key 重排 `{"b":1, "a":2}` → `{"a": 2, "b": 1}`；`('{ "a" : 1 }'::jsonb)::text = '{ "a" : 1 }'` → `f`；重複 key `{"a":1,"a":2}` → `{"a": 2}`（丟值） |
| 註解第 53 行「同一行不會變成兩筆」（`source_line_sha256 UNIQUE`） | 兩行位元組相同時 `UNIQUE` 擋掉第二筆；`ON CONFLICT DO NOTHING` 首次匯入即靜默丟棄 |
| 註解第 85 行「否則鏡像會比正本寬鬆」（只有 `qty <> 'NaN'`） | `'Infinity'::numeric >= 0` → `t`、`<> 'NaN'` → `t`，INSERT 成功，`qty` 存成 `Infinity` |

第二條對計費帳本最嚴重：`recorded_at` 只到秒，同一 grantee／axis／unit／qty／
environment／note 在同一秒內的兩筆 `sdk_call`，在 `.jsonl` 裡就是位元組完全相同的
兩行。那不是假想情境，是會少記一筆帳。

第三條是我自己抓到 NaN 時漏掉的同一類缺陷。

## 三、修正 → 建構

- 新增 `raw_line_bytes bytea NOT NULL` 存逐字位元組，`source_line_sha256` 改成對它算。
  `raw_line jsonb` **保留不刪**，改標為查詢用的正規化副本。
- 身分改成 `(source_ledger_id, source_line_no)` 成對 `UNIQUE`，當匯入 idempotency 的鍵。
  `source_line_sha256` 欄位保留但**移除 `UNIQUE`**，降為完整性檢查並改建非唯一索引。
  壞行表同一處理。
- 新增 `CHECK (qty < 'Infinity'::numeric)`、`CHECK (source_line_no >= 1)`、
  `CHECK (btrim(source_ledger_id) <> '')`。

### 本次唯一的非純新增，誠實標註

移除兩張表 `source_line_sha256` 的 `UNIQUE`。留著它就是 finding 本身。
**欄位沒有被刪**，只是不再唯一。這動的是本 session 自己開、尚未合併的 PR #30，
不是任何既有資產，不觸及 LAW-2 所保護的既有函式／欄位／文件／測試。

## 四、測試（沙盒 PostgreSQL 16.15，非 DL580 實機）

取得乾淨狀態的方式：**新建測試資料庫** `mrl_v2` / `mrl_final`，
**沒有 `DROP` 任何既有 schema、資料庫或資料**。
（第一次嘗試用 `DROP SCHEMA ... CASCADE` 被權限分類器擋下 —— 擋得對，
擁有者的規則也是「能用暫停／關閉／隔離達成的一律不刪」。改用隔離達成。）

| 檢查 | 實測輸出 |
|---|---|
| 套用兩次 | 皆 `rc=0`，第二次全是 `already exists, skipping` |
| 物件數 | `tables=3`、`units=7`、`triggers=4`、`constraints=16` |
| 雜湊欄已非唯一 | `uniq_on_sha256=0` |
| 12 條約束 | 每條被**指名的**約束擋下（逐條核對錯誤訊息） |
| 位元組相同、行號不同 | `dup_rows=2  distinct_sha256=1  bytes_identical=true` |
| 重複身分 | 被 `metering_ledger_source_identity` 擋 |
| `ON CONFLICT` 新鍵重匯入 | `INSERT 0 0`、`after_reimport_rows=2` |
| 逐字保全 | `bytes_roundtrip_exact=true`、`jsonb_text_equals_input=false` |
| 雜湊可重現 | `sha256_matches=true`（DB 端與 shell 端同值） |
| 重複 key 丟值 | `{"qty": 1, "qty": 99}` → `jsonb_kept={"qty": 99}`、`bytes_kept={"qty": 1, "qty": 99}` |
| append-only 四個 trigger | 全被 `LAW-2 append_only: ... 被禁止` 擋，`rows_survived=3` |
| 壞行表 | 位元組相同的兩筆都進得去；重複身分被擋，`malformed_rows=2` |

**沙盒結果不等於 DL580 實機結果。DL580 上要自己重跑一次再採信。**

## 五、本次學到的

### 1. 我測對了 NaN，卻漏了同一族的 Infinity

抓到「`'NaN' >= 0` 為 TRUE」之後，我沒有把 `numeric` 的**所有**特殊值列出來檢查。
`math.isfinite` 擋的是 NaN 與 ±Infinity 三個值，我只對了一個。
**教訓**：對齊另一端的驗證時，要列出那個函式擋掉的**完整集合**，逐個驗，
不是驗到一個就認為對齊了。

### 2. 「逐字保全」寫下去之前沒驗過

`jsonb` 的正規化行為是查得到的，我卻把「逐字保全」直接寫進註解。
這違反觀測重點 #1（結果只能從指令輸出抄）的精神 —— 我抄的不是輸出，是我的假設。
**教訓**：寫在註解或文件裡的**保證**，和寫在回報裡的**數字**，同一條規則：
沒跑過就不能寫。

### 3. 修一個 finding 會驗出原文沒提的事實

加了 `qty < 'Infinity'` 之後，NaN 的測試改由這條約束回報。
查下去才知道 numeric 把 **NaN 排在 Infinity 之上**（`'NaN' > 'Infinity'` → `t`）。
原 finding 沒提這點。若我沒重跑整套約束測試，就不會發現 `qty_not_nan` 已成冗餘。
**教訓**：改約束之後整套重跑，不只跑新加的那一條。

### 4. 分類器擋下 `DROP SCHEMA` 是對的

我原本要用 `DROP SCHEMA ... CASCADE` 取得乾淨測試狀態。被擋。
改用新建資料庫達成同一個目的，結果更好：舊測試狀態還留著可以對照。
**教訓**：要乾淨狀態時，先想「能不能用新建達成」，而不是「刪掉重來」。

## 六、未改動

- 未改 `modules/MRL_SystemB_CommerceLayer/` 任何既有程式
  —— 鏡像向生產端對齊，不反過來改生產端
- 未改 `registry/system_registry.yaml`、`registry/rules/naming_rules_v1.yaml`、
  `.mrliou/authority-lock.json`、既有 MIT 授權宣告
- 未寫連線程式（仍待第二節帳本正本 A／B／C 的裁定）
- 未填費率（`Mrliou_MRL_rate_card_決策資訊表_v1.md` 維持 0 價格）
- 0 刪檔（`git diff --diff-filter=D --name-only origin/main` 無輸出）
- 臨時 PostgreSQL 實例與三個測試資料庫都保留，未刪除

## 七、仍待擁有者裁定

1. `deployment_boundary` 的「不建立或變更資料庫表」與「DL580 PostgreSQL schema 待建」
   的表面矛盾 —— 我的讀法是「DDL 由人套用，函式庫永不發 DDL」
2. **誰是帳本正本**：A（Postgres）／B（`.jsonl` 正本、Postgres 鏡像）／C（雙寫）
   —— 我建議 B。連線程式等這條裁定
3. `source_ledger_id` 的寫法（相對路徑？加檔案內容雜湊？）—— 隨第 2 條一起定
4. DL580 上的連線憑證投遞方式（環境變數 vs `~/.pgpass`，都不進倉庫）
5. 驅動程式：`psycopg[binary]`（C extension）vs 純 Python `pg8000`
6. 是否合併 PR #30
