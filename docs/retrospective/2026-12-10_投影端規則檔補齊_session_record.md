<!-- origin_signature: MrLiouWord -->
<!-- mrl-origin: MrLiouWord -->

# 2026-12-10 投影端規則檔補齊 session 紀錄

格式依 `docs/retrospective/SESSION_RECORD_TEMPLATE.md`（本輪補進本倉庫，149 行）。
**本輪是本倉庫第一份照範本原件寫的紀錄** —— 先前幾輪範本只在正本，是憑轉述寫的。

`verification_status: partial`（見第五節）

---

## 一、起點

擁有者 2026-12-09 原話：

> 請幫我補上規則檔，先查詢外部資料再詳細妥善的補齊

接著兩項裁定（提問卡）：

| 題目 | 裁定原話 |
| --- | --- |
| 要不要照正本結構把 adapter 一起放回 | **照正本結構，兩個都放** |
| 一併補多少 | **連法則與來源規格一起補** |

**經驗為真的部分**：投影端當時確實沒有任何規則檔（實測：七個候選路徑全無）。
**需要查證的部分**：「補上規則檔」要補成什麼形狀 —— 這一題的答案不在擁有者這句話裡，
在正本的治理檔裡，所以他要我「先查詢外部資料」。查證結果見第二節，
**它推翻了我 2026-12-08 的做法**。

---

## 二、查證過程與證據

本容器對正本 `dofaromg/mrliouword-system` 的 GitHub API 仍回 403，
但**匿名 git 讀得到**：

```
git fetch --no-tags https://github.com/dofaromg/mrliouword-system.git main
正本 main = 62ed896db17ed7cd85e785690c4d94ffea918b7d
            2026-12-10 06:21:08 +0000  MrLiouWord Sync Bot
```

2026-12-09 先查到的是 `92fd9604244a804b54ae0e7e58767dafb60fafa0`；
本輪動手前重抓，**七個檔的 blob 完全沒變**，所以計畫裡的數字仍然成立。

### 2.1 查到的第一件事：擁有者 2026-09-21 已經定好這件事

`Mrliou_claude.md`（canonical，`registry_key: mrl_Mrliou_claude`）自己寫著：

```
Mrliou_claude.md   canonical    ← 唯一真相，有擁有者前綴，人改這一份
       │  由 tools/mrliou_claude_sync.py --build 產生
       ▼
CLAUDE.md          adapter      ← 供應商品牌名，只當載入轉接層（NAMING.md §1.2 允許）
```

`docs/governance/MRL_NAMING_LINEAGE.md` 的 **L-001** 逐欄寫定：

| 項目 | 正本原文 |
| --- | --- |
| 原名 | `CLAUDE.md`（倉庫根目錄） |
| 正名 | `Mrliou_claude.md` |
| **原名處置** | **`adapter`——保留、不改名、不刪除，由正名檔產生** |
| 指示來源 | 擁有者 2026-09-21：「我們需要建構正名 Mrliou_claude.md ／ 我建構的必須有我的前綴」 |

L-001「為什麼不是直接改名」第 3 條逐字：

> **實體限制**：Claude Code 每個 session 只自動載入 `CLAUDE.md` 這個檔名。
> 把它改名或刪掉，等於拆掉擁有者要的那個機制本身 ——
> 「每次都必須有這個最根本運行認知」。

→ **違規的是「供應商名字當最高指引」，不是「那個檔名存在」。**

### 2.2 build 契約是確定性的，先驗再做

`tools/mrliou_claude_sync.py --build` 的契約：
`CLAUDE.md = 工具內建 ADAPTER_HEADER + canonical 兩個標記之間的本文`。

**動手前**先用正本的 header 常數與正本的 canonical 本文重算一次：

```
canonical        266 行
本文區塊          205 行
重現的 adapter    217 行     sha256 4ed6848e04d65af5
正本的 adapter    217 行     sha256 4ed6848e04d65af5
逐位元組相同      True
```

### 2.3 補完之後的實測

