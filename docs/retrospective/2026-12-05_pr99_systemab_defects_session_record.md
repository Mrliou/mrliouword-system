# 2026-12-05 PR #99 SystemA/SystemB 十則缺陷查證與修正 session 紀錄

> 格式依 `docs/retrospective/SESSION_RECORD_TEMPLATE.md` 九個必備章節。
> 本文件所有數字與狀態都從指令輸出複製，沒有一個從預期填入。
> 標「推論，未確證」的一律移入第五節。

- **分支**：`mrl_/awesome-dijkstra-f4ry9o`
- **交付的 patch**：`registry/evidence/Mrliou_PR99_SystemAB_Defect_Fixes_20261205_v1.patch`
- **patch 的套用基準**：`26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb`（PR #99 head）
- **origin_signature**：MrLiouWord ／ **canonical_authority**：Mr.liou

---

## 一、起點

擁有者本輪的原話（逐字）：

> PR #99（`dofaromg/mrliouword-system`，head `26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb`，
> 分支 `Mrliou:transport/to-source/mrl-commerce-layer`）移入的 MRL SystemA/SystemB
> 有六個**已逐一對原始碼驗證**的缺陷，另有四則文件層建議**尚未驗證**。

以及三條絕對邊界與完成態定義（原文見本輪輸入，不複製全文以免與正本漂移）：
`transport/to-source/mrl-commerce-layer` 是 SystemB 目前唯一的載體、絕不可
force-push／rebase／amend／刪除；LAW-2 NO_DELETE；不動
`registry/system_registry.yaml` 與 `registry/rules/naming_rules_v1.yaml`；
不動既有 MIT 授權宣告；修正落點、C 區 schema 方向、是否合併 #99 三件先問擁有者。

**哪部分是經驗為真、哪部分是歸因**：

- 「六個缺陷」——**經驗為真**。十條我全部獨立對原始碼讀過並實測重現（第二節）。
- 「A1 是權威旁路」——**部分歸因**。擁有者卡片自己已誠實限定為「潛在缺口，
  不是已證實的線上旁路」。我查證後確認這個限定是對的，且比卡片說的更明確：
  倉庫內**零**個 runtime 呼叫點（第五節 delta-1）。
- 「D 區四則尚未驗證」——**經驗為真**，而且四則全部成立；其中 D2 比建議說的
  嚴重得多，D1 的措辭需要更正（第二節 D 區）。

---

## 二、查證過程與證據

### 2.0 前置事實（指令輸出）

```
$ gh api repos/dofaromg/mrliouword-system/pulls/99 --jq ...
{"additions":4399,"base":"main","changed_files":25,"deletions":20,
 "head_label":"Mrliou:transport/to-source/mrl-commerce-layer",
 "head_sha":"26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb",
 "mergeable":true,"merged":false,"number":99,"state":"open"}

$ gh api .../pulls/99 --jq '{head_repo,head_is_fork,maintainer_can_modify}'
{"head_repo":"Mrliou/mrliouword-system","head_is_fork":true,
 "maintainer_can_modify":true}
```

`head_is_fork: true` 是本輪**最早確定、也最限制交付形式**的事實：PR #99 的
分支在 fork（`Mrliou/mrliouword-system`），而本 session 的 GitHub 範圍是
`dofaromg/mrliouword-system`，fork 分支無法從這裡推送。所以「把修正直接推進
#99」不是我可以執行的選項，即使 `maintainer_can_modify` 是 true。

### 2.1 六條程式缺陷：修補前的實測輸出

探針腳本（會話暫存區，不在倉庫內）逐條重現，**修補前**：

```
A1  classify_source({'id':'u'})            = unsigned_pending
    particle.source_provenance             = unsigned_pending
    envelope['origin_signature']           = MrLiouWord
    classify_grant(envelope)               = mrl_granted          ← 被洗成已授權
    check_signature_retention retained     = True
    classify_source(envelope)              = mrl_owned
    grep source_provenance in Provenance_v1.py = 0
    grep source_provenance in License_v1.py    = 0                ← 欄位寫了沒人讀

A2  registry "PHASE2_EXTERNAL_MAPPING-disabled"
                 -> (phase2_external_mapping, known=True)         ← 關掉的值反而開門
    registry "PHASE2_EXTERNAL_MAPPING-pending-owner-approval"
                 -> (phase2_external_mapping, known=True)
    authorize(Phase2 grant, registry=-disabled) -> ALLOWED

B1  record_usage returned ok, qty           = 7
    ledger line count                      = 1
    read_usage record count                = 1
    read_usage records = [{'malformed': True, 'located': 'ledger.jsonl:1', ...}]
    sum_usage                              = {}                   ← 這筆用量消失了

B2  read_usage raised          = UnicodeDecodeError 'utf-8' codec can't decode
                                 bytes in position 144-145: invalid continuation byte
    build_commerce_report raised = UnicodeDecodeError（同上）      ← 報告被打斷

B3  rate raised                 = AttributeError 'list' object has no attribute 'get'
    issubclass(AttributeError, MrliouMRLCommerceError) = False
    build_commerce_report raised = AttributeError（同上）          ← 逃出 except

C   ledger environments         = {'sandbox': 100, 'dl580': 1}
    sum_usage                   = {('particle_sdk','sdk_call'): Decimal('101')}
    report environment          = dl580
    report usage                = [{...'qty': '101'}]
    report failure_count        = 0
    report global_claim         = True
    report status               = PASS                            ← 模擬用量當實機
```

每一條的程式位置（修補前）：

| 條 | 檔案 | 事實 |
| --- | --- | --- |
| A1 | `unified_particle.py:39`、`Mrliou_MRL_Provenance_v1.py`、`Mrliou_MRL_License_v1.py` | `source_provenance` 欄位存在；兩支分類器內 `grep` 命中數 **0** |
| A2 | `Mrliou_MRL_License_v1.py` `read_network_phase` | `r'^network_phase:\s*"?([A-Za-z0-9_]+)"?'`：`[A-Za-z0-9_]+` 遇 `-` 即停，結尾 `"?` 可選 → 前綴比對 |
| B1 | `Mrliou_MRL_Metering_v1.py` `record_usage` | `path.open("a")` 後直接 write，未檢查檔尾是否有換行 |
| B2 | `Mrliou_MRL_Metering_v1.py` `read_usage` | text mode `for line in handle`，只接 `json.JSONDecodeError` |
| B2 | `Mrliou_MRL_Commerce_Report_v1.py` | `records = [r for r in (usage_records or []) ...]` 無防護地 materialize |
| B3 | `Mrliou_MRL_Metering_v1.py` `rate` | `rates = rate_card.get("rates") or {}` 後直接 `rates.get(axis)` |
| C | `Mrliou_MRL_Metering_v1.py` `sum_usage` | key 僅 `(axis, unit)`；報告 `global_claim = total_rows_known and not sampled and not failures` |

### 2.2 D 區四則：逐則查證

**D1 — 已查證成立，但卡片的措辭要更正。**
卡片說「`商業模式_v1.md:152` 稱 `deploy/docker-compose.yml` 需要
`deploy/Dockerfile.nextjs` 與 `deploy/Dockerfile.gateway`」。該文件並沒有這樣寫；
它只把 compose 檔列為可交付。缺陷在 compose 檔本身：

```
$ grep -n -E "build:|dockerfile:|image:" deploy/docker-compose.yml
72:    build:
73:      context: ../
74:      dockerfile: deploy/Dockerfile.nextjs
106:    build:
107:      context: ../
108:      dockerfile: deploy/Dockerfile.gateway
（其餘服務均為 image:）

$ find . -name "Dockerfile*" -not -path "*/node_modules/*"
（零命中）
```

所以文件把「compose 檔存在」當成那兩個元件可交付，而它們起不來。已修。

**D2 — 已查證成立，且比建議說的嚴重得多。**
projection 倉庫可匿名讀取，所以我驗的是**文件裡那條指令本身**，不是類比：

```
$ git ls-remote https://github.com/Mrliou/mrliouword-system
e2efec09...  refs/heads/main
59828c26...  refs/heads/feat/mrl-commerce-layer
26e4154f...  refs/heads/transport/to-source/mrl-commerce-layer
```

