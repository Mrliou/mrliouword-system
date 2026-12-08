# SystemB 商業層 — DL580 計量雙寫設計 v1

- 擁有者裁定日：2026-12-08（帳本正本 = **C：雙寫**）
- 程式：`tools/dl580/Mrliou_MRL_DL580_metering_dualwrite_v1.py`
- 測試：`tools/dl580/tests/test_Mrliou_MRL_DL580_metering_dualwrite_v1.py`
- schema：`tools/dl580/sql/Mrliou_MRL_SystemB_metering_ledger_v1.sql`
- origin_signature: MrLiouWord

---

## 一、先講清楚：**對稱的 C 做不到**

這一節不是免責聲明，是設計的前提。

實讀源頭 main 的 `modules/MRL_SystemB_CommerceLayer/Mrliou_MRL_Metering_v1.py`
（611 行）第 242–307 行：

- `Mrliou_MRL_record_usage(...)` 以 `path.open("a")` **append 一行就回傳**
- `.jsonl` 是 append-only，LAW-2 由檔案層保證 → **寫下去無法回滾**

所以「兩邊都成功、否則都不寫」在這個結構上**不可能實作**。
任何聲稱做到的寫法都是假的。本模組實作的 C 是：

> `.jsonl` 先寫（它是 LAW-2 保護的那一份）
> → Postgres 緊接著寫（**同一個呼叫內**，不是事後批次）
> → 兩邊分歧時 **`.jsonl` 為準**
> → Postgres 漏掉的由 `Mrliou_MRL_reconcile` 補上

這仍然是雙寫（兩邊都在正常路徑上即時寫），與 B 的「事後批次鏡像」不同。
但它**不是**兩階段提交，本文件不把它寫成是。

### `strict` 的取捨

| 值 | Postgres 失敗時 | 代價 |
|---|---|---|
| `False`（**預設**） | 不拋例外，回傳值標出 `mirrored=False` 與 `mirror_error`，缺口由對帳器補 | 鏡像會暫時落後 |
| `True` | 拋 `MrliouMRLDualWriteError` | **呼叫端收到例外，但那一筆已經在 `.jsonl` 裡**（無法回滾）→ 例外**不代表沒記到用量**，很容易被誤讀成「這筆沒算到」而重送 |

預設 `False` 的理由：資料庫一斷就連計量都停擺，比鏡像暫時落後更糟。
**要改成 `True` 是擁有者的決定**，說一聲即可（`strict=` 是參數，不用改程式）。

測試第 5 項（`test_資料庫不可用_strict_True_拋例外但jsonl已經寫進去了`）
就是把這個不可回滾性寫成斷言，免得日後有人以為 `strict=True` 等於原子性。

---

## 二、怎麼知道「剛寫的那一行在哪」

生產端有三個實讀到的事實，直接決定了程式長相：

| 實讀事實 | 後果 |
|---|---|
| `Mrliou_MRL_record_usage` **不回傳行號也不回傳位移** | 要自己定位 |
| **沒有任何檔案鎖**（只靠 `"a"` 模式的 `O_APPEND`） | 併發下無法事後數行 |
| 寫入前可能先補一個分隔 `"\n"`（`_Mrliou_MRL_needs_newline_separator`） | 不能把「寫前大小」直接當位移 |

做法：包裝層鎖一個**獨立的 lock 檔**（`<帳本檔名>.mrl-dualwrite.lock`，不碰帳本檔），
在鎖內做「量大小 → 呼叫生產端 → 再量大小」，再以
`json.dumps(record, ensure_ascii=False, allow_nan=False).encode("utf-8")`
重建生產端寫出的同一串位元組（參數與生產端第 297 行逐字一致），
由前後大小差推出補了幾個位元組，得到精確位移，**再逐位元組讀回來比對**。
比不過就拋例外，不鏡像可疑資料。

> **誠實標註**：這個鎖只約束走本模組的呼叫端。
> **直接呼叫 `Mrliou_MRL_record_usage` 的程式繞得過它。**
> 那些由對帳器補 —— 測試第 8 項就是這個情境的端到端驗證。

