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

> ## ✅ 已裁定（2026-12-08）：**擁有者選 C（雙寫）**
>
> 實作與設計見 **`docs/commerce/Mrliou_MRL_SystemB_DL580_雙寫設計_v1.md`**，
> 程式在 `tools/dl580/Mrliou_MRL_DL580_metering_dualwrite_v1.py`。
>
> **本節下面我原本建議 B 的那段論述保留不刪**（append_only）——
> 它是當時的判斷依據，不是現在的結論。
>
> 一件當時沒寫清楚、實作時才確認的事：**對稱的 C（兩邊都成功或都不寫）
> 在這個結構上做不到** —— `.jsonl` 是 append-only，寫下去無法回滾。
> 實際落地的 C 是「`.jsonl` 先寫、Postgres 緊接著寫、分歧時 `.jsonl` 為準、
> 缺口由對帳器補」。下表 C 列寫的「兩邊不一致時無法判斷誰對」這個顧慮，
> 就是用「`.jsonl` 為準」這條規則消掉的 —— 不是靠原子性消掉的。
> 詳見雙寫設計文件第一節。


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

檔案：`tools/dl580/sql/Mrliou_MRL_SystemB_metering_ledger_v1.sql`（221 行）

> **2026-12-06 修訂**：Codex 在 PR #30 指出三個缺陷，我實跑驗證後三個都成立，
> 且三個都推翻我**在 v1 初版文件與 DDL 註解裡寫下的保證**。本節已按實測改寫；
> 被推翻的原文與更正逐條列在第三-三節，不刪、不改寫歷史。

三個表：

- `mrl_systemb.metering_unit` — 計價軸與單位的參照表，seed 7 筆
- `mrl_systemb.metering_ledger` — 帳本鏡像
- `mrl_systemb.metering_ledger_malformed` — 壞行鏡像（`bytea`，因為壞行可能不是合法 UTF-8）

欄位逐條對應 `Mrliou_MRL_record_usage` 寫出的記錄：
`recorded_at` / `grantee` / `axis` / `unit` / `qty` / `environment` / `origin_signature` / `note`，
外加三個鏡像自己的欄位：

- `source_ledger_id` + `source_line_no`（**UNIQUE 成對**）—— 這一筆鏡像的身分：哪一個 `.jsonl` 的第幾行。重匯入的 idempotency 鍵就是這一對
- `source_line_sha256`（**非唯一**）—— 對 `raw_line_bytes` 算的雜湊，角色是完整性檢查（偵測位元組被改），不是身分
- `raw_line_bytes`（`bytea`）—— **原始那一行逐字保全**，也是雜湊的輸入
- `raw_line`（`jsonb`）—— **查詢用的正規化副本，不是逐字記錄**（見下）。保留它的理由仍是：日後 Metering 新增欄位，舊鏡像也查得回去
- `mirrored_at` —— 匯入時間，與 `recorded_at`（用量發生時間）分開

### 幾個刻意的選擇

- **`qty` 用 `numeric`，不用 `double precision`。** 模組全程 `Decimal`，金額不走二進位浮點；鏡像不該比正本鬆。
- **`qty` 三條約束才等於 `math.isfinite(qty) and qty >= 0`。** PostgreSQL 的 `numeric` 同時接受 `'NaN'` 與 `'Infinity'`，而 `'NaN' >= 0` 和 `'Infinity' >= 0` 都是 **TRUE**。實測覆蓋：`qty >= 0` 擋負數與 `-Infinity`（`'-Infinity' >= 0` 為 false）；`qty < 'Infinity'` 擋 `+Infinity`，**並且也擋 NaN**，因為 numeric 的排序把 NaN 排在 Infinity 之上（`'NaN' > 'Infinity'` 為 true）；`qty <> 'NaN'` 在語意上擋 NaN，是冗餘的一道，刻意保留，讓「為什麼要擋 NaN」寫在約束名上。少任何一條，鏡像就比正本寬鬆。
- **身分用位置（帳本 + 行號），不用內容雜湊。** `recorded_at` 只到秒 —— 同一 grantee／axis／unit／qty／environment／note 在同一秒內的兩筆 `sdk_call`，在 `.jsonl` 裡就是**位元組完全相同的兩行**。以雜湊當唯一鍵會讓 importer 的 `ON CONFLICT DO NOTHING` 在**首次匯入就靜默丟棄第二筆**，帳本少記一筆帳。行號是位置不是內容，位元組相同的兩行各有各的行號。
- **逐字保全用 `bytea`，不用 `jsonb`。** `jsonb` 會正規化：重排 key、去空白、**重複 key 只留最後一個**。計費帳本上這第三條最危險 —— 實測 `{"qty": 1, "qty": 99}` 存進 `jsonb` 只剩 `{"qty": 99}`，數量被悄悄改掉。所以雜湊的輸入與逐字記錄都只能是 `raw_line_bytes`。
- **軸與單位做成參照表 + FK，不做 CHECK 約束。** 日後新增單位是插一列，不是 `ALTER TABLE` —— 改 schema 會再撞到 deployment_boundary。
- **append-only 用 trigger 擋 UPDATE / DELETE / TRUNCATE，不只靠 `GRANT`。** 表的擁有者繞得過 GRANT，繞不過 trigger。
- **刻意不建的**：費率表（費率在 rate card，由權利人填；搬進資料庫會讓「未填前不得以 0 計價」散成兩處）、金額欄位（四捨五入位數與方式是權利人未定的商業決定，不預先落成 schema）、角色與 GRANT（與 DL580 既有帳號配置有關，屬擁有者）。