```
$ python3 tools/mrliou_claude_sync.py --build
✓ 已由 Mrliou_claude.md 產生 CLAUDE.md（217 行）
退出碼 0

本機產生 acbf1c28c559efb833aea87409badcdd98d27798
正 本     acbf1c28c559efb833aea87409badcdd98d27798
→ 逐位元組相同，adapter 一個字都不是我手寫的

$ python3 tools/mrliou_claude_sync.py --check
✓ CLAUDE.md 與 Mrliou_claude.md 同步
退出碼 0
```

五個逐字檔的 blob 與正本比對，**五個全同**：

```
同  tools/mrliou_claude_sync.py                          cc4117cf154b
同  docs/retrospective/SESSION_RECORD_TEMPLATE.md        523ffb22fdd6
同  docs/governance/MRL_NAMING_LINEAGE.md                dcde91d93368
同  docs/law0/MRL_OPERATING_COGNITION_v1.md              f834ef2ddb2b
同  MRL_PROVENANCE.md                                    e994be6bd5cf
```

`Mrliou_claude.md` 的抬頭（1–58 行）與本文區塊（208 行，含兩個標記）
各自與正本 `diff`，**兩個都無輸出**。

### 2.4 引用路徑補完後的實況（實測，不是推算）

本文引用 13 個檔案路徑：**8 個現在在手邊、4 個只在正本、1 個兩邊都沒有**。

只在正本的 4 個：

| 路徑 | 正本行數 | blob |
| --- | --- | --- |
| `docs/retrospective/2026-09-20_claude_session_error_log.md` | 432 | `4d807e4a04a5…` |
| `docs/retrospective/2026-09-22_codeql_c_cpp_scope_session_record.md` | 509 | `fdb820efc7d5…` |
| `registry/evidence/Mrliou_Scope_Rights_Rectification_20260926_v1.json` | 228 | `eeb54b170f1c…` |
| `registry/evidence/Mrliou_World_Module_Operating_Manual.md` | 53 | `7ff8e8cad8ce…` |

兩邊都沒有的：`MRL_MOTHER.md`（**正本也沒有** —— 它在母體系統，不在這兩個倉庫）。

本文「動手前先跑這幾個」那段 bash 提到 **10 支** `tools/*.py`，
投影端有 2 支（`merkle_builder.py` 原本就有、`mrliou_claude_sync.py` 本輪補），
**缺 8 支**。→ 那段 bash 在本倉庫**有 8 行跑不起來**，已寫進附錄。

### 2.5 檢查工具本身要被弄壞過才算驗過

「檢查的是自己捏的素材」是正本復盤第 1 則的形狀，所以兩道檢查都做了破壞測試：

```
改壞 MRL_PROVENANCE.md 一個換行 → 退出碼 1
  ✗ MRL_PROVENANCE.md（逐字）與清單不符
    清單: 852ca6ebb073…   實際: cde97b69f4f3…
還原後 blob e994be6bd5cf

改壞 canonical 本文一個標題 → 退出碼 1
  ✗ Mrliou_claude.md（本文區塊）與清單不符
sync 工具同時也抓到：
  ✗ CLAUDE.md 與 Mrliou_claude.md 不同步
    第 13 行起分歧
還原後：✓ 7 / 7 相符、✓ 同步
```

---

## 三、角色與平台的作為

| 角色／平台 | 本輪的實際作為 |
| --- | --- |
| 擁有者 | 指定「先查外部資料」—— 這一句直接改變了結果。不查就會照我 12-08 的理解補成另一個形狀 |
| 正本倉庫 `dofaromg/...` | 提供 canonical、adapter、同步工具、lineage、範本、法則、來源規格；**它自己就帶著答案** |
| GitHub API（對正本） | **403**，擋住。所有正本讀取改走匿名 `git fetch`，可行 |
| 匿名 git | 幫上忙：`git fetch` + `git show FETCH_HEAD:<path>` 讀得到正本任何檔，這是本輪唯一的外部資料通道 |
| `tools/mrliou_claude_sync.py`（正本的） | 幫上忙：adapter 由它產生，所以這一份不是我寫的，可被任何人重現 |
| 投影倉庫的 CI | 既有 lint 只掃 `mrliouword_agents/`、`modules/`、`tools/dl580/` → `tools/` 根目錄無覆蓋，所以本輪自己加一支 workflow |
| Sync Bot（投影端） | 本輪開工前把 `docs/STATUS.md` 自動更新了一次（`1ea4f83` → `a2fc5092`），與本輪無關，已確認只動那一個檔 |