### `source_line_no` 是**位置**，不是行序號

存的是「該行第一個位元組的 1-based 位置」（位移 + 1）。

- 行號要數整個檔案（每次寫入 O(檔案大小)），位置是 O(1) 且精確
- 第一行的位移是 0 → 位置 1，所以 schema 的 `CHECK (source_line_no >= 1)` 剛好正確
- 欄位名留著 `line_no` **不改**（schema 已驗證過，改名要整套重驗）；
  語意寫在該 SQL 的註解裡

---

## 三、不做的事（邊界）

- **不發任何 DDL。** 表不存在就拋例外。
  `registry/patterns/mrl_MRL_SystemB_CommerceLayer_v1.0.yaml` 的
  `deployment_boundary` 明文寫「不建立或變更資料庫表（LAW-1 不動）」。
  DDL 由人在 DL580 上手動套用。
- **不改、不複製生產端的驗證邏輯。** 全部走 `Mrliou_MRL_record_usage`：
  它拒絕的（qty 負數／NaN／Infinity／bool／空 grantee／未知單位／缺 environment），
  這裡一樣拒絕，而且是**同一份程式**拒絕的。它失敗 → 兩邊都沒有新資料。
  測試第 3 項對 7 種輸入逐一驗這件事。
- **不在倉庫內放任何憑證。**
- 不改 `modules/MRL_SystemB_CommerceLayer/` 任何一個檔（而且它們在源頭，本分支在投影）。

---

## 四、驅動與憑證：兩題都不用答了

### 驅動無關 —— 而且是**實測**的，不是宣稱

`psycopg`（3.x）與 `pg8000` 的 DB-API `paramstyle` 都是 `format`（`%s`），
SQL 只寫一份。`Mrliou_MRL_connect` 收一個可選的 `connect_fn`，
預設依序試 `psycopg` → `pg8000`，兩個都裝不到就大聲失敗。

測試第 10 項用 **pg8000 實跑同一份 SQL**。這一項第一次跑就抓到兩個我寫錯的地方：

1. **`pg8000` 1.31.8 的 `Cursor` 不支援 context manager** —— 原本寫
   `with conn.cursor() as cur:`，psycopg 全綠、pg8000 丟
   `TypeError: 'Cursor' object does not support the context manager protocol`。
   DB-API 2.0 本身也只保證 `close()`。→ 自己包了 `_Mrliou_MRL_cursor`。
2. 兩個驅動的結果列容器型別不同：**psycopg 回 list-of-tuple，pg8000 回 tuple-of-list**。
   本模組不依賴它（只用 `rowcount`），但自己寫查詢的人要注意。

→ 擁有者之後選哪個驅動都不用改程式，只是 DL580 上裝哪個套件的差別。
`deployment_boundary` 的「純 Python 函式庫」那條若要嚴格遵守就裝 `pg8000`；
要效能與成熟度就裝 `psycopg[binary]`。**兩條路程式都支援。**

### 憑證無關，且不經過本模組

- `psycopg` 走 libpq：DSN 裡不放密碼，libpq 自己解析 `PGPASSWORD` 或 `~/.pgpass`
- `pg8000` 不走 libpq：從 `PG*` 環境變數取值

→ **「環境變數 vs `~/.pgpass`」這一題不需要答案了**：兩個都能用，程式一行都不用改。

---

## 五、對帳器

`Mrliou_MRL_reconcile(conn, ledger_path, source_ledger_id)` 掃 `.jsonl`，
把 Postgres 缺的補上。可重複跑，idempotent（靠
`ON CONFLICT (source_ledger_id, source_line_no) DO NOTHING`）。

它補兩種缺口：

1. 雙寫時 Postgres 失敗（`strict=False` 刻意降級的那些）
2. 繞過本模組、直接呼叫 `Mrliou_MRL_record_usage` 寫進去的那些

每一行各用一個 `SAVEPOINT`：一行壞掉不會把整批交易拖掉。
JSON 解析失敗或違反 ledger 表約束的行，進 `metering_ledger_malformed`
並附失敗原因 —— 壞行留在 `.jsonl` 原處不改寫（LAW-2），
鏡像也必須能表示它們，否則「鏡像裡沒有」會被誤讀成「帳本裡沒有」。