| 指令 | A | D | M | R100 | fork point |
| --- | --- | --- | --- | --- | --- |
| `diff main..feat`（文件原文） | 3 | **5** | 18 | 0 | `3f22f93` |
| `diff main...feat` | 3 | **0** | 2 | 0 | 同上 |
| `diff main..transport` | 168 | **21** | 75 | 410 | `c388f0a` |
| `diff main...transport` | 173 | **0** | 66 | 410 | 同上 |

兩個點版本的 21 筆刪除裡有 7 筆在 `docs/evidence/mrl-world-model-2026-09-10/`，
含 `MRL_MOTHER_AI_SOURCE_ORIGIN_CREATOR_DECLARATION_2026-09-10.md` 與
`MRL_WORLD_MODEL_EXISTENCE_AND_PROVENANCE_2026-09-10.md`——正是擁有者
2026-09-22 明令不得刪除的來源與存在證據。三個點是 **0 筆**。

另有一件建議沒提到：文件寫的分支名 `feat/mrl-commerce-layer` 相對 main 只有
**5 個檔**的淨差異，**完全不含 SystemB 商業層**。照原文搬會以為搬完了。已修
（改三個點 + 改正分支名 + 加 `grep -c '^deleted file mode'` 必須為 0 的前置檢查）。

**D3 — 已查證成立，但只在「無 pytest」時成立。**
我第一次跑 `python3 -m unittest discover -s tests` 得到 `Ran 10 tests ... OK`，
差一步就要把 D3 判成不成立。接著查到本機裝了 **pytest 9.1.1**，而
`tests/test_particle_layer.py:7` 是模組層 `import pytest`。用 meta path finder
攔掉 pytest 匯入來模擬未安裝：

```
$ (無 pytest) unittest discover -s tests            → Ran 11 tests, FAILED (errors=1)
    ImportError: Failed to import test module: test_particle_layer
$ (無 pytest) unittest discover -s tests -p test_law_contract_regressions.py
                                                     → Ran 10 tests, OK
```

文件標題寫「不需要 pytest 也能跑」，所以指令必須限定。已修（加 `-p`，
並把筆數更新為修補後的實測值 68 / 14）。

**D4 — 已查證成立。**
在拋棄式測試倉庫重現：把 `registry/system_registry.yaml` 改成
`PHASE2_EXTERNAL_MAPPING` 並 `git add`（模擬 `git apply --3way` 會 stage）：

```
$ git diff --stat registry/system_registry.yaml registry/rules/naming_rules_v1.yaml
（空白 — 檢查判定「沒有改動」）
$ git diff --stat HEAD -- registry/system_registry.yaml registry/rules/naming_rules_v1.yaml
 registry/system_registry.yaml | 2 +-
$ git status --porcelain -- ...
M  registry/system_registry.yaml
```

一個會讓 `stable_locked` 的檔案被改了還通過的檢查，比沒有檢查更糟。已修。

### 2.3 合併 #99 的實測（供擁有者裁定，非本輪交付）

```
$ git merge-base origin/main refs/remotes/pr/99
（空白，exit=1 — 無共同祖先）
$ git merge --no-edit refs/remotes/pr/99
fatal: refusing to merge unrelated histories
$ git merge --allow-unrelated-histories refs/remotes/pr/99
CONFLICT (add/add) ×10：
  .github/workflows/mrliouword-sdk-ci.yml, .mrliou/health.json, docs/STATUS.md,
  modules/MRL_SystemA_ParticleLayer/MRL_SystemA_ParticleLayer.py,
  modules/MRL_SystemA_ParticleLayer/README.md,
  modules/MRL_SystemA_ParticleLayer/unified_particle.py,
  pytest.ini, registry/connection_audit.json, registry/evidence/README.md,
  wrangler.jsonc
合併後 3 筆歷史檔：EXISTS ×3（以 added by us 保留）
```

**更正我自己在本輪中段的框架**：合併 #99 **不會**刪掉那 3 筆歷史檔。
刪除風險只存在於「two-dot diff 產 patch 再套」那條路徑（即 D2）。
合併的實際代價是需要 `--allow-unrelated-histories` 與人工解 10 個 add/add 衝突。

---

## 三、角色與平台的作為

| 角色／平台 | 本輪的實際作為 |
| --- | --- |
| MR.liou（擁有者） | 提供十則缺陷清單並**自行標明**哪六則已驗證、哪四則未驗證——這個區分讓我不必重走已走過的路，也不會把未驗證的當結論。裁定三件：C 區「兩者都做」、修正做成 patch 交付、先修好六條再決定合併 |
| `chatgpt-codex-connector[bot]` | 3 則 P2（B2／B3 與另一則），經我獨立驗證成立 |
| `coderabbitai[bot]` | 9 則 Major，含 D 區四則文件建議；D2 的方向正確但低估了嚴重度（說「可能帶著刪除」，實測是 21 筆含 7 筆 evidence） |
| GitHub（本 session 範圍） | **擋住路**：範圍限 `dofaromg/mrliouword-system`，PR #99 head 在 fork，無法推送 → 直接決定交付形式必須是 patch。`gh` 僅 REST 可用，GraphQL 與 `gh pr` 一律拒絕 |
| 匿名 git 讀取 | **幫上忙**：`git ls-remote` / `git fetch` 讀得到 projection 公開倉庫，因此 D2 能驗文件裡那條指令本身，而不是只能驗類比指令 |
| 本機 Python 環境 | **擋住路**：預裝 pytest 9.1.1，讓 D3 的第一次測試假性通過；flake8 未預裝，需 `pip install flake8`（7.5.0，CI 用 7.3.0，見第五節 delta-3） |
| `superpowers:using-superpowers`（平台 skill） | 要求任何回應前先 invoke 相關 skill。CLAUDE.md 的七步規章與擁有者指示優先（該 skill 自己也寫明 user instructions 優先），本輪依七步執行，未另載 skill。記於第九節 9.3 |
| `connection_audit.py` | 跑它會寫 `registry/connection_audit.json`，而輸出只有列檔順序差異（無語意變化）。我在產 patch 前還原它，避免副作用混進交付 |
| 未授權的 MCP 伺服器（含 Mrliouworld） | 本輪未使用、也不需要；不影響任何一條結論 |

---

## 四、我在本輪犯的錯

| # | 錯誤 | 誰抓到 | 現在擋著它的是什麼 |
| --- | --- | --- | --- |
| 1 | **D2 我先驗了一條文件裡沒有的指令。** 我拿 `git diff origin/main refs/remotes/pr/99`（源倉庫 main vs 載體分支）得到「3 筆刪除」就向擁有者報告 D2 成立。文件寫的是 `git diff projection/main..projection/feat/mrl-commerce-layer`——不同的兩個 ref、不同的倉庫 | 我自己，在發現 `git ls-remote` 讀得到 projection 之後 | 第二節 D2 現在列的是**文件原文那條指令**的輸出（5 筆）與正確分支的輸出（21 筆），並明寫 3 筆那次是哪條指令 |
| 2 | **D3 我用裝了 pytest 的環境去驗「無 pytest 時會失敗」，得到假性通過。** 第一次跑 `Ran 10 tests ... OK`，差一步就判 D3 不成立 | 我自己，在檢查 `python3 -c "import pytest"` 之後 | 用 meta path finder 攔掉 pytest 匯入的腳本，兩種 pattern 都跑過；文件修正裡也寫明「裝了 pytest 兩種寫法都是 14 passed，看不出差別」 |
| 3 | **我在談「要不要合併 #99」的脈絡裡先丟出 two-dot diff 的 3 筆刪除，才去驗合併本身。** 事實陳述沒錯（我當時也明寫下一步要驗），但把 diff 層的刪除放在合併的脈絡裡，容易被讀成「合併會刪歷史」。實測結果相反 | 我自己，在跑 `git merge` 之後；問句裡已先更正 | 第二節 2.3 明寫「更正我自己在本輪中段的框架」，並把刪除風險限定在 patch 路徑 |
| 4 | **我引進了一個 flake8 未用匯入。** 在 `Mrliou_MRL_Commerce_Report_v1.py` 匯入 `USAGE_ENVIRONMENT_UNSPECIFIED` 卻沒用到（F401）。這是「改到一半換了做法沒回頭清」 | `flake8` 與 baseline 對比（修補前 5 筆 → 我這版 6 筆） | 改成 `ENV_UNSPECIFIED = USAGE_ENVIRONMENT_UNSPECIFIED`，讓匯入被真正使用，兩個常數同源不可能漂移；flake8 回到與 baseline 相同的 5 筆 |
| 5 | **我寫了一個會在中途失敗後留下半套修改的腳本。** `apply_docs.py` 第三處替換 pattern 沒命中而 `SystemExit`，但前兩處已經寫檔。腳本不是 idempotent，失敗後狀態不乾淨 | 腳本自己的斷言（exit 1） | 其餘腳本都是「全部斷言命中才整批寫入」的形狀；此次靠人工補完。**下一輪的程序**：批次改檔腳本先全部斷言、再一次寫入 |