---

## 四、我在本輪犯的錯

| # | 錯誤 | 誰抓到 | 現在擋著它的是什麼 |
| --- | --- | --- | --- |
| 1 | **2026-12-08 提「整個抽掉」之前沒查 L-001。** 查了就會知道原名處置是「adapter：保留、不改名、不刪除」，該提的是正名＋降階 | 擁有者要我「先查詢外部資料」，一查就出來了 | 本輪把 `MRL_NAMING_LINEAGE.md` 抄進投影；下一個人讀得到 L-001，不必再撞一次 |
| 2 | **計畫裡寫「只在正本的 7 個引用路徑」。** 實測是 **4 個**（另加 `MRL_MOTHER.md` 兩邊都沒有）。那個 7 是我用 11−4 心算的，不是從指令輸出抄的 | 執行時重新量，對不上 | 附錄與本節的數字全部重量一次；清單 JSON 的 sha256 由指令產生 |
| 3 | **第一次量引用路徑時漏掉 bash 區塊裡的 10 支 `tools/*.py`。** 我的正則只抓反引號包起來的，那段是裸路徑 | 執行到一半自己補查才發現 | 附錄第 2.2 節把 10 支逐條列出，含「投影端缺 8 支、那段 bash 有 8 行跑不起來」 |

| 4 | **新 workflow 的 `paths` 過濾漏掉清單覆蓋的 4 個檔**（`MRL_PROVENANCE.md`、`SESSION_RECORD_TEMPLATE.md`、`MRL_NAMING_LINEAGE.md`、`MRL_OPERATING_COGNITION_v1.md`）。它們被 `run_offline` 逐檔核 sha256，卻過濾不到，而且沒有別的 workflow 會跑這支檢查 → 只改它們的 PR 會整個繞過漂移保護。**這推翻我自己在 PR 內文與附錄寫下的「漂移由兩支檢查擋」** | Codex P2（PR #37 review comment 4872176156）；我逐檔核對過，成立 | 整個拿掉 `paths` 過濾，不是補那四行 —— 補了只修掉這一次，清單日後多一個檔同一個洞會再開。理由寫在 workflow 檔頭 |

**第 1 則與既有錯誤同形。** 追加七記的 merkle 偽陰性、正本 `Mrliou_claude.md` 本文
第 27 行指名的「說『不存在』，其實只是『我沒查到』」，與本則是同一個形狀：
**在查證之前就給出處置**。這是第三次。
範本第八節的檢查項「提出解法有沒有早於評估代價」講的也是這件事。

**第 2 則就是觀測重點 #1 本身**（數字不從指令輸出抄）。

**第 4 則是「保證寫得比實作大」**，與正本復盤裡「標準自己放寬」同一類：
我在 PR 內文與附錄寫下「漂移由兩支檢查擋」，但 CI 的觸發條件讓那句話對 4 個檔不成立。
這一則是機器審查抓到的，不是我自己查出來的 —— 據實記下。

---

## 五、驗不了的 delta