---

## 六、實跑驗證（沙盒，**不是 DL580 實機**）

容器內 PostgreSQL **16.15**、psycopg **3.3.9**、pg8000 **1.31.8**、Python 3.13。
取得乾淨狀態的方式：**新建**測試資料庫，**沒有 `DROP` 任何既有 schema、資料庫或資料**
（append-only trigger 本來也會擋 `DELETE` / `TRUNCATE`，所以測試之間用
獨一無二的 `source_ledger_id` 隔離，不清表）。

```
16 passed
```

| # | 測試 | 驗的是什麼 |
|---|---|---|
| 1 | 正常雙寫一筆 | 兩邊都有；`raw_line_bytes` 與檔案位元組**逐位元組相同**；位置 = 1；sha256 相符 |
| 2 | 同秒同內容兩筆 | `.jsonl` 兩行、Postgres **兩列**、位置不同、雜湊相同 —— Codex 那條 finding 的端到端回歸 |
| 3 | 生產端驗證失敗 ×7 | `qty` 負數／NaN／Infinity／`True`、`grantee` 空白、`environment` 空、未知單位 → **兩邊都沒有新資料** |
| 4 | DB 不可用 + `strict=False` | 不拋；`.jsonl` 有一筆；`mirror_error` 標出原因 |
| 5 | DB 不可用 + `strict=True` | 拋例外，**但 `.jsonl` 那一筆已經在裡面**（把第一節的不可回滾寫成斷言） |
| 6 | 對帳器 | 補上第 4 項的缺口；再跑一次 `inserted=0`、`already=1`（idempotent） |
| 7 | 檔尾缺換行 | 生產端補分隔符後，位置仍精確（`size_before + 2`），兩邊對得上 |
| 8 | 繞過包裝層 | 直接呼叫生產端 → 鏡像缺那筆 → 對帳器補上 |
| 9 | 壞行 | `{"truncated"` → `malformed=1`、`inserted=0`，`raw_bytes` 原樣留存 |
| 10 | pg8000 | 同一份 SQL 在第二個驅動上實跑（抓到上面第四節那兩個錯） |

**交叉驗證**：補完稀疏 checkout 後，生產端自己的測試
（`modules/MRL_SystemB_CommerceLayer/tests/` + `modules/MRL_SystemA_ParticleLayer/tests/`）
**129 passed** —— 本模組只借用它，沒有破壞它。

> 第一次跑那套時有 7 項失敗，查清原因是**我的稀疏 checkout 只拿了 `modules/`**，
> 缺 `core/particle_dict.json`、`registry/system_registry.yaml`、
> `docs/references/licenses/chatserver-license.txt`。補上後全綠。
> 那不是程式缺陷，也不是我造成的 —— 記下來免得日後誤判。

**DL580 上要自己重跑一次再採信。** 沙盒結果不等於實機結果。

### DL580 上怎麼跑

```bash
# 前提：DDL 已由人套用過（本程式永不發 DDL）
# 驅動裝其一
pip install 'psycopg[binary]'     # 或 pip install pg8000

export MRL_SYSTEMB_REPO_ROOT=/path/to/mrliouword-system   # source_of_truth 的根目錄
export MRL_SYSTEMB_PG_DSN='host=/var/run/postgresql port=5432 user=mrl dbname=mrl'
# 密碼不放這裡：psycopg 走 libpq，用 PGPASSWORD 或 ~/.pgpass

python3 -m pytest tools/dl580/tests/ -v \
  -p no:cacheprovider
# 需另外設 MRL_DUALWRITE_TEST_SOCKDIR / _PORT / _USER，見測試檔開頭
```

---

## 七、仍要擁有者裁定的（兩項，都有可用預設值）

> ## ✅ 兩項都已裁定（2026-12-08）
>
> 1. **`strict` 預設 `False`** —— 與我下面的預設一致，程式不用改。
> 2. **`source_ledger_id`：擁有者答「都做」** —— 所以**三種寫法都做成可選**，
>    不是只挑一種。見第十節。
>
> **下面兩項的原本敘述保留不刪**（append_only）—— 它們是當時的待裁定狀態，
> 不是現在的結論。


