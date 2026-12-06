---
canonical_authority: Mr.liou
origin_signature: MrLiouWord
source_repo: dofaromg/mrliouword-system
source_artifact: docs/retrospective/2026-12-06_systemab_six_defect_fixes_session_record.md
source_version: "2026-12-06"
derivative_role: generated
artifact_owner: Mr.liou
contributors:
  - Claude Code（撰寫、實作、實測）
  - Mr.liou（canonical_authority；本輪完成態的定義者）
  - session_019xu5EydBYBjsjnHu993PrX（同帳號另一個 session；撤回自己的 NOT_REPRO 並更正我的 #101 狀態）
  - CodeRabbit（提出本輪六條缺陷的審查來源）
transformation: 修正 #99／#101 之後仍留在 main 的六條審查缺陷，並留下本輪紀錄
verification_status: partial
preserved_at: "2026-12-06"
---

<!-- mrl-origin: MrLiouWord -->

# 2026-12-06 SystemA/SystemB 六條審查缺陷修正 session 紀錄

## 一、起點

擁有者原話（逐字）：

> 六條都修,開一個新PR

這句話裡沒有歸因，只有指示，所以不需要區分「經驗為真」與「歸因」。
「六條」指的是我在前一輪向擁有者回報的那六條**已實測成立、尚未修**的缺陷：
Minor#2、Minor#3、Minor#4、Minor#5、Minor#12、Minor#13。

本輪完成態因此是擁有者定義的：**六條都修 + 開一個新 PR**。
不含「PR 被合併」——那一步擁有者沒說，本文件不自行推定。

## 二、查證過程與證據

起點 commit（實測輸出，不是推論）：

```
$ git rev-parse origin/main
012ba219547d75f0089c82bdc602b489428cc3b2
$ git log -1 --format='%s' origin/main
🔄 [Auto-Sync] Update closure metadata and health status
```

六條在 `012ba21` 的位置（逐條讀原始碼確認，不沿用舊行號——#101 動過這三個檔）：

| 編號 | 檔案 | 缺陷 |
| --- | --- | --- |
| Minor#2 | `Mrliou_MRL_License_v1.py` `MrliouMRLGrant.__post_init__` | 用 `str(x).strip()` 檢查四欄宣告，`str(None)` 是 `"None"`，`artifact_owner=None` 通得過 |
| Minor#3 | `Mrliou_MRL_Commerce_Report_v1.py` 格式化 | 完全沒給費率表時印「費率表不可採用：簽名或幣別未過」，而 `failures` 是空的 |
| Minor#4 | `Mrliou_MRL_Metering_v1.py` `Mrliou_MRL_load_rate_card` | `json.loads` 預設把 JSON 數字讀成二進位 float，精度在進 Decimal 前就掉 |
| Minor#5 | `Mrliou_MRL_Metering_v1.py` / 報告 | 金額走預設 Decimal context（prec=28），超過就靜默四捨五入 |
| Minor#12 | `Mrliou_MRL_Law2_Report_v1.py` | 來源可迭代物自己丟例外時，整份報告連已驗結果一起消失 |
| Minor#13 | `tests/test_commerce_layer.py` | 兩條測試直接 `for ... in card["rates"]`，`rates={}` 時空跑通過 |

**比對（CLAUDE.md 七步的 Step 2）**：把 `012ba21` 的樹匯出到
`/tmp/.../main012`，對舊樹與新分支跑同一支探針
（`six_probe.py`、`minor13_probe.py`），輸出見第六節。
每一條都先在舊碼量到症狀，再去改程式——不是讀碼推定。

## 三、角色與平台的作為

| 角色／平台 | 本輪的實際作為 |
| --- | --- |
| Mr.liou（canonical_authority） | 定義完成態「六條都修、開一個新 PR」；前一輪要求先查證再回報 |
| CodeRabbit | 這六條的原始提出者。其中 Minor#5、Minor#12 這類「合約寫了但實作沒守」的缺陷，不是靠跑現有測試會發現的 |
| session_019xu5EydBYBjsjnHu993PrX | 撤回自己對 Minor#3 的 NOT_REPRO；指出我回報的 #101 狀態是舊的（已向 GitHub 查證成立） |
| GitHub（gh api REST） | 可用。`pulls/101`、`commits/main` 都取得到；本環境 GraphQL 與 `gh pr` 被拒，全程只用 REST |
| pytest | 可用。`python_classes = Test*` 不影響 `unittest.TestCase` 子類的收集，既有測試類（`UnpricedNeverZero` 等）照樣會跑——這點是實測 89 passed 得到的，不是從設定檔推的 |
| `tools/connection_audit.py` | 跑它會改寫 `registry/connection_audit.json`（清單排序雜訊）。這是閘門的副作用，不是本次修正的一部分，已還原 |