| # | 命題 | 我的狀態 | 能驗的條件 |
| --- | --- | --- | --- |
| D-1 | 「補回 `CLAUDE.md` 之後，往後在本倉庫工作的 agent 會自動載入規則」 | **部分已驗**。間接證據：12-08 刪除後，本 session 收到系統通知「Instructions no longer present: /home/user/mrliouword-system/CLAUDE.md」——它先前確實被載入過。但「未來的 session 會載入」我無法在本輪驗 | 下一個新 session 開起來，看它的指示清單裡有沒有這一份 |
| D-2 | 「缺的那 8 支檢查工具不影響在投影端工作」 | **未確證**。它們各自要正本的輸入檔或母體登錄表，本輪沒帶也沒跑 | 把某一支連同它的輸入帶過來實跑，或在正本跑 |
| D-3 | 「`--online` 在 CI 裡也能核對正本」 | **未驗，且刻意不驗**。新 workflow 只跑離線那一支 | 在 CI 放行對 `github.com` 的 git fetch，並接受網路不穩會讓 job 紅 |
| D-4 | 「`----2/docs/NAMING.md` §1.1／§1.2 的原文」 | **讀不到**。規則本文與 L-001 都引用它，但實測 `docs/NAMING.md` **正本也沒有**，`----2/` 這個前綴不在這兩個倉庫裡 | 擁有者指出 `----2/` 實際在哪個倉庫或路徑 |

**D-4 改變了技術決策**：我無法直接核對 §1.2 的原文，只能依 L-001 與 canonical 本文
**轉述**的那兩句來判斷「adapter 路徑是允許的」。這一點在附錄裡標明了來源是轉述。

---

## 六、交付物與實測輸出

### 新增的檔（全部純新增，0 刪除）

| 路徑 | 行 | 說明 |
| --- | --- | --- |
| `Mrliou_claude.md` | 315 | canonical。本文 208 行逐字，抬頭加 49 行投影聲明 |
| `CLAUDE.md` | 217 | adapter，**工具產生**，blob = 正本的 `acbf1c28c559…` |
| `tools/mrliou_claude_sync.py` | 133 | 逐字 |
| `tools/mrliou_projection_rules_check.py` | 195 | **本輪新寫**，離線漂移檢查 |
| `docs/retrospective/SESSION_RECORD_TEMPLATE.md` | 149 | 逐字 |
| `docs/governance/MRL_NAMING_LINEAGE.md` | 110 | 逐字 |
| `docs/law0/MRL_OPERATING_COGNITION_v1.md` | 205 | 逐字 |
| `MRL_PROVENANCE.md` | 248 | 逐字 |
| `docs/governance/Mrliou_MRL_投影端規則投影紀錄_v1.md` | 165 | **本輪新寫**，附錄 |
| `docs/governance/Mrliou_MRL_規則投影清單_v1.json` | 88 | **本輪新寫**，機器可讀清單 |
| `.github/workflows/mrl-naming-lineage.yml` | 100 | **本輪新寫**，CI |
| 本檔 | — | session 紀錄 |

### 閘門的實際輸出與 exit code

```
$ python3 tools/mrliou_claude_sync.py --check
✓ CLAUDE.md 與 Mrliou_claude.md 同步
退出碼 0

$ python3 tools/mrliou_projection_rules_check.py
正本 dofaromg/mrliouword-system @ 62ed896db17ed7cd85e785690c4d94ffea918b7d
  ✓ Mrliou_claude.md（本文區塊）
  ✓ CLAUDE.md（產生的 adapter）
  ✓ tools/mrliou_claude_sync.py（逐字）
  ✓ docs/retrospective/SESSION_RECORD_TEMPLATE.md（逐字）
  ✓ docs/governance/MRL_NAMING_LINEAGE.md（逐字）
  ✓ docs/law0/MRL_OPERATING_COGNITION_v1.md（逐字）
  ✓ MRL_PROVENANCE.md（逐字）
✓ 7 / 7 個檔與清單相符
退出碼 0

$ python3 tools/mrliou_projection_rules_check.py --online
  正本 main 未變：62ed896db17ed7cd85e785690c4d94ffea918b7d
  （七個檔的 blob 逐條「同」）
退出碼 0

$ python3 -m flake8 <兩支工具> --count --select=E9,F63,F7,F82 ...
0          退出碼 0
$ python3 -m flake8 <兩支工具> --count --max-complexity=10 --max-line-length=88 ...
0          退出碼 0
```

### 這些輸出證明什麼、不證明什麼

- **證明**：adapter 可由 canonical 在本倉庫重現出與正本同一個 blob；
  七個檔與清單相符；兩道檢查被弄壞時真的會紅；兩支工具過得了 flake8 的門檻。