1. **`strict` 的預設值** —— 我預設 `False`。要改 `True` 說一聲（見第一節的代價）。
2. **`source_ledger_id` 怎麼寫** —— 我預設帳本檔的檔名（`path.name`）。
   同一個檔案每次都給同一個值，所以 idempotency 成立；但如果 DL580 上有
   **不同目錄下同名的帳本檔**，它們會被當成同一本帳。
   要改成「相對於帳本根目錄的路徑」或「加上檔案內容雜湊」，說一聲
   —— 這是 `source_ledger_id=` 參數，不用改程式。

兩項都不卡進度。

---

## 八、未改動

- 未改 `modules/MRL_SystemB_CommerceLayer/` 與 `modules/MRL_SystemA_ParticleLayer/` 任何一個檔
- 未改 `registry/`、`.mrliou/`、既有 MIT 授權宣告
- 未填費率（`Mrliou_MRL_rate_card_決策資訊表_v1.md` 維持 0 價格）
- 未發任何 DDL；未 `DROP` 任何資料庫物件；臨時實例與測試資料庫全部保留
- 0 刪檔

---

## 九、2026-12-08 追加：DL580 是 Windows，我第一版寫的是 Unix-only 的程式

Codex 在 PR #31 留了兩條 finding（P1、P2），**兩條都實測成立**，而且根因同一個：
**我把 DL580 當成 POSIX 在寫**，可是 DL580 的 platform 是 `win32` ——
這件事就寫在**我自己寫的** `docs/commerce/Mrliou_MRL_移植到源頭_DL580執行指引_v1.md`
第 114 行（`hostname / platform` = `MRL-DL580` / `win32` / x64）。
不是臆測，是查我自己的文件就能查到的事實。

查證之後我又自己找到第三條同根因的問題，Codex 沒抓到。

| # | 問題 | 在 DL580 上的實際後果 |
|---|---|---|
| **P1** | 第 45 行 `import fcntl` 是**無條件**的，而 fcntl 只有 POSIX 有 | **import 就 `ModuleNotFoundError`**。雙寫與對帳一行都跑不起來，跟資料庫設定無關 |
| **P2** | 位置計算假設結尾換行是 **1 個位元組** | 生產端用 `path.open("a", encoding="utf-8")`，**文字模式、預設 newline**，Windows 上 `"\n"` 被譯成 `"\r\n"`（2 個位元組）。沒有分隔符時 `written = len + 2`，舊公式把多出來的 `\r` 誤認成「前面補了分隔符」，`offset` 偏 1 → 位元組比對失敗 → **每一筆正常雙寫都在 `.jsonl` 已經寫進去之後拋例外**，`strict=False` 也擋不住（這個 raise 在定位段，不在鏡像段） |
| **我自己查到的** | `Mrliou_MRL_scan_ledger` 只 `rstrip(b"\n")` | CRLF 檔上每一行尾端留一個 `\r`，對帳器存進 `raw_line_bytes` 與 `source_line_sha256` 的位元組**和雙寫端存的不一樣**（雙寫端存的是不含任何換行的那一行） |

### 改法

**P1 —— 鎖做成可插拔，兩個後端都是可選匯入**

`fcntl`（POSIX）與 `msvcrt`（Windows）各包一層 `try/except ModuleNotFoundError`，
取鎖時依序挑；**兩個都沒有就拋例外，不會在沒有鎖的情況下硬寫**
（沒有鎖就無法保證「量大小 → 寫 → 再量大小」不被插入，算出來的位置會是錯的，
那比拋例外糟）。Windows 用 `LK_NBLCK` 自己重試到 30 秒，不用 `LK_LOCK`
（它只重試 10 秒就放棄，錯誤也不好判斷）。

**P2 —— 不再假設換行是幾個位元組，改成實測**