### 實跑驗證（沙盒，PostgreSQL 16.15）

本容器內起臨時實例實際套用，不是只寫出來。**修訂後重跑的實測輸出**（新建 `mrl_v2` 資料庫
套用，未刪除任何既有 schema 或資料）：

| # | 檢查 | 實測輸出 |
|---|---|---|
| 1 | 套用兩次 | 皆 `rc=0`，第二次全是 `already exists, skipping` → **idempotent** |
| 2 | 物件數 | `tables=3`、`units=7`、`triggers=4`、`ledger_rows=0` |
| 3 | 雜湊欄已非唯一 | `uniq_on_sha256=0`（`pg_indexes` 查無 UNIQUE on `source_line_sha256`） |
| 4 | 12 條約束，每條被**指名的**約束擋下 | 見下表 |
| 5 | 位元組相同、行號不同的兩行 | `dup_rows=2  distinct_sha256=1  bytes_identical=true` → **兩筆都進得去** |
| 6 | 同一 `(ledger, line_no)` 再插 | 被 `metering_ledger_source_identity` 擋 |
| 7 | `ON CONFLICT (source_ledger_id, source_line_no) DO NOTHING` 重匯入 | `INSERT 0 0`、`after_reimport_rows=2` → **idempotent** |
| 8 | 逐字保全 | `bytes_roundtrip_exact=true`、`jsonb_text_equals_input=false`，`jsonb_text={"qty": 1, "Mrliou_MRL_meter": "usage"}`（key 被重排、空白被去掉） |
| 9 | 雜湊可重現 | `sha256_matches=true`（DB 端 `encode(sha256(raw_line_bytes),'hex')` = 入庫值；shell 端 `sha256sum` 同值） |
| 10 | 重複 key 的資料遺失 | 輸入 `{"qty": 1, "qty": 99}` → `jsonb_kept={"qty": 99}`、`bytes_kept={"qty": 1, "qty": 99}` |
| 11 | append-only 四個 trigger | `UPDATE`／`DELETE`／兩張表的 `TRUNCATE` 全被 `LAW-2 append_only: ... 被禁止` 擋，`rows_survived=3` |
| 12 | 壞行表同一處理 | 位元組相同的兩筆壞行都進得去；重複身分被 `metering_ledger_malformed_source_identity` 擋，`malformed_rows=2` |

12 條約束逐條對應的擋下者（錯誤訊息逐條核對，不是推論）：

| 送進去的值 | 擋下它的約束 |
|---|---|
| 未知 `(axis, unit)` | `metering_ledger_axis_unit_fkey` |
| `grantee = ''` / `grantee = '   '` | `metering_ledger_grantee_not_blank` |
| `environment = ''` | `metering_ledger_environment_not_blank` |
| `qty = -1` | `metering_ledger_qty_not_negative` |
| `qty = '-Infinity'` | `metering_ledger_qty_not_negative` |
| `qty = 'NaN'` | `metering_ledger_qty_finite`（見上：NaN 排在 Infinity 之上，故兩條都違反，PostgreSQL 回報這一條） |
| `qty = 'Infinity'` | `metering_ledger_qty_finite` |
| `origin_signature = 'SomeoneElse'` | `metering_ledger_origin_signature` |
| `source_ledger_id = ''` | `metering_ledger_source_ledger_id_not_blank` |
| `source_line_no = 0` | `metering_ledger_source_line_no_positive` |
| `raw_line_bytes = NULL` | `null value in column "raw_line_bytes"` |
| `meter_name = NULL` | `null value in column "meter_name"` |