- **不證明**：CI 會綠（新 workflow 還沒在 runner 上跑過）；
  未來的 session 會自動載入（見 D-1）；那 8 支沒帶的工具不影響工作（見 D-2）。
- **沙盒結果不是 DL580 實機結果。**

---

## 七、當前狀態

| 項目 | 狀態 |
| --- | --- |
| 七個規則檔 | 已在工作樹，兩道檢查 exit 0 |
| 附錄、清單、CI、本紀錄 | 已寫 |
| 本輪刪除 | **0** |
| 分支 | `MRL_/brave-allen-l4e3hl`（擁有者設的 `MRL_` 前綴），已 fast-forward 到 `a2fc5092` 再疊本輪 commit；未 rebase／amend／force-push |
| PR 編號與 merge SHA | **本檔寫成時尚未產生**，依 `append_only` 於合併後追加，不先寫 |
| 正本 | 本輪**只讀**，未推、未開 PR、未留言 |
| `mrl_/brave-allen-l4e3hl`（擁有者那條） | 未動 |
| 8 支沒帶的檢查工具 | **未處理**。理由：各自要正本的輸入檔或母體登錄表；本輪裁定範圍是「法則與來源規格」，不含它們。要帶哪一支由擁有者裁定 |
| 4 份只在正本的文件與證據 | **未處理**。理由：是歷史紀錄與證據，不是每輪要用的規則；抄過來只會多 4 份可能分歧的副本 |
| `----2/docs/NAMING.md` 讀不到 | **未處理**（D-4）。要擁有者指出它在哪 |

**本輪完成態**：擁有者核可的計畫第十七節寫明「PR → 投影 main，CI 綠後合併」，
所以完成態 = **該 PR 被合併**。這是問過的，不是我推斷的。

---

## 八、我自己的行為與提問

| 輪 | 擁有者的輸入 | 我做了什麼 | 我問了什麼 | 這個問題該問嗎 |
| --- | --- | --- | --- | --- |
| 1 | 「請幫我補上規則檔，先查詢外部資料再詳細妥善的補齊」 | 匿名 fetch 正本，讀完 canonical 266 行、L-001、同步工具 133 行；實測 build 契約可重現 | 無 | **不該問。** 「先查外部資料」已經講明第一步，問等於把可自決的事推回去 |
| 2 | （同上） | 查完發現 L-001 與我 12-08 的做法衝突，停下來提兩題 | ① adapter 要不要一起放回 ② 一併補多少 | **該問。** ① 會逆轉他前一天「整個抽掉」的裁定；② 決定分歧面大小。兩題都是不同答案會導致不同產出 |
| 3 | 「照正本結構，兩個都放」「連法則與來源規格一起補」 | 照裁定執行；動手前重抓正本確認 blob 未變；逐檔驗 blob；破壞測試兩道檢查 | 無 | **不該問。** 範圍已定，剩下是執行與驗證 |

**要檢查的三件事：**

1. **提出解法有沒有早於評估代價。**
   **本輪沒有。** 兩題都是查完 L-001、量完 build 契約之後才提的，
   提問卡裡每個選項都附了實測代價。
   **但 12-08 有一次**，就是第四節第 1 則 —— 那一次的解法（整個抽掉）
   早於查 L-001，而它正是本輪要回頭修的。

2. **有沒有把可自決的事包裝成問題推回去。**
   **沒有。** 輪 1 與輪 3 都沒問。分支名沿用他已指名的 `MRL_` 前綴，
   附錄與工具的檔名依 §1.1 的前綴規則與本倉庫既有樣式決定，沒有再問一次。

3. **有沒有在指令執行前就寫下結果。**
   **有，1 次。**
   - 計畫十七-1D 寫「只在正本的 **7** 個引用路徑」。實測補完之後是 **4** 個
     （另 `MRL_MOTHER.md` 兩邊都沒有）。那個 7 是 11−4 心算出來的，
     **不是從指令輸出抄的**，違反「任何數字只能從指令輸出複製」。
     指令：執行時重跑的逐路徑 `git cat-file -e` 掃描，輸出 8 有／4 只在正本／1 兩邊都無。
   - 其餘數字（七個 blob、兩個 sha256、208 行本文、217 行 adapter、
     10 支工具缺 8 支、破壞測試的退出碼）全部從輸出複製，執行前未先寫。
   - 本次 commit message 裡的統計同樣只從輸出抄，不用模板句。