舊：`separator = written - (len(line_bytes) + 1)`，只接受 0 或 1。
新：把這次 append 的那一段位元組**讀回來**，在裡面 `find(line_bytes)`。
找到就是答案（`find` 本身就是逐位元組比對），並且要求
「這一段扣掉我們那一行之後，剩下的只能是換行位元組」。
`"\n"`、`"\r\n"`、甚至生產端日後改寫法，都不用再改這裡。
「有人繞過鎖同時 append」這個偵測沒有失去 —— 改由那條 padding 檢查擋下。

**第三條 —— `rstrip(b"\r\n")`**

### 實跑驗證

| 項目 | 輸出 |
|---|---|
| 平台相容測試（新檔，**不需要 PostgreSQL**，任何機器都跑得到） | **14 passed** |
| 雙寫測試全部（新建資料庫 `mrl_dw_fix`） | **30 passed**（原 16 + 新 14） |
| flake8 `E9,F63,F7,F82` ／ complexity 10 + line 100 | **各 0** |
| 模擬 Windows：攔掉 `fcntl` 的 import 之後再 import 本模組 | **import OK**；`fcntl=None, msvcrt=None`；取鎖時大聲失敗 |
| 舊公式在 CRLF 上重算一次 | `written=62 expected=61 separator=1` → `offset` 偏 1 → 必定拋例外 |

Windows 換行那一類問題**在 Linux 上也能實跑重現** —— 直接把 `"\r\n"` 寫進檔案即可，
不需要 Windows。所以 P2 與第三條是真的被測試擋住了。

### 還是沒被驗證的那一塊（誠實標註）

**`msvcrt` 的鎖在本容器（Linux）無法執行，沒有被任何測試實跑過。**
它的正確性目前只有「照 msvcrt 的語意寫」這個程度的保證，
**必須在 DL580 實機上跑過才算數**。測試裡能證明的只有：
本平台選到的後端（Linux → fcntl）實際鎖得起來也放得開，
以及兩個後端都沒有時會大聲失敗。這一條沒有被覆蓋到，我不假裝它有。

---

---

## 十、2026-12-08 追加：三種 `source_ledger_id` 寫法，與 Windows CI

### 十-1 「都做」怎麼落地

擁有者對「`source_ledger_id` 怎麼填」答**「都做」**，所以三種寫法都在
`Mrliou_MRL_ledger_id()` 裡，由 `strategy` 挑。
挑選順序：**參數 > 環境變數 `MRL_SYSTEMB_LEDGER_ID_STRATEGY` > `filename`**。

這個欄位是匯入 idempotency 鍵的一半（schema 的
`UNIQUE (source_ledger_id, source_line_no)`），所以**同一本帳每次都要給同一個值**，
否則對帳器會把整本帳重新插一遍。三種寫法在這件事上的代價差很多，逐條寫清楚：

| strategy | 值 | 代價 |
|---|---|---|
| **`filename`**（預設） | `metering.jsonl` | 穩定、可讀、同檔同值。**不同目錄下的同名帳本檔會被當成同一本帳** |
| `relpath` | `dl580/metering.jsonl`（相對 `ledger_root`，一律 POSIX 斜線） | 同名不同目錄不會撞。**帳本根目錄搬家時值會變，idempotency 斷掉**。缺 `ledger_root` 或檔案不在它底下 → **拋例外，不默默退回檔名** |
| `filename_sha256` | `metering.jsonl@3f2a...`（檔案位元組的 sha256 前 16 字元） | **帳本是 append-only，所以每寫一筆整檔雜湊就變** → 這個 id 每寫一筆就不一樣 → 對帳器每跑一次都會用新 id 把整本帳重新插一遍。**idempotency 完全不成立** |

**`filename_sha256` 我不建議用**，它在這裡只因為擁有者要求三種都做。
它那個後果**寫成了測試斷言**（`test_filename_sha256_的後果_append之後id就變了_idempotency不成立`），
不是只寫在註解裡 —— 免得日後有人誤用。

接線方式**全部是新增具預設值的具名參數**：
`Mrliou_MRL_dualwrite_record_usage` 與 `Mrliou_MRL_reconcile` 各加
`ledger_id_strategy` 與 `ledger_root`；**`source_ledger_id` 明確給值時一律優先**，
所以既有呼叫端（含既有 16 項測試）行為一個字都沒變。