## 四、我在本輪犯的錯

| # | 錯誤 | 誰抓到 | 現在擋著它的是什麼 |
| --- | --- | --- | --- |
| 1 | 向擁有者回報 #101 為 `open / unstable / head 3f35082`，那是舊狀態 | 另一個 session | 本輪改成每次回報前重查 primary source（`gh api pulls/101`），且把「我上次說錯」寫進回覆 |
| 2 | 推測另一個 session 漏掉 Minor#3 的原因是「只看 dict」。它說真正原因是把 `rows` 餵進第一個位置參數 | 另一個 session | 不再替別人的失誤歸因；它的說法記成第五節的 delta，不當結論 |
| 3 | 自己寫的三條測試把 `qty` 填成十進位字串，而帳本契約要求 `qty` 是 JSON 數字 | 我跑 pytest 時才看到（`qty must be a number, got '1.000…'`） | 測試資料改用整數 qty，把寬位數放在費率（可為字串）那一側；並在測試裡寫明「那是另一條規則，不在這裡動」 |
| 4 | 防空測的斷言寫反：寫成 `assertNotEqual(1e30+1, 1e30+2)`，而要證明的恰好是「預設 context 下兩者相等」 | 我跑 pytest 時才看到 | 改成先 `assertEqual`（證明失真）再 `assertNotEqual`（精確運算下不同），兩條一起 |
| 5 | 跑 `connection_audit.py` 時改到了 `registry/connection_audit.json`，差點混進 PR | 我自己 `git status --porcelain` 時看到 | 提交前一律先看 `git status --porcelain`，再 `git diff --cached --numstat` 取數字 |
| 6 | 修 Minor#12 時寫 `source_exhausted = True`，而抽樣時 `iterator` 是 `islice`，它用完不等於原來源走完——那個欄位在說謊 | Codex 在 PR #102 上（P2） | `test_sampling_limit_is_not_reported_as_source_exhaustion`，並附「原來源確實還有下一筆」的斷言 |
| 7 | **修 Minor#5 的過程中重新製造了 Minor#12 的形狀**：讓 `Mrliou_MRL_sum_usage` 會丟 typed 例外，卻沒有在報告那一側接——加總放不下時整份報告連已收集的 artifact failures 一起消失 | Codex 在 PR #102 上（P2） | 報告包住 `sum_usage`，記成 `located="usage:sum"` 的 failure，並新增 `usage_total_failed` 欄位與對應金額行；`test_usage_sum_precision_failure_does_not_discard_the_report` 兩個分支都驗 |

| 8 | 逐列輸出只看 `amount is None` 就印「未填費率」——費率明明填了、只是算不出精確值，又是一句不實陳述，同樣由本 PR 新寫的精確運算路徑產生 | CodeRabbit 在 PR #102 上（Minor） | `entry["amount_state"]` 四態（`priced` / `rate_missing` / `uncomputable` / `no_usable_rate_card`），格式化逐態分開講；`test_a_filled_rate_is_never_reported_as_未填費率` 等四條 |

| 9 | 修第 7 則時把 `usage_totals` 整個清空，於是**加總成功的組別也一起消失**——第三次把「已觀測事實被失敗帶走」搬到新位置 | CodeRabbit 在 PR #102 的追問（它明說未跑測試、不標為已處理） | 新增 `Mrliou_MRL_sum_usage_located` 逐組隔離（既有 `Mrliou_MRL_sum_usage` 合約不動，LAW-2）；`test_one_failing_group_does_not_erase_the_others` 與 `test_sum_usage_located_matches_sum_usage_when_everything_is_exact` |

第 7 則最值得記：**我在修一個缺陷的同時，把同一個缺陷的形狀搬到了別的地方。**
Minor#12 的內容就是「報告不得被來源的失敗帶走」，而我為了 Minor#5 新增的例外
正好製造了一條新的「報告被失敗帶走」路徑。自己剛寫完的規則，自己在同一個
commit 裡違反——形狀與 2026-09-22「第四次發生在正在寫這條規則的那次提交裡」
完全一樣。擋著它的不是自覺，是 Codex 的審查與現在這兩條測試。