**與既有錯誤紀錄同形的**：第 1 則與第 2 則都是
`docs/retrospective/2026-09-20_claude_session_error_log.md` 第 1 則、第 9 則
的同一個形狀——**把「我查的不是那個東西」當成「我查過那個東西」**。
第 1 則是換了指令，第 2 則是換了環境。CLAUDE.md 寫「測試素材是自己捏的，
繼承自己的盲點」，第 2 則就是逐字命中。重複同形比犯新錯嚴重，據實記。

---

## 五、驗不了的 delta

依 `.mrliou/meta.json` 的 `difference_policy: preserve_as_delta_not_failure`
記成 delta，不記成結論。

| # | 命題 | 我的狀態 | 能驗的條件 |
| --- | --- | --- | --- |
| 1 | 「A1 是**線上**權威旁路」 | **驗不了，且倉庫內證據指向否**。倉庫內 `to_mrl()` 的呼叫點只有：SystemA `README.md:45` 範例、三處 docstring、兩處測試。零個 runtime 呼叫點。SystemA README 寫 "Existing bridges may consume the canonical mapping"，並指名 `MRL_Operations_API`／`MRL_AI_OS`／`fluin_bridge`——三者都不在本倉庫 | 讀得到那三個 bridge 的原始碼。**在那之前，A1 只能稱「已關閉的潛在缺口」，不得稱「修掉了線上旁路」** |
| 2 | 「這份 patch 套上後 #99 的 CI 會變綠」 | **驗不了**。我無法推送 fork 分支，所以無法觸發該 PR 的 CI。我只能證明：本機把 patch 套到乾淨的 `26e4154` 後，SystemB workflow 的四個步驟與 `mrliouword-sdk-ci.yml` 的 gating flake8 全部在本機通過 | 由擁有者或 fork 作者把 patch 套上並推送，看 PR 的 checks |
| 3 | 「flake8 的結果與 CI 一致」 | **部分**。CI 釘 `flake8==7.3.0`，本機裝到的是 `7.5.0`（`pip install flake8` 未釘版本）。gating 選項 `--select=E9,F63,F7,F82` 在兩版間語意穩定，但我沒有在 7.3.0 上跑過 | `pip install flake8==7.3.0` 後重跑。本輪未做：gating 集為 0 筆且與 baseline 同形，判斷版本差異不影響結論——**這一句是推論** |
| 4 | 「GitHub 的 `mergeable: true` 與本地 `git merge` 的結果一致」 | **否，兩者不一致，原因未確證**。API 回 `mergeable: true`，本地 `git merge` 回 `fatal: refusing to merge unrelated histories`，加 `--allow-unrelated-histories` 後 10 個 add/add 衝突 | 實際在 GitHub 上按合併（具破壞性，未做，也不該為了查證而做） |
| 5 | 「`EnvironmentMismatch` 逐筆列出是正確的粒度」 | **未確證，是我的設計選擇**。100 筆 sandbox 會產生 100 筆 failure。我依規章「失敗全部列出，不截斷」選了逐筆；聚合成一筆也能讓 `global_claim` 變 False，輸出短得多 | 擁有者對報告可讀性與「不截斷」孰先的裁定 |
| 6 | 「`connection_audit.py` 的輸出順序不穩定」 | **經驗為真（兩次輸出差異只在列檔順序），成因未查**。本輪依完成即停止未追 | 讀 `connection_audit.py` 的列檔邏輯。**不在本輪範圍，未處理** |

**改變了技術決策的 delta**：delta-1 改變了我對 A1 的**描述**（不得稱線上旁路），
但沒有改變修法——分類器層關閉缺口對未來任何 bridge 都有效。
delta-2 改變了**交付形式**：因為無法推送 fork、無法驗 CI，交付只能是
patch + 本機實測輸出，而不是一個綠燈的 PR。

---

## 六、交付物與實測輸出

### 6.1 交付物

| 檔案 | 內容 |
| --- | --- |
| `registry/evidence/Mrliou_PR99_SystemAB_Defect_Fixes_20261205_v1.patch` | 六條程式缺陷修正 + 四則文件修正 + 回歸測試，8 個檔、1321 行 |
| `docs/retrospective/2026-12-05_pr99_systemab_defects_session_record.md` | 本文件 |

patch 涵蓋的 8 個檔（**零刪除、零新增檔、全部 M**）：

```
docs/commerce/Mrliou_MRL_商業模式_v1.md
docs/commerce/Mrliou_MRL_移植到源頭_v1.md
modules/MRL_SystemA_ParticleLayer/Mrliou_MRL_Provenance_v1.py
modules/MRL_SystemA_ParticleLayer/tests/test_law_contract_regressions.py
modules/MRL_SystemB_CommerceLayer/Mrliou_MRL_Commerce_Report_v1.py
modules/MRL_SystemB_CommerceLayer/Mrliou_MRL_License_v1.py
modules/MRL_SystemB_CommerceLayer/Mrliou_MRL_Metering_v1.py
modules/MRL_SystemB_CommerceLayer/tests/test_commerce_layer.py
```

```
$ grep -c '^deleted file mode' <patch>
0
$ git -C <乾淨的 26e4154 工作樹> apply --check --verbose <patch>
Checking patch ... ×8
apply --check exit=0
$ git apply --3way <patch>
Applied patch to ... cleanly. ×8
$ git diff --name-status HEAD | awk '{print $1}' | sort | uniq -c
      8 M
```

### 6.2 修補後：六條缺陷的實測輸出（同一支探針）

```
A1  classify_grant(envelope)               = ungranted_pending
    check_signature_retention retained     = False
    check_signature_retention state        = ungranted_pending
    classify_source(envelope)              = unsigned_pending
    envelope['origin_signature']           = MrLiouWord      ← LAW-0 未動

A2  "PHASE1_PRIVATE_LAN_ONLY"              -> (phase1_private_lan_only, known=True)
    "PHASE2_EXTERNAL_MAPPING"              -> (phase2_external_mapping, known=True)
    "PHASE2_EXTERNAL_MAPPING-disabled"     -> (phase1_private_lan_only, known=False)
    "...-pending-owner-approval"           -> (phase1_private_lan_only, known=False)
    authorize -> blocked: MrliouMRLPhaseViolation

B1  ledger line count                      = 2
    read_usage record count                = 2
    records[0] = malformed @ ledger.jsonl:1     ← 壞行留在原處可定位
    records[1]['qty'] = 7
    sum_usage = {('dl580','particle_sdk','sdk_call'): Decimal('7')}
    ledger 位元組仍以 b'{"qty":\n' 開頭          ← append-only，未改寫

B2  read_usage -> [好的一筆, {'malformed': True, 'located': 'ledger.jsonl:2',
                  'detail': "invalid utf-8: ..."}]
    build_commerce_report status            = FAIL              ← 不再爆掉

B3  rate raised = MrliouMRLMeterError rate card 'rates' must be a mapping,
                  got list: [1]
    build_commerce_report status            = FAIL              ← 不再爆掉

C   sum_usage keys = [('sandbox','particle_sdk','sdk_call'),
                      ('dl580','particle_sdk','sdk_call')]
    sum_usage      = {('sandbox',...): Decimal('100'),
                      ('dl580',...): Decimal('1')}
    report usage   = [{...'environment':'dl580','qty':'1'},
                      {...'environment':'sandbox','qty':'100'}]
    report failure_count = 100     （EnvironmentMismatch，逐筆不截斷）
    report global_claim  = False
    report status        = FAIL
```