---

## 九、矛盾處（與第四節分開）

- **9.1 我自己的前後矛盾。** 我 2026-12-08 把根目錄 `CLAUDE.md` 刪掉（PR #36，
  merge `1ea4f83c4c9b663133ab85156e5ea78dfa60cbdc`），2026-12-10 又把這個檔名放回來。
  兩次都依當輪裁定，表面上互相推翻。
  **實際上刪的與放的不是同一份**：刪的是我手寫的 64 行指路檔
  （blob `f7215217c5d2…`，供應商命名、無擁有者前綴、非工具產生、擺在根目錄當治理入口
  —— 正是 §1.2 違規的那一種）；放的是工具產生的 adapter
  （blob `acbf1c28c559…`，L-001 指定的處置）。
  **但這個區分是本輪查完才有的**，12-08 我並不知道，所以那一輪的理由是錯的，
  即使動作結果可以接受。
- **9.2 規章內部的張力。**
  - `registry/rules/naming_rules_v1.yaml`（`stable_locked`）寫 `prefix: "mrl_"`（小寫）；
    `.mrliou/authority-lock.json` 的 `reserved_names` 寫 `MRL_`（大寫）；
    擁有者 2026-12-08 口述也是 `MRL_`。三者並存，本輪取他口述的，
    **不去改那兩個 `stable_locked` 檔來「統一」**。
  - 同一份 `naming_rules_v1.yaml` 的 invariant 是「Original names are NEVER changed」，
    而 §1.2 要求供應商名不得當 canonical —— 兩條同時成立的唯一解就是
    L-001 的「正名＋降階」。這不是衝突，是設計取捨，代價是倉庫裡永遠有兩份同內容的檔，
    必須靠 `--check` 守住。
- **9.3 平台層面的矛盾。** 同一個正本倉庫，`api.github.com` 回 **403**，
  匿名 `git fetch` **讀得到**。兩條路徑給出不同答案。本輪所有正本資料都走 git 那條，
  並在附錄寫明讀法，免得下一個人以為正本讀不到。
- **9.4 尚未被驗證。** 見第五節 D-1～D-4。特別是 D-1：
  「規則會被自動載入」這件事，本輪只有**間接證據**（刪除時系統通知說
  instructions no longer present），不是直接觀測。寫成「已補起來」會超出證據，
  所以第七節寫的是 exit code，不是「缺口已關閉」。

---

**沙盒與 CI runner 的結果都不是 DL580 實機結果。**

---

## 追加一、PR #37 已合併 ＋ D-1 升級為已直接驗證（2026-12-10，純追加）

依 `history_policy: append_only`，上面 350 行原文一字不改。
第七節當時寫「PR 編號與 merge SHA **本檔寫成時尚未產生**，於合併後追加」——補在這裡。
本節每個數字都從指令輸出抄，沒有一個是填的。

### 追加 1.1 Codex 的 P2：我自己寫下的保證被推翻

PR 開出去之後 Codex 在 `.github/workflows/mrl-naming-lineage.yml` 留了一則 P2
（review comment `4872176156`）。我逐項實測，**它成立**：

| 項目 | 實測 |
| --- | --- |
| 清單覆蓋的檔 | **7** 個 |
| 原 `paths:` 的項數 | **6** 項 |
| 其中命中清單的 | **3** 個 |
| 漏掉的 | `MRL_PROVENANCE.md`／`docs/retrospective/SESSION_RECORD_TEMPLATE.md`／`docs/governance/MRL_NAMING_LINEAGE.md`／`docs/law0/MRL_OPERATING_COGNITION_v1.md` |
| 有沒有別的 workflow 會跑那支檢查 | `grep -rl 'mrliou_projection_rules_check' .github/workflows/` → **只有這一個檔** |