**這是沙盒 PostgreSQL 16.15 的結果。DL580 上要自己重跑一次再採信。**

### 三-三、被推翻的三個保證（誠實更正，不刪原文）

v1 初版我在 DDL 註解與本文件裡寫下三個保證，Codex 指出、我實跑證實三個都不成立：

| 我原本寫的 | 實測輸出 | 更正 |
|---|---|---|
| 「原始那一行**逐字保全**」（指 `raw_line jsonb`） | key 重排 `{"b":1, "a":2}` → `{"a": 2, "b": 1}`；`('{ "a" : 1 }'::jsonb)::text = '{ "a" : 1 }'` 為 **false**；重複 key `{"a":1,"a":2}` → `{"a": 2}`（**丟值**） | 逐字保全移到新欄 `raw_line_bytes bytea`；`raw_line` 改標為查詢用正規化副本 |
| 「讓從檔案重匯入成為 idempotent：**同一行不會變成兩筆**」（指 `source_line_sha256 UNIQUE`） | 兩行位元組相同時，`UNIQUE` 擋掉第二筆 → importer 的 `ON CONFLICT DO NOTHING` **首次匯入就靜默丟棄**第二筆 | 身分改成 `(source_ledger_id, source_line_no)`；雜湊的 `UNIQUE` 移除，欄位保留為完整性檢查 |
| 「補上同一道防線，**否則鏡像會比正本寬鬆**」（指只有 `qty <> 'NaN'`） | `'Infinity'::numeric >= 0` 為 `t`、`<> 'NaN'` 為 `t`，**實際 INSERT 成功，`qty` 存成 `Infinity`** —— 鏡像確實比正本寬鬆 | 加 `qty < 'Infinity'::numeric` |

第三條是我自己抓到 NaN 時漏掉的同一類缺陷。三條原文都留在版本歷史裡，不改寫。

## 四、連線程式：為什麼還沒寫

連線程式的形狀完全取決於第二節的裁定（A/B/C）。在那之前寫出來的任何東西都有一半要丟。

採 B 的話，要寫的是兩支，而且都極薄：

1. **匯入器**：讀 `.jsonl` → **記下每一行的行號** → 原始位元組進 `raw_line_bytes`、對它算 SHA-256 → `INSERT ... ON CONFLICT (source_ledger_id, source_line_no) DO NOTHING`。壞行進 malformed 表（同樣要帶行號）。可以重複跑。
   - 修訂後多出一件事：**`source_ledger_id` 要怎麼寫由匯入器決定**（相對路徑？加上檔案本身的內容雜湊？）。欄位本身不限制格式，但同一個檔案在不同次匯入必須給出同一個值，否則 idempotency 會失效。這是第二節裁定 A／B／C 之後要一起定的細節，不影響「連線程式還沒寫」這個狀態。
2. **報表讀取**：只 `SELECT`。表不存在就丟例外，不建表。

另外兩件要一併決定的：

- **連線憑證怎麼進去。** 不寫在程式裡、不進倉庫（CLAUDE.md：憑證絕不提交，本倉庫是 public 且有 fork）。DL580 上的選項是環境變數或 `~/.pgpass`。你偏好哪個？
- **驅動程式。** `psycopg[binary]` 是現在的標準選擇。但 deployment_boundary 說「純 Python 函式庫」，加一個 C extension 依賴算不算破壞那條邊界，請你認定。純 Python 的替代是 `pg8000`。

## 五、未改動的事項

- 未改 `modules/MRL_SystemB_CommerceLayer/` 任何一個檔（而且那些檔在源頭，本分支在投影）
- 未改 `registry/`、`.mrliou/`、既有 MIT 授權宣告
- 未在任何地方執行 DDL 與驗證查詢以外的資料庫操作。2026-12-06 重跑驗證時**新建**了一個
  測試資料庫 `mrl_v2` 來取得乾淨狀態，**沒有** `DROP` 任何既有 schema、資料庫或資料
  （依「能用隔離達成的一律不刪」）。該臨時實例與兩個測試資料庫都保留，未刪除。
- 本批交付是「設計 + DDL + 待裁定事項」，不含連線程式