### 十-2 `tools/` 的 CI 覆蓋 ＝ msvcrt 唯一的真實執行證據

新增 `.github/workflows/mrl-dl580-tools-ci.yml`（**純新增，既有 workflow 一字未改**）。

實讀 `.github/workflows/mrliouword-sdk-ci.yml`：它的 lint 只掃
`mrliouword_agents/` 與 `modules/` → **`tools/` 先前完全沒有 CI 覆蓋**。

新 workflow 的關鍵是 `strategy.matrix.os: [ubuntu-latest, windows-latest]`：

- **`windows-latest` 上 `fcntl` 不存在、`msvcrt` 存在** → 模組會選到 msvcrt 那條鎖，
  於是第九節說「在本容器無法執行、沒有被實跑過」的那段程式，
  **在那一格會被真的執行**。
- 文字模式把 `"\n"` 譯成 `"\r\n"` 這件事也只有在真的 Windows 上才會發生，
  所以第九節 P2 的前提在那一格是**實測**而不是推論。
- `fail-fast: false` —— Linux 那格紅不要把 Windows 那格取消掉，兩格的資訊都要。
- 有一個 `Report platform and lock backend` 步驟，把 `sys.platform`、`os.linesep`、
  以及模組實際選到的 `fcntl` / `msvcrt` **印出來**，不靠推論。
- flake8 **不帶 `--exit-zero`** —— 這一支要真的會紅。
  （順帶更正我自己：既有 CI 的第二條 flake8 是 `--max-line-length=88 --exit-zero`，
  我先前回報寫成 100，門檻引用錯了；兩個長度實測都是 0，結論沒變。）

**誠實標註**：`windows-latest` 綠 **不等於 DL580 實機綠**。
它證明的是「在 Windows 上成立」。DL580 仍須自行重跑。

### 十-3 新增測試

| 組 | 檔 | 跑得到的地方 |
|---|---|---|
| 假 msvcrt 跑完 Windows 分支的控制流（重試／超時／解鎖／鎖在位移 0 的 1 個位元組） | `test_..._平台相容_v1.py` | 任何平台 |
| 本平台**真實**文字模式換行的端到端（不寫死換行幾位元組，讓平台自己決定） | `test_..._平台相容_v1.py` | 任何平台；Windows 上即 CRLF 實測 |
| 三種 `ledger_id` strategy 與各自的代價 | `test_..._帳本識別_v1.py`（新檔） | 任何平台 |

> 假 msvcrt 證明的是**我這條分支的控制流對**，**不是** msvcrt 本身的行為。
> 真正的 msvcrt 由 Windows runner 執行。這兩件事不混為一談。

### 十-4b ✅ msvcrt 終於有真實執行證據了（2026-12-08，windows-latest）

第九節寫「msvcrt 的鎖在本容器無法執行，沒有被任何測試實跑過」，
那個洞到這一刻補起來了。**CI 的 windows-latest 那一格印出來的**：

```
platform = win32
os.linesep = '\r\n'
fcntl = None
msvcrt = <module 'msvcrt' (built-in)>
```

`fcntl = None` + `msvcrt = <module ...>` → 模組**真的走了 msvcrt 那條路**。
而那一格上：

```
test_本平台選到的後端可以實際上鎖與解鎖 PASSED
```

→ **真正的 `msvcrt.locking` 在真正的 Windows 上鎖得起來也放得開。**

`os.linesep = '\r\n'` 那一格上，P2 的那組端到端測試也全過：

```
test_本平台文字模式的換行寬度是實測的不是假設的 PASSED
test_真實文字模式寫入_位置精確_無分隔符 PASSED
test_真實文字模式寫入_位置精確_檔尾缺換行要補分隔符 PASSED
test_真實文字模式連寫三筆_每一筆的位置都對得上 PASSED
test_真實文字模式寫入_對帳器掃出來的與雙寫端算的一致 PASSED
```