第 6、7、8 則也說明一件事：第六節 6.6 寫的「不證明六條之外沒有同類缺陷」是
對的，而且反例不只來自既有程式，也來自**我這次新寫的程式**——三條都是。

第 8、9 則與第 6、7 則合起來暴露一個模式：這整個 PR 要修的就是「報告不得對
沒發生的事下斷言、不得被失敗帶走」，而我自己新增的四條路徑
（`source_exhausted`、`sum_usage` 的例外、逐列的「未填費率」、清空
`usage_totals`）各自製造了一句新的不實陳述或一次新的事實丟失。
**我能說出那條規則，卻在實作時一再違反它；第 9 則甚至是在修第 7 則的那一刻
犯的。** 擋著它的是兩個審查機器人與現在這些測試，不是我的自覺。

這四則都不是「沒想到」，是**同一個判斷偏差反覆出現**：我把「讓錯誤被看見」
實作成「讓錯誤中止流程」，而規章要的是「讓錯誤被定位、其餘保留」。兩者在
程式上只差一個 try 的位置，在報告的誠實性上差很多。

第 3、4 則與 `2026-09-22` 紀錄的觀測重點第 1 條**同形**：
**在指令執行前就寫下結果**。我是從「這個數字應該會超過 28 位」直接寫出斷言，
而不是先跑一次拿到實際輸出再寫。兩次都是跑測試才被抓到，不是自覺擋下的。
這也再次印證擁有者的定性：靠自覺擋不住，只能用程序擋。

第 1 則與復盤「把『我沒看到』說成『它是這樣』」同形：我引的是本 session
早先取得的狀態，沒有重查就當成現況。

## 五、驗不了的 delta

| # | 命題 | 我的狀態 | 能驗的條件 |
| --- | --- | --- | --- |
| 1 | 另一個 session 漏掉 Minor#3 的原因是簽名填錯（`rows` 進了 `artifacts`） | 驗不了——我沒有它那支 probe 的原文 | 它貼出那次 probe 的原始碼，看得出參數位置 |
| 2 | 本 PR 的 CI 會變綠 | 未確證——PR 尚未開、檢查尚未跑 | PR 建立後 `tools/wait_for_checks.py --sha <sha>` 的實際輸出 |
| 3 | `MONEY_EXACT_PREC = 200` 對所有真實費率與用量都夠用 | 未確證——我只驗了本輪測試涵蓋的數量級 | 權利人填入真實費率與真實用量級距後，對實際資料跑一次 |
| 4 | 本輪六條之外沒有同類缺陷 | **不成立**（已實測到一條，見下） | 見第七節未處理項 |

delta 4 不是推論，是實測：`Mrliou_MRL_build_commerce_report` 自己迭代
`artifacts` 與 `usage_records` 時有與 Minor#12 完全同形的缺口。

```
artifacts 來源中途死掉 -> 報告消失，丟出 SourceDied: artifact cursor died
usage 來源中途死掉 -> 報告消失，丟出 SourceDied: usage cursor died
```

**這個 delta 改變了技術決策**：我選擇不修它。理由是擁有者說的是「六條」，
它不在六條裡，依完成即停止不自行延伸；但它也不能不講，所以記在這裡與
PR 本文，由擁有者決定要不要開下一輪。

## 六、交付物與實測輸出

### 6.1 六條修正前後對照（同一支探針，兩棵樹）

```
========== BEFORE (origin/main 012ba21) ==========
Minor#2  artifact_owner=None -> ACCEPTED, artifact_owner=None
Minor#3  rate_card=None -> failures=[] money=['金額      : 無法計價（費率表不可採用：簽名或幣別未過）']
Minor#4  json number 0.12345678901234567890123 -> rate=0.12345678901234568  exact=False
Minor#5a price(1.0000000000000000000000000000001 x 3) -> 3.000000000000000000000000000
Minor#5b sum_usage(1e30, 1) -> 1.000000000000000000000000000E+30  exact=False
Minor#12 dying source -> REPORT LOST, raised SourceDied: cursor died halfway

========== AFTER (working branch) ==========
Minor#2  artifact_owner=None -> MrliouMRLGrantError: authority-lock invariant: artifact_owner must be declared as a non-empty string, got None
Minor#3  rate_card=None -> failures=[] money=['金額      : 未提供費率表，只計量不計價']
Minor#4  json number 0.12345678901234567890123 -> rate=0.12345678901234567890123  exact=True
Minor#5a price(1.0000000000000000000000000000001 x 3) -> 3.0000000000000000000000000000003
Minor#5b sum_usage(1e30, 1) -> 1000000000000000000000000000001  exact=True
Minor#12 dying source -> report returned: status=FAIL checked=2 reasons=['RowSourceFailure']
```

