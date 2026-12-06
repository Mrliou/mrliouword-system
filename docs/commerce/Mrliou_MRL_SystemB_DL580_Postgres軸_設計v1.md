# SystemB 商業層 — DL580 PostgreSQL 軸 設計 v1

- 日期：2026-12-06
- 產出環境：Anthropic 雲端容器（**沙盒**）。所有實測數字都是沙盒結果，**不是 DL580 實機結果**。
- 依據：`dofaromg/mrliouword-system` 源頭 main `78aee2e` 上的
  `modules/MRL_SystemB_CommerceLayer/`（逐檔實讀，非憑記憶）

## 為什麼有這份文件

源頭的 `registry/patterns/mrl_MRL_SystemB_CommerceLayer_v1.0.yaml` 自己列著 pending：

```yaml
pending:
  - "私有部署軸的 DL580 PostgreSQL schema 與連線程式：待建"
  - "Phase 2 對外映射：待 registry 的 network_phase 改變才成立"
```

這份文件處理第一條。

## 一、先講一個設計上的張力（這條決定程式能怎麼寫）

同一份 registry，`deployment_boundary` 寫著：

```yaml
deployment_boundary:
  - "純 Python 函式庫；不開 port"
  - "不建立或變更資料庫表（LAW-1 不動）"
  - "計量帳本只 append，不重寫（LAW-2）"
```

**「不建立或變更資料庫表」與「要建 PostgreSQL schema」表面上互相矛盾。**

本設計的解讀與處理：矛盾是表面的，兩者可以同時成立 ——
**schema 由人在 DL580 上手動套用，函式庫永遠不發 DDL。**

- DDL 是一份獨立的 `.sql` 交付物（本批同時交付），由擁有者在 DL580 上執行。
- 函式庫只做 `INSERT` 與 `SELECT`。表不存在時**大聲失敗**，不得自己建、不得自己改。
- 這樣「不建立或變更資料庫表」約束的是程式，不是約束這個專案永遠不能有表。

若擁有者的原意是「連表都不要有」，那第一條 pending 本身就要改寫，而不是照它做。
**這點請裁定。** 本設計假設前者。

## 二、一個真正需要你裁定的分叉：誰是帳本正本

`Mrliou_MRL_Metering_v1.py` 現在的帳本是 append-only 的 `.jsonl`，LAW-2 由檔案層保證
（只 append、壞行留在原處不改寫、`allow_nan=False` 當第二道防線）。
加進 PostgreSQL 之後，正本是誰？三條路，結果差很多：

| | 方案 | 代價 |
|---|---|---|
| A | **Postgres 當正本**，`.jsonl` 退役 | LAW-2 的保證要整個搬到資料庫層；`.jsonl` 的既有帳本要遷移；資料庫壞了就沒有純文字可對帳 |
| B | **`.jsonl` 維持正本，Postgres 當鏡像**（唯讀報表用） | 多一道匯入步驟；鏡像可能落後 |
| C | 雙寫 | 兩邊不一致時無法判斷誰對 —— 對帳系統最不該有的性質 |

**本設計採 B，建議也採 B**，理由：

1. LAW-2 已經在檔案層被實作且有測試（`tests/test_commerce_layer.py` 48 項）。搬家等於重做一次保證。
2. 鏡像可以從 `.jsonl` **完整重建**，而且重建是 idempotent 的（靠 `source_line_sha256`）。壞掉就重建，不需要備份策略。
3. 純文字帳本可以用 `grep` 對帳，不需要資料庫在線。這在 DL580 單機環境是優點。
4. C 的不一致風險不值得換取的任何好處。

**若你要 A，這份 DDL 要重寫**（要加遷移、要處理既有 `.jsonl`、LAW-2 的保證點要移位）。說一聲我重做。

## 三、DDL（已交付，且已實跑驗證）

檔案：`tools/dl580/sql/Mrliou_MRL_SystemB_metering_ledger_v1.sql`（162 行）

三個表：

- `mrl_systemb.metering_unit` — 計價軸與單位的參照表，seed 7 筆
- `mrl_systemb.metering_ledger` — 帳本鏡像
- `mrl_systemb.metering_ledger_malformed` — 壞行鏡像（`bytea`，因為壞行可能不是合法 UTF-8）