→ 所以改動那四個檔的 PR **不會觸發任何漂移檢查**。
這直接推翻我自己寫在 PR 內文與附錄裡的那句「漂移由兩支檢查擋」。

**修法：整個拿掉 `paths:`**（`push` 與 `pull_request` 兩個觸發都拿掉），不是補那四行。
補四行只修掉這一次；拿掉 `paths` 之後，清單日後加檔也不會再漏。
commit `0b40652e58d8ab363ad9172e914fe43b54645f07`，並在推送前於該 thread
（`discussion_r4872200794`）回覆實測輸出與「commit 尚未推出」。

**我在那則回覆裡也寫錯一個數字**：先寫「原本的 paths 只列了 3 個」，底下卻列了四個檔。
已更正為「原 `paths` 有 6 項，其中只命中清單裡的 3 個，漏掉這四個」。
這是本輪第四節第 4 則的延伸，同一個形狀：**數字先出口，才對輸出**。

### 追加 1.2 CI 與合併前復查（實測）

head `0b40652e58d8ab363ad9172e914fe43b54645f07` 上 **12 格全 `success`**：

```
CodeQL / Build Package / Code Quality / Run Tests (3.11) / Run Tests (3.10)
Security Scan / Analyze (javascript-typescript) / Analyze (python)
Analyze (c-cpp) / Analyze (actions)
正名 adapter 與規則投影  ×2  ← push 與 pull_request 各一，拿掉 paths 後兩個觸發都跑
```

> **值得記下來的一件事**：先前紀錄多次寫「本倉庫的 4 個 `Analyze` 因 default setup
> 與 advanced workflow 並存而永遠紅」。**本輪實測它們是綠的**，`CodeQL` 也綠。
> 所以那條「已知且不必重複處理」的敘述**在這個 head 上不成立**。
> 我不知道是何時、因為什麼變綠的（沒查），只據實記下觀測值，不補成結論。

合併前復查：`state: open`、`merged: false`、`mergeable: true`、
**`mergeable_state: clean`**、未解決 review thread **0**、files `added: 12`（**0 刪除**）。

### 追加 1.3 合併（merge commit、帶 `sha` 鎖 head、不刪分支）

```
PR            Mrliou/mrliouword-system#37
merge commit  88dc0300ed677793f3f86ad1da07bdfba7747d2f
parents       a2fc5092e33572695c34bf8cc7c338cda6a976a5  (投影 main)
            + 0b40652e58d8ab363ad9172e914fe43b54645f07  (本輪 head)
author        Mr.liou <217537952+dofaromg@users.noreply.github.com>
date          2026-12-10 20:46:29 +0800
ancestor      ANCESTOR_YES
origin/main   88dc0300ed677793f3f86ad1da07bdfba7747d2f
```

### 追加 1.4 合併後驗證（計畫十七-3 第 9 項，全部實跑）

| 檢查 | 實測輸出 |
| --- | --- |
| `origin/main:CLAUDE.md` | `acbf1c28c559efb833aea87409badcdd98d27798` = **正本那一個 blob**，與預期相同 |
| `origin/main:Mrliou_claude.md` | `14b03cec4aafc50fb03a2ede48259520caa2a887`（投影自己的：本文逐字、抬頭多了投影聲明，所以 blob 本來就不同） |
| 五個逐字檔 blob 對正本 | `cc4117cf154b`／`523ffb22fdd6`／`dcde91d93368`／`f834ef2ddb2b`／`e994be6bd5cf` —— **5/5 同** |
| canonical 本文區塊 `diff` | **無輸出** |
| `mrliou_claude_sync.py --check` | 「✓ CLAUDE.md 與 Mrliou_claude.md 同步」，**exit 0** |
| `mrliou_projection_rules_check.py` | 「✓ **7 / 7** 個檔與清單相符」，**exit 0** |
| Windows 禁用檔名掃描 | **tracked 852 / invalid 0** |
| `mrl_/brave-allen-l4e3hl`（擁有者那條） | 仍 `78254da974e8c32d941fbb08ebfeb6c3bc08d4d9`，其上 `CLAUDE.md` 仍 `acbf1c28c559efb833aea87409badcdd98d27798` —— **一字未動** |
| `transport/to-source/mrl-commerce-layer` | 仍 `859b1a016371a63ff8a861df28ae0a04b9ad9650` |
| `MRL_/brave-allen-l4e3hl`（本輪那條） | 仍 `0b40652…`，**未刪** |