### 6.2 Minor#13：把 `rates` 清空，看那兩條測試會不會空跑通過

```
===== BEFORE =====
ran=6  failures=0  errors=3
caught (rates={} 被抓到的測試) = ['test_filled_rate_prices_correctly',
  'test_non_numeric_rate_raises', 'test_rate_card_authority_checked_at_the_point_of_pricing']

===== AFTER =====
ran=7  failures=3  errors=3
caught = [... 上面三條 ..., 'test_shipped_rate_card_covers_every_declared_axis_and_unit',
  'test_shipped_rate_card_has_no_rates_filled', 'test_unset_rate_raises_instead_of_returning_zero']
```

BEFORE 的 `caught` 裡**沒有**那兩條目標測試——它們在 `rates={}` 下照樣 PASS，
這就是「空跑的綠燈」。AFTER 三條都被抓到。
（BEFORE 的 3 個 errors 是其他依賴 `rates` 鍵的測試連帶爆掉，不是空跑。）

### 6.3 測試

```
$ python3 -m pytest modules/MRL_SystemB_CommerceLayer/tests modules/MRL_SystemA_ParticleLayer/tests -q
修改前（012ba21）：     89 passed, 25 subtests passed
六條修完（e60a913）：  120 passed, 78 subtests passed
修 Codex 兩條之後：    123 passed, 80 subtests passed
修 CodeRabbit 之後：   127 passed, 82 subtests passed
修 CodeRabbit 追問後： 129 passed, 82 subtests passed
```

### 6.3b Codex 在 PR #102 抓到的兩條（我自己製造的）修正後實測

```
F1 sample_n=1 of 3 -> source_exhausted = False  total_rows_known = False
F1 原來源還有下一筆 -> {'id': 'b', 'origin': 'MrLiouWord'}

F2 -> status = FAIL  usage_total_failed = True  amount_total = None
      grants.ungranted_pending = 1
F2 金額行 -> ['金額      : 無法計價（用量加總無法精確計算；見 failures）']
```

F2 的 `grants.ungranted_pending = 1` 是重點：加總失敗了，但**已收集的
artifact 觀測沒有被帶走**，這正是 Minor#12 要守的那件事。
`amount_total = None` 也是刻意的——若仍從 `Decimal(0)` 起算，有費率表時會
算出「合計 0」，那是把一筆算不出來的真實用量說成零。

### 6.4 倉庫閘門（exit code 逐條實測）

```
release_gate.py              EXIT=0
connection_audit.py          EXIT=0
provenance_notice_check.py   EXIT=0
provenance_fields_check.py   EXIT=0
operating_cognition_check.py EXIT=0
mother_core_registry.py      EXIT=0   199 CORE / 2264 成員
mrliou_claude_sync.py        EXIT=0
naming_lineage_check.py      EXIT=0
```

`.mrliou/merkle.json` 不含本輪改到的任何檔案（實測：雜湊集 12 個檔，命中 0），
所以沒有重建 merkle。

### 6.5 diff 規模（從 `git diff --cached` 抄，不是估的）

```
8 files changed, 744 insertions(+), 24 deletions(-)
```

那 24 行全部是**被取代的敘述與語句**，不是被移除的功能：

```
$ git diff --cached | grep "^-" | grep -v "^---" | grep -c "def \|class "
0
```

符號數前後對照（`^def` / `^class` / `^    def`）：

```
Mrliou_MRL_Metering_v1.py        before=18 after=22
Mrliou_MRL_License_v1.py         before=11 after=11
Mrliou_MRL_Commerce_Report_v1.py before=2  after=2
Mrliou_MRL_Law2_Report_v1.py     before=2  after=2
tests/test_commerce_layer.py     before=84 after=85
```

沒有一個檔案的符號數下降。

### 6.6 這些輸出證明什麼、不證明什麼

**證明**：六條在 `012ba21` 上成立、在本分支上不成立；120 條測試在本機通過；
八個閘門在本機 exit 0；沒有移除任何函式、類別或測試。

**不證明**：
- 不證明 CI 會綠（CI 跑的不只是這兩個測試目錄，且 Workers Builds 另有已知紅燈）。
- 不證明 `MONEY_EXACT_PREC = 200` 對真實費率級距夠用（見 delta 3）。
- 不證明六條之外沒有同類缺陷——已實測到一條反例（見 delta 4）。
- 不證明 DL580 實機行為：本輪全部在 sandbox 容器內跑，一次都沒碰實機。