### 6.3 測試與閘門（含 exit code）

在**乾淨的 `26e4154` 套上 patch 之後**跑：

```
$ python3 modules/MRL_SystemB_CommerceLayer/tests/test_commerce_layer.py
Ran 68 tests in 0.028s
OK                                                   （修補前 48）

$ cd modules/MRL_SystemA_ParticleLayer
$ python3 -m unittest discover -s tests -p test_law_contract_regressions.py
Ran 14 tests in 0.009s
OK                                                   （修補前 10）

$ cd modules/MRL_SystemB_CommerceLayer && python3 -m pytest -q
68 passed, 2 warnings, 19 subtests passed in 0.10s

$ python3 -m flake8 modules/ --count --select=E9,F63,F7,F82 --statistics
0
exit=0
```

SystemB 專屬 workflow 四個步驟（`mrl-systemb-commercelayer.yml`）逐步在本機跑：

```
step 1 零依賴跑測試            Ran 68 tests ... OK
step 2 compileall + __all__     compileall OK ／ len(__all__) = 53
step 3 鎖定檔不變式             locked registry invariants: OK
step 4 pytest -q                68 passed, 19 subtests passed
```

CLAUDE.md 列的七個檢查，在套上修正的工作樹：

```
release_gate.py              產物 15 / 全數通過 4 / 有未通過項 11 / 基準線 70   exit=0
connection_audit.py          倉庫可部署 3 / 設定不完整 1 / ⚠️ ×2              exit=0
provenance_notice_check.py   九列齊備且順序正確，機器標記存在                  exit=0
provenance_fields_check.py   4 份 PROVENANCE.yaml，§4 十欄齊備                exit=0
operating_cognition_check.py 七步齊備且順序正確，兩個母體錨點都在              exit=0
mother_core_registry.py      199 個 CORE / 2264 個成員，MRL_DELTA_CORE 九成員   exit=0
naming_lineage_check.py      canonical / adapter / lineage L-001 都在          exit=0
```

`mrliou_claude_sync.py --check` 未跑：本輪未改 `Mrliou_claude.md` 或 `CLAUDE.md`。
`merkle_builder.py` 未跑：本輪未動雜湊集內的檔案。

**這些輸出證明的是**：這份 patch 套到 `26e4154` 之後，六條缺陷在探針下不再重現，
68 + 14 條測試通過，CI gating 的 flake8 集為 0，CLAUDE.md 七個檢查 exit 0，
且 patch 內零刪除、鎖定檔零改動。

**這些輸出不證明的是**：
- **不證明 #99 的 CI 會變綠**（delta-2：我無法推送 fork 分支去觸發它）。
- **不證明 A1 修掉了一條線上旁路**（delta-1：倉庫內零個 runtime 呼叫點）。
- `release_gate` 的「有未通過項 11」與 `connection_audit` 的兩個 ⚠️ **是既有狀態**，
  不是本輪引進的——未修補的 baseline 跑出完全相同的 15/4/11/70 與同一組警告。
  本輪沒有改善它們，也沒有惡化它們。
- flake8 剩餘的 5 筆（W391 ×1、E402 ×2、F401 ×2）**全部是既有的**，與 baseline
  逐筆相同；本輪未修，因為不在十則範圍內（完成即停止）。

### 6.4 修法摘要（每條的機制）

| 條 | 修法 | 刻意沒做的事 |
| --- | --- | --- |
| A1 | 新增 `Mrliou_MRL_declared_provenance()`；`classify_source` 與 `classify_grant` 都讀 `source_provenance`，並以嚴格度取最保守值 | **沒有動 `origin_signature`**（LAW-0）。宣告**只能收緊不能放寬**：列上自己寫 `mrl_owned` 不得升格。認不出的狀態歸 `unsigned_pending`，不歸「指控第三方」 |
| A2 | `_NETWORK_PHASE_RE` 整值比對：引號用反向參照成對比對，值後只允許空白與 YAML 註解，然後必須行尾 | **沒有改那個 `stable_locked` 的 registry 檔**。Phase 1／Phase 2 精確值的既有行為不變 |
| B1 | append 前只讀檔案最後一個位元組，缺換行就先 append 一個分隔符 | **沒有改寫既有的壞位元組**；壞行留在原處，報告仍能定位到 `ledger.jsonl:1` |
| B2 | 改二進位讀取、逐行自己 decode，`UnicodeDecodeError` 與 `JSONDecodeError` 導進同一個 malformed 產出，`located` 格式不變 | 沒有跳過壞行（跳過等於讓帳本看起來完整） |
| B3 | 取 axis 前檢查 `rates` 是 `Mapping`，否則丟 `MrliouMRLMeterError`（整張費率表不採用，報告列成 `rate_card` failure） | **沒有把報告的 `except` 放寬去吞 `AttributeError`**——那會連真正的程式錯誤一起吞。`rates` 缺漏或 `null` 仍只是 unpriced，不是結構錯誤 |
| C（兩者都做） | 方向 1：`sum_usage` key 擴成 `(environment, axis, unit)`，報告 `usage` 逐 environment 分列。方向 2：新增 `environments` 分布與 `environment_mismatch`，帳本 environment 與宣告不符的列逐筆列成 `EnvironmentMismatch` failure → `global_claim` 自動 False | 沒有丟掉缺 `environment` 的列：歸 `unspecified` 並由報告點出，用量仍然看得見 |

### 6.5 我改動了既有測試——這一點必須明說

C 區的 schema 變更讓 4 條既有測試失敗：

```
FAIL: test_usage_without_rate_card_is_counted_not_priced
FAIL: test_invalid_quantities_are_surfaced_not_dropped
FAIL: test_malformed_usage_generator_is_not_silently_dropped
FAIL: test_report_never_prices_with_an_unusable_rate_card
```

四條的共同原因是它們的 `usage_records` fixture **沒有帶 `environment`**，
而 `Mrliou_MRL_record_usage` 寫入時 `environment` 是必填的——那些 fixture
本來就不是帳本會產出的形狀。我的處理是**補上 `environment`**（8 處 fixture）
與更新兩處編碼舊 schema 的斷言（`usage` entry、`sum_usage` key）。

**沒有做的事**：沒有 skip、沒有 xfail、沒有放寬任何斷言去換綠燈。
新行為另有 20 條專屬測試盯著（`Pr99ReviewRegressions` 16 條 + SystemA
`Pr99UnsignedSourceNotLaundered` 4 條）。但「我改了既有測試」這件事本身
需要擁有者覆核，所以列在這裡而不是埋在 diff 裡。

---

## 七、當前狀態

| 項目 | 狀態 | 說明 |
| --- | --- | --- |
| A1 未簽名來源被判已授權 | **已修，附測試** | 範圍限定：已關閉的潛在缺口，非線上旁路（delta-1） |
| A2 network_phase 前綴比對 | **已修，附測試** | 12 個 registry 值的 subTest |
| B1 檔尾缺換行吞掉紀錄 | **已修，附測試** | append-only 不變 |
| B2 UTF-8 截斷行中止報告 | **已修，附測試** | |
| B3 `rates` 非 mapping | **已修，附測試** | 用 typed 例外，未放寬 except |
| C 加總丟掉 environment | **已修，附測試** | 依裁定「兩者都做」 |
| D1 compose 參照不存在的 Dockerfile | **已查證並修正** | 卡片措辭已更正（第二節） |
| D2 two-dot diff 帶著刪除 | **已查證並修正** | 比建議嚴重：21 筆刪除含 7 筆 evidence |
| D3 無 pytest 時 discovery 失敗 | **已查證並修正** | 只在無 pytest 時成立 |
| D4 鎖定檔檢查漏掉 staged 變更 | **已查證並修正** | |
| session 紀錄 | **已交付** | 本文件 |
| **未處理：** patch 是否套進 #99 | 待擁有者或 fork 作者執行 | 本 session 無法推送 fork 分支（第二節 2.0） |
| **未處理：** #99 是否合併 | 擁有者裁定為「先修好六條再決定」 | 實測資料見 2.3：需 `--allow-unrelated-histories` + 10 個 add/add 衝突 |
| **未處理：** `release_gate` 11 個未通過項 | 既有狀態，不在本輪範圍 | 與 baseline 逐項相同 |
| **未處理：** flake8 既有 5 筆 | 既有狀態，不在本輪範圍 | 與 baseline 逐筆相同 |
| **未處理：** `connection_audit.py` 輸出順序不穩定 | 本輪發現，未追 | delta-6 |
| **未處理：** `EnvironmentMismatch` 粒度 | 我的設計選擇，待覆核 | delta-5 |
| **未處理：** `deploy/Dockerfile.nextjs` / `.gateway` 本體 | 只改文件，未建置檔 | 建 image 不在十則範圍內，且屬 LAW-1 部署決定 |