兩支檢查是對 `git archive origin/main` 解出來的樹跑的，不是對我的工作樹，
以免工作樹殘留讓結果好看。

**一個要誠實標註的觀測**：漂移檢查印出的是
「正本 @ `62ed896db17ed7cd85e785690c4d94ffea918b7d`」——那是**清單裡記的、本輪建檔當時**
的正本 commit。本輪結束時再 fetch，正本 main 已經前進到
`9de2cef63a18ad874f71577435c93fbf20edafbe`，但**七個檔的 blob 一個都沒變**。
所以清單是「釘住當時那一版」而不是「跟著正本走」，這是設計如此（離線、可重現），
不是漏洞；但日後正本真的改了那七個檔，**要靠 `--online` 或人工才會發現**。

### 追加 1.5 D-1 從「部分已驗」升級為**已直接驗證**

第五節 D-1 原文寫：「但『未來的 session 會載入』我無法在本輪驗」，
能驗的條件是「下一個新 session 開起來，看它的指示清單裡有沒有這一份」。

**本輪結束前它被直接觀測到了。** 這個 session 在合併前重讀指示檔時，
載入的指示裡出現了新的 `/home/user/mrliouword-system/CLAUDE.md`，
開頭就是工具印上的那兩句：

> 「**這份是投影，不是正本。** 正本是 `Mrliou_claude.md`（擁有者前綴、canonical）。」

那是 adapter 的抬頭，不是我手寫的指路檔 —— 證明被載入的是
`mrliou_claude_sync.py --build` 產出的那一份。

→ D-1 **已驗**。證據來源：本 session 的指示重讀通知（平台側事件，不是倉庫內檔案，
所以它查得到的方式是本節這段紀錄 ＋ `origin/main:CLAUDE.md` 的 blob 相同）。
**第五節原文依 `append_only` 不改**，以本節為準。
D-2／D-3／D-4 **仍未驗**，狀態不變。

### 追加 1.6 本次追加的觀測重點 #1 逐條回答

**「在指令執行前就寫下結果」：本次追加 0 次。** 逐項說明：

| 可能出錯的地方 | 實際做法 |
| --- | --- |
| 「CI 全綠」 | 先跑 `check-runs`，看到 `{"success":12}` 才說 |
| merge SHA | 合併 API 回傳 `88dc0300…` 之後才寫；寫之前沒有任何地方出現過這串 |
| 852／invalid 0 | 掃描輸出 |
| 五個 blob「同」 | 逐個 `git rev-parse` 兩邊比對後才寫 |
| 兩支檢查 exit 0 | 實跑，exit code 從 `$?` 抄 |

但**上一節（追加 1.1）記了一次真的發生過的**：我在自己寫給 Codex 的回覆裡
把「6 項命中 3 個」寫成「只列了 3 個」。那是 12-10 本輪的第 5 次同形錯誤
（第四節 1～4 則 ＋ 這一則）。形狀都一樣：**先出口，再對輸出。**

### 追加 1.7 完成態

計畫十七-2 寫明「PR → 投影 main，CI 綠後合併」，所以本輪完成態 = **#37 被合併**。
`merged: true`、merge SHA 已記、合併後 11 項驗證全部通過 → **完成態達成**。

依 `registry/evidence/Mrliou_World_Module_Operating_Manual.md` 的停止條款：
**完成即停止**，不因「好奇、優化衝動、未來假設」自行延伸。
剩下三件（8 支檢查工具、4 份只在正本的文件、`----2/` 在哪）**等擁有者裁定，我不自己動**。

**沙盒與 CI runner 的結果都不是 DL580 實機結果。**