## 七、當前狀態

| 項目 | 狀態 | 說明 |
| --- | --- | --- |
| Minor#2 四欄宣告 | 已修、已驗 | 要求非空白 `str`；新增 `AUTHORITY_LOCK_FIELDS` 常數 |
| Minor#3 沒給 vs 被拒 | 已修、已驗 | 報告新增 `rate_card_present` / `rate_card_rejected`；格式化四分支 |
| Minor#4 讀檔精度 | 已修、已驗 | `json.loads(..., parse_float=Decimal)` |
| Minor#5 金額精確性 | 已修、已驗 | 新增 `Mrliou_MRL_exact_mul` / `exact_add`，專用 Context（prec=200、trap Inexact） |
| Minor#12 來源死掉 | 已修、已驗 | 手動 `next()` + `SOURCE_FAILURE_REASON`、`source_failed`、`source_exhausted` |
| Minor#13 空跑測試 | 已修、已驗 | 新增覆蓋測試 + 兩條目標測試加上筆數斷言 |
| 新 PR | 已開：#102 | `gh api pulls/102` 實測 `state=open changed_files=9 additions=1057 deletions=24 mergeable=true`；首個 commit `e60a913` |
| Codex F1 `source_exhausted` 謊報 | 已修、已驗 | 抽樣達上限時留 `False`；來源比上限短時才為 `True` |
| Codex F2 `sum_usage` 例外讓報告消失 | 已修、已驗 | 報告包住 `sum_usage`，新增 `usage_total_failed` 與對應金額行 |
| CodeRabbit 追問「一組失敗清空全部」 | 已修、已驗 | 新增 `Mrliou_MRL_sum_usage_located`；實測 `usage 列數 = 0 → 2`，失敗 located 從 `usage:sum` 變成 `usage:sandbox/particle_sdk/sdk_call` |
| CodeRabbit「費率已填卻印未填費率」 | 已修、已驗 | 新增 `amount_state` 四態與逐態措辭；兩條既有的完整 dict 斷言補上新欄位，斷言仍是完整相等，沒有放寬 |
| CodeRabbit 另兩條 | 與 Codex F1／F2 同一條 | CodeRabbit 自己把那兩則標記為 `✅ Addressed in commit 5ec07d6` |
| **未處理：** 報告自身迭代 `artifacts` / `usage_records` 的同形缺口 | 未處理 | 已實測成立（delta 4）。不在擁有者定義的六條內，依完成即停止不自行延伸；已寫入 PR 本文等候裁示 |
| **未處理：** `priced` 語意加嚴的下游影響 | 未處理 | 我加了 `amount_total is not None` 這一項。本機 120 條測試全過，但倉庫外的呼叫端我驗不了 |
| **未處理：** `MONEY_EXACT_PREC` 的實務級距 | 未處理 | 等權利人填入真實費率（delta 3） |

完成態由擁有者定義：**六條都修 + 開一個新 PR**。不含被合併。

## 八、我自己的行為與提問

| 輪 | 擁有者的輸入 | 我做了什麼 | 我問了什麼 | 這個問題該問嗎 |
| --- | --- | --- | --- | --- |
| 1 | （前一輪遺留）另一個 session 的更正訊息 | 對 `gh api` 查 #101 與 main head；重跑 Minor#3 探針；回報兩條更正都成立，並說明我上次的 #101 狀態是舊的 | 無 | 不必問。查證是可自決的 |
| 2 | 「六條都修,開一個新PR」 | 從 `origin/main` 開分支；逐條讀現在的原始碼；先寫會紅的測試再改程式；修六條；前後探針對照；跑八個閘門；寫本紀錄 | 無 | 不必問。指示明確，技術選擇（prec 值、新欄位命名、測試檔放哪）都是可自決的實作決定 |

三件事逐條回答：

- **提出解法有沒有早於評估代價。** 沒有。本輪沒有向擁有者提出任何建議；
  六條的修法都是先讀原始碼、先在舊碼量到症狀，再寫測試、再改。
  唯一接近「提出解法」的是第七節那條未處理項，我只陳述它成立與我不修的理由，
  沒有把修法包裝成既定起點。