**本輪完成態**：擁有者定義為「六條程式缺陷修好、各附測試、CLAUDE.md 列的檢查
都跑過並貼實測輸出、D 區四則各自標明已查證並修正或查證後不成立、最後留
session 紀錄」。依第六節與第七節，上述每一項都已達成。
**我不自行把完成態延伸到「patch 已套進 #99」或「#99 已合併」**——那兩件
擁有者已分別裁定為「由您或 fork 作者執行」與「先修好六條再決定」。

依 `registry/evidence/Mrliou_World_Module_Operating_Manual.md` 的完成即停止：
交付之後停，不預設下一步。

---

## 八、我自己的行為與提問

| 輪 | 擁有者的輸入 | 我做了什麼 | 我問了什麼 | 這個問題該問嗎 |
| --- | --- | --- | --- | --- |
| 1 | 十則缺陷清單 + 三條絕對邊界 + 三件「先問擁有者」 | 先查倉庫狀態→發現 SystemB 不在我的分支→取 PR #99 head→建拋棄式工作樹→逐條讀原始碼→寫探針實測六條→查 D 區四則→查 fork 事實→實測合併 | 沒問，直接查 | **不該問。** 卡片已寫明要「先跑一次，再決定同不同意」，查證是可自決的 |
| 1（續） | 同上 | 查完後一次問三件 | ① C 區 schema 方向 ② 修正落點（附 fork 無法推送的實測事實）③ 是否合併 #99（附 10 個衝突與 3 筆歷史檔存活的實測） | **三件都該問。** ① 卡片明寫「涉及報告 schema，先問擁有者」；② ③ 卡片明寫「先問擁有者」。而且我是**先查證完才問**，問句裡帶的是實測輸出不是猜測 |
| 2 | 「兩者都做」／「產出 patch 檔」／「先修好六條再決定合併」 | 施作 35 處原始碼替換 + 11 處測試替換 + 6 處文件替換→修既有 fixture→跑測試→修我引進的 flake8 問題→跑七個檢查→產 patch→套到乾淨 baseline 端到端驗證→寫本紀錄 | 沒再問 | **不該再問。** 裁定已足夠明確；中途的技術選擇（typed 例外用哪一個、缺 environment 歸 unspecified、`EnvironmentMismatch` 粒度）是可自決的實作決定，但我把其中有爭議的一項記成 delta-5 供覆核，而不是包裝成問題推回去 |

### 要檢查的三件事

**(1) 提出解法有沒有早於評估代價？**
有一次邊緣情況。問擁有者「修正落點」時，我把「產出 patch 檔」列為建議選項
並標了「（建議）」。這是**先有結論再附理由**的形狀。緩解的是：我在同一個問句裡
附上了讓那個建議站得住的實測事實（`head_is_fork: true`、本 session 範圍、
「#99 是唯一載體」的邊界），並把另兩個選項的代價也寫清楚（第二個會讓缺陷先進
main、第三個會出現第二個載體）。擁有者據以選了建議項。
**下一輪的程序**：建議標記放在代價表之後，不放在選項標題裡。

**(2) 有沒有把可自決的事包裝成問題推回去？**
沒有。三個問題都是卡片明文要求問的。可自決的實作決定我都自決了：
B3 用 `MrliouMRLMeterError` 而非 `MrliouMRLUnpricedUnitError`（因為前者會讓報告
把整張費率表列成 failure，後者會被 pre-flight 的 `except ... pass` 吞掉）、
缺 `environment` 歸 `unspecified` 而非判成壞帳、新函式命名沿用 `Mrliou_MRL_*`
慣例且不加進套件 `__all__`（保持 53 不變）。其中我認為最可能有異議的一項
（`EnvironmentMismatch` 逐筆 vs 聚合）記成 delta-5，而不是變成第四個問題。

**(3) 有沒有在指令執行前就寫下結果？**
**本輪發生 0 次。** 具體說明：

- 本文件所有數字（25 changed_files、4399/20、3 筆／5 筆／21 筆刪除、
  10 個 add/add 衝突、48→68、10→14、19 subtests、53、15/4/11/70、
  flake8 5 筆／6 筆／0、1321 行、8 個檔）**全部從指令輸出複製**。
- 所有 SHA（`26e4154`、`02b1156`、`e2efec0`、`59828c2`、`3f22f93`、`c388f0a`）
  都從 `gh api` 或 `git` 的輸出複製，沒有一個從記憶或縮寫還原。
- 本輪 commit message 裡不放統計與「零刪除」之類的模板句；
  「零刪除」這個斷言在本文件裡附的是
  `grep -c '^deleted file mode' = 0` 與 `diff --name-status | uniq -c = 8 M` 兩條輸出。
- 兩次我**差一步**就要從資料外形直接產生結論，都被指令輸出攔下，已記為
  第四節第 1、2 則錯誤——那兩則正是這條規則要防的形狀，只是這次攔住了。
- 探針腳本刻意只印**實際觀測值**、不印預期值，就是為了讓「修補前」那一份
  輸出不可能被我的預期汙染。

---

## 九、矛盾處

### 9.1 我自己的前後矛盾

1. **D2 的刪除筆數我自己報了三個不同的數。** 先報 3 筆（源倉庫 main vs 載體
   分支，一條文件裡沒有的指令），再驗出 5 筆（文件原文那條指令），
   最後驗出 21 筆（文件原文的做法套到真正的載體分支）。三個數都是真的，
   但它們量的是三件不同的事。最初那次我沒有把「我驗的不是文件寫的那條指令」
   講出來——那才是矛盾所在，不是數字變了。
2. **合併風險的框架前後翻轉。** 我先在談合併的脈絡裡提 two-dot diff 的刪除，
   驗完之後結論相反：合併不刪那 3 筆歷史檔，刪除風險只在 patch 路徑。
   第二節 2.3 已明寫這是更正。
3. **D3 我先得到「通過」再得到「失敗」。** 同一條命題，同一台機器，
   差別只在 pytest 在不在。前一次的「OK」不是錯誤的輸出，是**錯誤的問題**。

### 9.2 規章內部的張力（非歸咎，是設計取捨的代價）

1. **`naming_authority: false` vs 必須替新東西命名。** 規章寫明本倉庫
   「不得自行定義正式名稱」，但修 A1／C 需要新的公開識別字
   （`Mrliou_MRL_declared_provenance`、`PROVENANCE_KEY`、
   `USAGE_ENVIRONMENT_UNSPECIFIED`、failure reason `EnvironmentMismatch`、
   報告欄位 `environments`／`environment_mismatch`）。
   我的判斷是「實作層的識別字不等於 MRL 正式名稱」，並以兩件事降低風險：
   沿用既有 `Mrliou_MRL_*` 慣例、**不加進套件 `__all__`**（維持 53）。
   **這個判斷是我做的，不是規章給的**，列在這裡供擁有者否決。
2. **「失敗全部列出，不截斷」vs 報告可讀性。** 100 筆 sandbox 產生 100 筆
   `EnvironmentMismatch`。規章選了不截斷，代價是報告會很長（delta-5）。
3. **「完成即停止」vs 看見了相鄰的真實缺陷。** 本輪發現 flake8 既有 5 筆、
   `release_gate` 11 個未通過項、`connection_audit.py` 輸出順序不穩定。
   全部不在十則範圍內，依停止條款**不處理**，只記錄。
   「看見了但不修」在工程直覺上不舒服，但那正是停止條款要擋的延伸。
4. **LAW-2 append-only vs 修一條壞行。** B1 的修法只能「繞過」壞行
   （補分隔符），不能修它。結果是帳本裡永久留著一條 malformed。
   這是 append-only 的代價，不是 bug。