欄位逐條對應 `Mrliou_MRL_record_usage` 寫出的記錄：
`recorded_at` / `grantee` / `axis` / `unit` / `qty` / `environment` / `origin_signature` / `note`，
外加三個鏡像自己的欄位：

- `source_line_sha256`（UNIQUE）—— 對 `.jsonl` 原始位元組算的雜湊，讓重匯入 idempotent
- `raw_line`（`jsonb`）—— **原始那一行逐字保全**。鏡像不得比正本少資訊；日後 Metering 新增欄位，舊鏡像也查得回去
- `mirrored_at` —— 匯入時間，與 `recorded_at`（用量發生時間）分開

### 幾個刻意的選擇

- **`qty` 用 `numeric`，不用 `double precision`。** 模組全程 `Decimal`，金額不走二進位浮點；鏡像不該比正本鬆。
- **多一條 `qty <> 'NaN'::numeric` 約束。** PostgreSQL 的 `numeric` 接受 `'NaN'`，而且 `'NaN' >= 0` 為 **TRUE** —— 只有非負約束擋不住 NaN。模組端以 `math.isfinite` 擋掉，鏡像要補上同一道，否則鏡像比正本寬鬆。
- **軸與單位做成參照表 + FK，不做 CHECK 約束。** 日後新增單位是插一列，不是 `ALTER TABLE` —— 改 schema 會再撞到 deployment_boundary。
- **append-only 用 trigger 擋 UPDATE / DELETE / TRUNCATE，不只靠 `GRANT`。** 表的擁有者繞得過 GRANT，繞不過 trigger。
- **刻意不建的**：費率表（費率在 rate card，由權利人填；搬進資料庫會讓「未填前不得以 0 計價」散成兩處）、金額欄位（四捨五入位數與方式是權利人未定的商業決定，不預先落成 schema）、角色與 GRANT（與 DL580 既有帳號配置有關，屬擁有者）。

### 實跑驗證（沙盒，PostgreSQL 16.15）

本容器內起臨時實例實際套用，不是只寫出來：

- 套用兩次皆 `rc=0`，第二次全是 `already exists, skipping` → **idempotent**
- 建出 3 個表、`metering_unit` seed **7** 筆
- 11 條約束測試：第 1 筆合法記錄 `INSERT 0 1`；第 2–11 筆全被擋，最終列數 **1**
- 每一條都由**正確的**約束擋下（錯誤訊息逐條核對）：
  `metering_ledger_qty_not_nan`、`metering_ledger_qty_not_negative`、
  `metering_ledger_grantee_not_blank`、`metering_ledger_environment_not_blank`、
  `metering_ledger_origin_signature`、`metering_ledger_axis_unit_fkey`、
  `metering_ledger_source_line_sha256_key`（重複行），
  以及 trigger 的 `LAW-2 append_only: UPDATE/DELETE/TRUNCATE ... 被禁止`

**這是沙盒 PostgreSQL 16.15 的結果。DL580 上要自己重跑一次再採信。**

## 四、連線程式：為什麼還沒寫

連線程式的形狀完全取決於第二節的裁定（A/B/C）。在那之前寫出來的任何東西都有一半要丟。

採 B 的話，要寫的是兩支，而且都極薄：

1. **匯入器**：讀 `.jsonl` → 對每一行算 SHA-256 → `INSERT ... ON CONFLICT (source_line_sha256) DO NOTHING`。壞行進 malformed 表。可以重複跑。
2. **報表讀取**：只 `SELECT`。表不存在就丟例外，不建表。

另外兩件要一併決定的：

- **連線憑證怎麼進去。** 不寫在程式裡、不進倉庫（CLAUDE.md：憑證絕不提交，本倉庫是 public 且有 fork）。DL580 上的選項是環境變數或 `~/.pgpass`。你偏好哪個？
- **驅動程式。** `psycopg[binary]` 是現在的標準選擇。但 deployment_boundary 說「純 Python 函式庫」，加一個 C extension 依賴算不算破壞那條邊界，請你認定。純 Python 的替代是 `pg8000`。

## 五、未改動的事項

- 未改 `modules/MRL_SystemB_CommerceLayer/` 任何一個檔（而且那些檔在源頭，本分支在投影）
- 未改 `registry/`、`.mrliou/`、既有 MIT 授權宣告
- 未在任何地方執行 DDL 以外的資料庫操作；臨時實例已**停止**，未刪除
- 本批交付是「設計 + DDL + 待裁定事項」，不含連線程式