總計 **38 passed、16 skipped**（skip 的是需要 PostgreSQL 的那些，原因有印出來）。

**仍然要講清楚**：windows-latest 綠 **不等於 DL580 實機綠**。
它證明的是「在 Windows 上成立」。DL580 還有自己的問題（見十-5）。

### 十-5 走到這裡才發現的三件事（都不是原本計畫裡的）

Windows 那一格前後紅了三次，每一次都挖出一個真的問題：

**1. 這兩個倉庫在 Windows 上 `git clone` 根本失敗**（最嚴重）

```
error: invalid path '.github/instructions/*.instructions.md'
exit code 128
```

`git ls-files -z` 逐位元組掃出 **2 個檔名含 Windows 禁止字元**的檔：

| 路徑 | 問題字元 |
|---|---|
| `.github/instructions/*.instructions.md` | `*` |
| 倉庫根目錄的 `以下檔案的副本：…的?是…2.heic` | `?` |

投影 840 檔中 2 個、源頭 main 969 檔中**同樣那 2 個**。
→ **擁有者在 DL580 上拿不到這個倉庫。** 我寫在 DL580 執行指引裡的
那個 `git clone` 本來就跑不起來，而這件事本來會等到他真的敲下去才爆。

**我第一次的繞法（sparse-checkout）是錯的**：log 顯示 sparse 已經設定好了
（`core.sparseCheckout true`、sparse-checkout 檔已寫），`git checkout` 還是同一個錯
→ **Windows 版 git 在建立 index 項目時就拒絕這個路徑**，不是等到要建檔案才拒絕。
最後改成「Linux 那格 checkout 後把檔案當 artifact 傳給 Windows 那格，
Windows 上一行 git 都不跑」才通。

**要不要改那兩個檔名是擁有者的決定**，我沒有自行動手 ——
改名在 git 眼裡是刪除＋新增，碰到 LAW-2 NO_DELETE。
CI 的繞法只讓 CI 能跑，**沒有解決 DL580 的問題**。

**2. Windows 的 Python 標準輸出是系統代碼頁，中文會炸**

```
UnicodeEncodeError: 'charmap' codec can't encode characters in position 227-230
```

本專案的測試函式與測試檔名**是中文**。修法是 `PYTHONIOENCODING=utf-8`。
**實測更正兩點**：真正決定 stdio 編碼的是 `PYTHONIOENCODING`
（優先權高於 `PYTHONUTF8`，我第一次驗證時搞錯了，把自己強制回 cp1252）；
而且 **pytest 自己沒有炸**（它有自己的 terminal writer，38 passed 照跑），
炸的只有純 `print()`。DL580 是中文 Windows（代碼頁通常 cp950），同一個坑。

**3. sparse checkout 下倉庫根目錄的 `.flake8` 不會被簽出**

那份設定有 `extend-ignore = E501`，少了它 lint 會用預設值而紅。
處理方式是把 `.flake8` 一起帶進 artifact，**同時**把兩行超過 88 字元的行縮短
（這樣沒有設定檔也是 0）。`pytest.ini` 刻意不帶 —— 它有 `asyncio_mode = auto`，
帶了就會要求 `pytest-asyncio`。

---

### 十-4 實跑驗證

| 項目 | 輸出 |
|---|---|
| `tools/dl580/tests/` 全部（新建資料庫 `mrl_dw_r2`） | **54 passed，0 skipped** |
| 同一套在**沒有** PostgreSQL 環境變數時（模擬 CI） | **38 passed，16 skipped**，每個 skip 都印出原因 |
| flake8 `E9,F63,F7,F82` ／ complexity 10 + line 88（**不帶 `--exit-zero`**） | **各 0** |
| 公開函式 AST 比對 | 消失 **0** 個，新增 `Mrliou_MRL_ledger_id` |
| `git diff --diff-filter=D vs origin/main` | **0 刪檔** |

過程中沙盒 PostgreSQL 掛掉一次（socket 殘留、程序沒了），
重啟同一個 data 目錄後全綠。**這是環境問題，不是程式缺陷**，一併記下來，
免得日後看到那次失敗紀錄誤判。

---