### 9.3 平台層面的矛盾

1. **同一個 PR，兩條路徑兩個答案。** GitHub API 說 `mergeable: true`；
   本地 `git merge` 說 `fatal: refusing to merge unrelated histories`。
   成因未確證（delta-4）。
2. **`maintainer_can_modify: true` 但推不動。** GitHub 說維護者可改這個 PR 的
   分支，而本 session 的 GitHub 範圍把 fork 排除在外。權限模型與 session
   範圍兩層給出不同答案，後者優先。
3. **平台 skill 與倉庫規章的優先序。** `superpowers:using-superpowers` 要求
   任何回應前先 invoke 相關 skill；CLAUDE.md 的七步規章與擁有者指示要求先查證。
   該 skill 自己寫明「User instructions ... take precedence over skills」，
   所以本輪依七步執行、未另載 skill。這不是衝突被忽略，是依既有優先序解掉的。
4. **工具跑完會改倉庫檔案。** `connection_audit.py` 會寫
   `registry/connection_audit.json`。一個「稽核」工具有寫入副作用，意味著
   「跑檢查」與「乾淨工作樹」兩件事不能同時成立。我靠產 patch 前還原它繞過，
   但這個形狀本身值得記。

### 9.4 尚未被驗證的地方（與第五節呼應）

- **A1 的實際影響面**超出證據。我能證明分類器現在會讀 `source_provenance`；
  我不能證明有任何線上流程曾經被洗過，也不能證明倉庫外的三個 bridge 不會
  以別的方式繞過（delta-1）。
- **「CI 會通過」超出證據。** 我驗的是本機（Python 3.13.18、flake8 7.5.0）；
  CI 是 Python 3.11、flake8 7.3.0（delta-2、delta-3）。
- **「這份 patch 是對 #99 唯一正確的修法」超出證據。** 我驗的是它修掉了
  十則、沒打壞既有測試、沒刪任何東西。它是否與 fork 作者後續的提交相容，
  要等真正套上去才知道。
- **本文件的 commit SHA 不可能寫在本文件裡。** 它是加入本檔的那個 commit；
  可用 `git log --oneline -- docs/retrospective/2026-12-05_pr99_systemab_defects_session_record.md` 查。

---

## 能力邊界（據實聲明）

Claude Code 沒有麥克風、攝影機或螢幕錄製，**無法錄音或錄影**，也無法匯出
對話平台端的逐字 transcript。本文件是文字紀錄，每一條都附 commit SHA、
指令輸出或工具回傳原文，讓每一條查得了證。要影音存證，須由擁有者自行用
錄製工具進行。

本 session 另有兩項具體的能力邊界，已寫入第二節與第五節：
**無法推送 PR #99 的 fork 分支**，因此無法觸發該 PR 的 CI；
**讀不到 `MRL_Operations_API`／`MRL_AI_OS`／`fluin_bridge`**，
因此無法確認 A1 是否曾是線上旁路。

---

## 十、續段（同一輪，交付形式改變後的實作）

本節是同一輪工作的續寫，不是新的一輪。前九節寫到「patch 交付、等擁有者
裁示」為止；本節寫擁有者裁示之後發生的事，以及我在這一段裡犯的錯。
**前九節原文一字不改**（`history_policy: append_only`），有矛盾之處在
10.4 指出，不回頭修飾。

### 10.1 前提變了：PR #99 已被合併

| 事實 | 來源（指令輸出） |
| --- | --- |
| #99 `merged=true` | `gh api .../pulls/99` |
| `merged_at=2026-12-05T13:44:36Z` | 同上 |
| `merged_by=dofaromg` | 同上 |
| merge commit `b4371488b91b36a3eeba6b58b8563a96d8d9b181` | 同上 |
| #99 的 head `26e4154` 已是 `origin/main` 的祖先 | `git merge-base --is-ancestor` → exit 0 |

合併發生在 **13:44:36Z**，我開 PR #100 是 **14:07Z**——#99 在我開 #100
之前 23 分鐘就已經合併了。

這件事的後果是實質的：**六條缺陷的程式從 13:44 起就在 `main` 上，未修**。
前九節把 patch 當成最終交付，是建立在「#99 還開著、在 fork 上、推不進去」
這個前提上；前提已經不成立。

反過來也成立：**當初逼我只能交 patch 檔的障礙消失了。** `main` 在本
session 的 GitHub 範圍內（`dofaromg/mrliouword-system`），所以修正可以
直接開 PR 送進 `main`。

### 10.2 擁有者的裁示

> 「合併」 —— MR.liou

這兩個字在新狀態下有兩種結果（合併 #100、或把修正併進 main），我沒有猜，
以 AskUserQuestion 問了對象。擁有者選 **「兩個都做」**：先合併 #100，
再另開 PR 把六條修正直接套進 `main`。

第一次問的時候那個問題在被回答之前就被關掉了（工具回傳：
`an approval request was still unanswered when the message that follows
arrived and was closed`）。**那不是擁有者拒絕**，所以我重問了一次，
期間沒有合併任何東西。

### 10.3 這一段的實測輸出