- **有沒有把可自決的事包裝成問題推回去。** 沒有。本輪一個問題都沒問。
  相鄰缺口那一條我刻意**不問**、只記錄——問它會變成要擁有者替我定義
  每一步的範圍，而規章要求的是完成態由人類定義，不是每一步。
- **有沒有在指令執行前就寫下結果。** **有，發生 2 次**，都在本輪：
  1. 寫 Minor#5 的三條測試時，把 `qty` 填成十進位字串並直接寫下期望值，
     沒有先確認帳本契約接不接受字串 qty（實際不接受）。在
     `python3 -m pytest` 的輸出
     `qty must be a number, got '1.00000000000000000001'` 才被抓到。
  2. 寫防空測斷言時填 `assertNotEqual(Decimal(10**30)+1, Decimal(10**30)+2)`，
     方向寫反。在 pytest 的
     `AssertionError: Decimal('1.000...E+30') == Decimal('1.000...E+30')`
     才被抓到。

  另外本 session 早先（本輪指示之前）還有一次同形：回報 #101 狀態時引用
  本 session 早先取得的值而沒有重查，被另一個 session 指出。
  本紀錄裡所有數字（89/120、744/24、199/2264、exit code、SHA）都是從指令
  輸出複製的；沒有一個是從預期填入的。

## 九、矛盾處

### 9.1 我自己的前後矛盾

- 我先說「#101 是 open / unstable / head `3f35082`」，後來查證改口說「已合併、
  merge_commit `e78248f`」。後者是對的，前者是我引用舊值未重查。
- 我先推測另一個 session 漏掉 Minor#3 是因為「只看 dict」，後來接受它的說法
  （簽名填錯）——但那個說法我自己也驗不了（delta 1）。也就是說我前後兩個
  歸因都沒有證據，只是後一個來自當事人。
- 我在前一輪說「六條已實測成立、尚未修」，本輪又在這六條之外實測到第七條
  同形缺陷。前一句沒有錯（它說的是這六條），但容易被讀成「只有六條」，
  這份紀錄把它說清楚。

### 9.2 規章內部的張力

- **完成即停止 vs 修到底。** 第七節那條未處理的同形缺口，照「完成即停止」
  不該自行延伸；照工程直覺應該一起修掉。我選了前者，代價是 main 上還留著
  一個已知同形缺陷。這個取捨本身要被看見，不應該被「我修了六條」蓋過去。
- **LAW-2 NO_DELETE vs 修掉錯誤判定。** 修 Minor#2 必須取代原本那三行
  `str(x).strip()` 判定——那是「改寫既有程式」。我的理解是 NO_DELETE 約束的
  是功能、欄位、文件與歷史，不是禁止修正錯誤的判定式；所以我保留了所有符號
  （6.5 節的符號數對照就是為此而量），只取代判定內容。這個理解是我的，
  未經擁有者確認。

### 9.3 平台層面的矛盾

- `pytest.ini` 寫 `python_classes = Test*`，而 SystemB 既有測試類叫
  `UnpricedNeverZero` / `ReportHonesty` 等，照設定檔讀會以為它們不會被收集；
  實際上 pytest 的 unittest 整合不受這個設定影響，89 條全跑。
  **同一份設定的兩條讀法給出不同答案**，我採信實測的那條。
- `tools/connection_audit.py` 是 CLAUDE.md 要求的閘門，但跑它會改寫
  `registry/connection_audit.json`。「跑閘門」與「保持工作樹乾淨」在同一個
  動作裡互相衝突；本輪的處理是跑完還原，並把這件事寫進第三節。

### 9.4 尚未被驗證的地方

- `MONEY_EXACT_PREC = 200` 的夠用性（delta 3）。
- `priced` 語意加嚴後，倉庫外呼叫端的行為。
- 本 PR 的 CI 結果（delta 2）。
- 另一個 session 對自己失誤的歸因（delta 1）。
- 六條之外是否還有第八、第九條同類缺陷：我只量了報告的兩個迭代點，
  沒有把整個倉庫掃過一遍。所以「只剩那一條」是**我沒查**，不是「只有一條」。

---

## 能力邊界

Claude Code 沒有麥克風、攝影機或螢幕錄製，**無法錄音或錄影**，也無法匯出
對話平台端的逐字 transcript。這份紀錄能提供的是寫下來的文字、commit SHA 與
工具回傳原文，每一條都查得了證。要影音存證須由擁有者自行錄製。

本輪全部在 cloud 容器內執行，**沒有碰 DL580 實機**；所有 environment 都是
`sandbox`，依規章沙盒結果不得被讀成實機結果。