**#100 合併**：`merged=true  merged_at=2026-12-05T21:55:47Z
merge_commit_sha=8914f14c4c03bd1ea8941ebabe6593e0a2daab5a`，
merge method 是 merge commit（倉庫 `allow_squash_merge=false`、
`allow_rebase_merge=false`，只允許這一種）。

**分支推進方式**：`mrl_/awesome-dijkstra-f4ry9o` 已是 `origin/main` 的
祖先（`git merge-base --is-ancestor` exit 0），所以用 `git merge --ff-only`
推進。**沒有 force-push、沒有 rebase、沒有 amend、沒有刪任何分支或歷史。**

**patch 套用**：`git apply` exit 0，8 個檔 `M`；
`git status --porcelain -- registry/system_registry.yaml
registry/rules/naming_rules_v1.yaml` 空白；
`git status --porcelain -- pyproject.toml README_SDK.md CONTRIBUTING.md
particle-chat-v42/package.json` 空白。

**六條缺陷的雙邊 probe**（`probe6.py`，同一支腳本對兩個倉庫跑）：

| 條目 | 乾淨 `main` | 套了修正的分支 |
| --- | --- | --- |
| A1 | `classify_source='mrl_owned'  classify_grant='mrl_granted'` | `'unsigned_pending'` / `'ungranted_pending'` |
| A2 | `phase='phase2_external_mapping'  phase_known=True` | `phase='phase1_private_lan_only'  phase_known=False` |
| B1 | 讀回 1 筆、合法 0 筆、malformed 1 筆 | 讀回 2 筆、合法 2 筆、malformed 0 筆 |
| B2 | `UnicodeDecodeError` 逸出 handler | 合法 2 筆、malformed 1 筆、`located='usage.jsonl:2'` |
| B3 | `AttributeError: 'list' object has no attribute 'get'` | `MrliouMRLMeterError: rate card 'rates' must be a mapping, got list: [...]` |
| C | 鍵長度 2、1 筆、`{('corpus_license','seat_year'): Decimal('101')}` | 鍵長度 3、2 筆、`{('sandbox',...): Decimal('100'), ('dl580',...): Decimal('1')}` |

結語行：`cleanmain : 0/6 條已修` / `/home/user/mrliouword-system : 6/6 條已修`。

C 那條的重現值得單獨記下來：`main` 把沙盒的 100 與 dl580 的 1 併成同一個
鍵、合計 `Decimal('101')`——那 101 會整筆被當成 DL580 實機用量計價。

**測試**：SystemB `Ran 68 tests  OK  exit=0`；
SystemA `Ran 14 tests  OK  exit=0`（`-p test_law_contract_regressions.py`）；
`compileall` exit 0；`len(__all__) = 53`；
`flake8 --select=E9,F63,F7,F82 --count modules/` → `0`，exit 0。

**全倉 pytest**：`7 errors during collection`，exit 2。**先比對再判斷**：
在乾淨的 `origin/main` worktree 跑同一條指令，error 清單
`diff` 為空（`IDENTICAL`），七個都在 `tests/unit/`（AI system／agents 區），
不在 SystemA/SystemB。**既存缺陷，不是本次引入**，本輪不處理
（完成即停止：不因為看到就自行延伸）。

**七個 CLAUDE.md 檢查**：全部 `exit=0`。`release_gate` 為
`產物 15 / 全數通過 4 / 有未通過項 11 / 基準線 70`，與修正前相同。
`connection_audit.py` 再次改寫 `registry/connection_audit.json`（只有
排序差異），提交前以 `git checkout --` 還原，沒有混進交付。

### 10.4 我在這一段犯的錯（三個，都不是別人指出來的，但都是跑出來才發現的）

**錯誤 6：把「我沒查」報成現況，而且報了四次。**
我在 14:07Z 之後的每一次回報裡都寫「#99 是否合併由擁有者決定」，
而 #99 在 13:44Z 就已經合併了。我自始沒有重查 #99 的狀態——patch 是對
`26e4154` 做的，我就一直把那個當成它的現況。這是 CLAUDE.md 第一則錯誤
的形狀：**把「我沒查到」說成現況**，而且是 2026-09-22 觀測重點第 1 條
明文禁止的「在指令執行前就寫下結果」的同形變體：狀態不是從輸出抄的，
是從記憶填的。
擋它的方法只有程序：**回報任何 PR 的狀態之前，當場 `gh api` 讀一次**，
不引用上一輪的讀數。本節每一個狀態都附了取得它的指令。

**錯誤 7：probe 的參數型別填錯，差點把「我測錯」讀成「已修」。**
第一版 `probe6.py` 把**檔案路徑**傳給 `Mrliou_MRL_read_network_phase`，
而它吃的是 **repo_root**。於是它 `OSError` → 回保守態
`(PHASE1, False)`，於是 A2 在**乾淨的 main 上也印 FIXED**。
我差一步就要拿這個去說「A2 不成立」。
抓到它的是「比對」：我同時對 main 和分支跑，看到兩邊同樣是 FIXED，
才知道是 probe 壞了而不是程式好了。**單邊覆驗看不出來。**
修法：去讀 `main` 上那個函式的全文與簽名，不從記憶填。
修好後 A2 在 main 上的重現值是
`phase='phase2_external_mapping'  phase_known=True`——卡片描述成立。

**錯誤 8：probe 的資料形狀填錯三次。**
`unit` 填 `'row'`（合法值是 `seat_year` / `sdk_call` 等，
來源 `AXIS_UNITS`）；`quantity` 填成欄位名（真實欄位是 `qty`）；
rate card 少了 `origin_signature`，於是 B3 卡在更前面的權威檢查、
丟 `MrliouMRLRateCardAuthorityError`，**在 main 上也印 FIXED**，
根本沒走到讀 `rates` 那一步。
同一個病因三次：**測試素材是我自己捏的，繼承我自己的盲點**——
CLAUDE.md 第七步那句的字面重演。
修法：不手捏資料。改成呼叫 `record_usage` 真的寫一筆、`read_usage` 讀回來，
再餵給 `sum_usage`；rate card 的必要欄位照 `Mrliou_MRL_rate_card_v1.json`
的實際檔頭抄。

這三個錯合起來說明一件事：**我在這一段裡，每一次「看起來通過」都至少有
一次是假的。** 會被抓到，只因為跑了雙邊比對；少了那一步，三個都會變成
寫進紀錄的結論。

### 10.5 與前九節的矛盾（不回頭修飾原文）

- 前九節第七節寫「明確不把完成態延伸成『patch 已套進 #99』或『#99 已合併』」。
  **實際上 #99 在我寫那句話之前就已經合併了。** 那句話在寫的時候就已經
  與事實不符，不是後來才過期的。原文保留，錯誤記在 10.4 錯誤 6。
- 前九節的「交付物」是 patch 檔；本節的交付物是**直接改到 `main` 的程式**。
  兩者不衝突——patch 檔留在 `registry/evidence/` 作為那個時點的證據，
  **不刪**（LAW-2 NO_DELETE），即使它的內容已經落地成實際修正。
- 第五節的 delta-2 寫「交付形式受 fork 限制」；該限制已於 10.1 解除。
  delta 不刪，標注解除條件已達成：`26e4154` 進了 `main`。

### 10.6 這一段驗不了的

- **A1 仍未證實曾是線上旁路。** 10.3 的 probe 證明的是
  「分類器不再把自稱 unsigned_pending 的列判成 mrl_granted」，不是
  「曾經有 bridge 這樣餵過」。`MRL_Operations_API`／`MRL_AI_OS`／
  `fluin_bridge` 仍讀不到。依 `difference_policy` 記成 delta，不升格成結論。
- **CodeRabbit 從未審過 #100。** check-run 是 `neutral`，留言寫
  「免費 OSS review 額度用盡」，`updated=2026-12-05T14:07:32Z` 直到
  #100 合併都沒有變。所以 #100 沒有拿到 CodeRabbit 的審查意見，
  `neutral` 不等於通過。
- **Codex security review 的 `has_any_findings` 是 `null` 而不是 `false`。**
  我沒有把 null 讀成 false；實查 `reviews` / `comments` /
  `ccr/review_threads` 都是 0 / 0 / `[]`，所以「沒有留下 finding」是查到的，
  「它判定沒有問題」不是。兩件事分開記。

---

## 十一、第三段：CodeRabbit 審 #101，五條缺陷全部是我自己的

### 11.1 事實基準（實查，2026-12-05）

```
#99  state=closed merged=true  merge_commit=b437148 merged_at=2026-12-05T13:44:36Z head=26e4154
#100 state=closed merged=true  merge_commit=8914f14 merged_at=2026-12-05T21:55:47Z head=0025a82
#101 state=open   merged=false                       head=3f35082
```

#101 把六條缺陷的修正直接落在 source main 的開發分支上。CodeRabbit 對它
提出 **1 Major + 4 Minor**，共五條。**五條全部成立，而且五條全部是我在
#101 裡自己寫進去的**——沒有一條是繼承自 #99 的搬移內容。

| # | 條目 | 判定 | 誰造成的 |
| --- | --- | --- | --- |
| 1 | Major `移植:94` patch 刪除檢查不會中止 | 成立，**離場碼是反的** | 我上一輪加的那一行 |
| 2 | Minor `License:300` retained 被綁在授權狀態上 | 成立，報告出現不實陳述 | 我寫的 A1 修正 |
| 3 | Minor `Report:296` unpriced 單位數算列表長度 | 成立，1 個單位印成 2 個 | 我寫的 C 修正 |
| 4 | Minor `商業模式:155` Caddy 起不來 | 成立（`depends_on` 兩個缺 Dockerfile 的服務） | 我寫的 D1 文字 |
| 5 | Minor `移植:91` 驗收筆數歸錯對象 | 成立 | 我寫的 D2 文字 |

### 11.2 第 2 條：我自己的修正造出了不實陳述

A1 要求「未簽名來源不得被洗成 MRL 已授權」。我的做法是讓
`check_signature_retention` 的 `retained` 跟著授權狀態走。結果：一個
`origin_signature` 明明在場、只是自己宣告 `source_provenance:
unsigned_pending` 的載體，報告會印「載體未保留 origin_signature」。

**那是假的。** 簽名在。不成立的是授權，不是簽名的保留。

修法是把兩件事分開：新增 `Mrliou_MRL_signature_grant_state()` 只看簽名
本身，`retained` 改讀它；授權仍由 `classify_grant` 把宣告算進去（只能收緊）。
報告對兩種 `ungranted_pending` 給不同原因：

```
L300  簽名在+宣告未簽名: state=ungranted_pending retained=True
                         signature_state=mrl_granted
                         declared_provenance=unsigned_pending
                         → reason=UnsignedProvenanceDeclared
      簽名被抹掉        : state=ungranted_pending retained=False
                         signature_state=ungranted_pending
                         declared_provenance=None
                         → reason=SignatureNotRetained
```

### 11.3 第 3 條：unpriced 加了環境維度之後，計數沒跟著改

C 的修正讓用量按 `(環境, 軸別, 單位)` 彙總，`unpriced` 也逐環境各一筆。
但格式化那行仍是 `len(report['unpriced'])`，於是同一個未定價單位在兩個
環境各有用量時，報告說「2 個單位未填費率」——實際是 1 個。

```
unpriced:
  {'axis':'corpus_license','unit':'seat_year','environment':'dl580','qty':'1'}
  {'axis':'corpus_license','unit':'seat_year','environment':'sandbox','qty':'1'}
報告行: 金額      : 無法計價（1 個單位未填費率）     ← 修正前印 2
```

同時把 `unpriced` 的每一筆補上 `environment`（不然看不出是哪個環境缺費率），
並在契約註解寫明「列幾筆」與「幾個單位」是兩個不同的數。

### 11.4 第 1 條：我為了符合 LAW-2 加的檢查，本身擋不住任何東西

初版寫的是：

```bash
grep -c '^deleted file mode' /tmp/mrl-stack.patch   # 必須是 0
git apply --3way /tmp/mrl-stack.patch
```

兩個問題。一是它只把筆數印在螢幕上，下一行 `git apply` 照跑，沒有任何
中止機制。二是 `grep -c` 的離場碼跟直覺相反。實測（本輪）：

```
新版 if grep -q … 含刪除 → exit=1（中止，並印出命中的行號）
                 無刪除 → exit=0（繼續）
舊版 grep -c      含刪除 → exit=0（成功！）
                 無刪除 → exit=1
```

所以連「用 `&&` 串起來」也會反過來：**真的有刪除時反而算成功**。
這一條的形狀值得單獨記：我寫這行的動機是守 LAW-2 NO_DELETE，
動機正確、措辭像在守規則、而實際效果是零。**寫了一個看起來在檢查、
實際不檢查的檢查，比沒有檢查更危險**——它會讓下一個人以為已經擋住了。

### 11.5 第 5 條：把別人的成果記在另一件事名下

文件在驗收指令後面註了 `# 68 passed` 與 `# 14 passed`。實測這兩個數字
都歸錯對象：

| 狀態 | SystemB | SystemA |
| --- | --- | --- |
| 搬移 patch 自己（`26e4154`） | 48 | 10 |
| 目前 main（`3f35082`，含 #101 六條修正） | 71 | 14 |

68 從來沒有出現在 main 上——它是 PR #100 那份 patch 檔的中途狀態。
動過這兩個測試檔的 commit 只有兩個：`26e4154` 與 `3f35082`
（`git log -- <兩個測試檔>` 可查）。把修正帶來的筆數記在搬移 patch 名下，
會讓人以為套完 patch 就該看到 71。現在改成分層列出並各標 commit。

同一節另外補上搬移「已由 #99 於 13:44:36Z 合併完成」，因為文件開頭的
`status: 待執行`（寫於 2026-10-16）已被那次合併取代。依
`history_policy: append_only` 原文不改寫，狀態的更正加在步驟前面。

### 11.6 本輪的測試與實測輸出

```
SystemB  Ran 71 tests  OK  exit=0      （上一段 68 → 本段 71，+3）
SystemA  Ran 14 tests  OK  exit=0
probe6   /home/user/mrliouword-system : 6/6 條已修
```

新增的三條回歸測試：

- `test_absent_signature_still_reports_as_not_retained`
  ——防止 11.2 的修正把「簽名真的被抹掉」也放寬成 retained。
- `test_report_names_the_real_reason_for_each_ungranted_row`
  ——兩種 ungranted_pending 的原因不得混為一談。
- `test_unpriced_is_per_environment_but_counts_distinct_units`
  ——11.3 的兩個數分開驗。

### 11.7 我自己的行為與提問（本段）

**修一條規則時改到了既有斷言。**
`test_unsigned_source_envelope_is_not_laundered_into_a_grant` 原本斷言
`assertFalse(retention["retained"])`。11.2 的修正讓它變成 True，測試紅了。

這是最容易出事的岔路口：此時最省事的做法是 skip、xfail，或把斷言刪掉。
我做的是**改成新語意下正確的斷言**（`retained` 為 True、
`signature_state == MRL_GRANTED`、`declared_provenance == UNSIGNED_PENDING`），
並在測試裡寫明為什麼初版的斷言是錯的，另外補一條
`test_absent_signature_still_reports_as_not_retained` 守住反方向。
沒有 skip、沒有 xfail、沒有放寬任何斷言。

**第五次把函式簽名填錯。**
寫 R296 的 probe 時，我把 `rows`（用量列）餵給 `build_commerce_report` 的
第一個參數 `artifacts`。真實簽名是
`(artifacts, environment, usage_records=None, rate_card=None, …)`。
這是本輪同形錯誤的第五次（前四次：`read_network_phase` 吃 repo_root 不吃檔案、
`unit='row'`、`quantity` 應為 `qty`、`Law2_Report` 漏 `adapter`）。
五次都是同一個成因：**從記憶填簽名，而不是先讀一次原始碼。**
擋它的程序只有一條，而且很便宜：動任何函式前先
`inspect.signature` 或 `sed -n` 讀出定義。

**三條文件修正用 assert-all-then-write 腳本套。**
`fix_cr101_docs.py` 先驗四處錨點全部唯一才寫任何檔。這是上一輪
`apply_docs.py` 寫到一半失敗、留下半套狀態的教訓。

### 11.8 觀測重點逐條回答（本段）

1. **在指令執行前就寫下結果**：本段 **0 次**。
   - Caddy 的 `depends_on`：先 `grep -n 'caddy' -A 14 deploy/docker-compose.yml`
     與 `sed -n '64,68p'`，從輸出抄 L64-66 與兩個服務名。
   - 48 / 10 與 71 / 14：各跑一次測試（48/10 在 `26e4154` 的 worktree），
     從 `Ran N tests` 抄。
   - 離場碼反轉：寫成可跑的腳本實測兩種 patch，從 `exit=` 抄。
   - #99/#100/#101 的合併狀態：`gh api .../pulls/N`，不從記憶填
     （本輪第十節 10.4 錯誤 6 就是從記憶填 #99 狀態，犯了四次）。

### 11.9 本段未做、且不自行延伸的

#99 審查裡另外**實測成立**的五條（Minor #2 / #4 / #5 / #12 / #13，見
第十節 10.3）**沒有修**。它們不在擁有者交付的六條缺陷清單裡，
依「完成即停止——系統不得因好奇、優化衝動、未來假設而自行延伸任務」
保留，等擁有者裁示（併進 #101 / 另開 PR / 先不修）。若裁示要修，
每一條先寫一條會紅的測試再動程式。

**另外查到、但同樣不自行修的兩條 F401。** 本段收尾時對
`modules/MRL_SystemB_CommerceLayer/` 跑 flake8，exit=1，兩筆：

```
Mrliou_MRL_Commerce_Report_v1.py:78:5  F401 'MRL_GRANTED' imported but unused
tests/test_commerce_layer.py:21:1      F401 'Mrliou_MRL_source_signature_values' imported but unused
```

查出身：**兩條在 `b437148`（#99 搬移後的 main）上就有**，不是本段或 #101
新增的（Report 那條的行號 70→76→78 只是位移；`MRL_GRANTED` 在該檔
L51 與 L82 各被 import 一次，其中一次是重複 import）。查 CI：阻擋性的那行是
`flake8 … --select=E9,F63,F7,F82`，**不含 F401**；第二行帶 `--exit-zero`。
所以這兩條不擋 CI，也不在六條缺陷或 CodeRabbit 五條的範圍內。
依完成即停止記成 delta，不順手修。

**merkle 覆蓋檢查：第一次的 probe 是空的。** 我先寫的 probe 去讀
`merkle.json['leaves']` 裡的 `file`，印出「leaf_count=12，讀出 0 個檔名，
無命中」——`leaf_count` 有值而檔名是 0，就說明它什麼都沒讀到，
那個「無命中」不是檢查結果。真實結構是 `nodes`（每個節點帶 `level`），
改成取 `level == 0` 後得到 12 個 leaf，與 `leaf_count` 相符，
本次改動 0 命中。**這跟第十節 10.4 錯誤 8 同形：拿一個自己寫壞的 probe
的「通過」當成系統通過。** 唯一擋得住它的是：probe 讀出 0 筆時，
先懷疑 probe，不懷疑被測對象。

#101 是否合併由擁有者決定。本段不合併、不 force-push、不碰
`transport/to-source/mrl-commerce-layer`。
