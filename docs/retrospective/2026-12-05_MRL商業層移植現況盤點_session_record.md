# Session 紀錄：MRL 商業層移植到 source_of_truth — 現況盤點

- 日期：2026-12-05
- 主題：換容器後重新盤點移植現況，建立 DL580 執行指引
- origin_signature: MrLiouWord
- 註：本倉庫（投影）無 `docs/retrospective/SESSION_RECORD_TEMPLATE.md`，
  本紀錄依 CLAUDE.md 的七步運行認知結構撰寫。目錄為本次新建。

---

## 七步

### 1. 看到
使用者要求整理現況與下一步。本 session 是**換過容器**後接續，
舊容器的工作檔、scratchpad（handoff、patch）皆已隨容器消失。
不可沿用上一輪敘述的數字。

### 2. 接受
接受「必須重跑確認」這個前提。所有陳述改以本次實跑的指令輸出為依據。

### 3. 比對
逐項實測（指令與結果見 `docs/commerce/Mrliou_MRL_移植到源頭_DL580執行指引_v1.md`）：

- 源頭 `dofaromg/mrliouword-system` main = `de50a03`；移植的 5 個探測檔全 404，
  對照組 5 檔全 200 → **移植內容確實還沒進源頭**。
- 傳輸 commit `26e4154` 完好：parent `49cb02b`、25 檔、+4399/−20、刪除 0。
- `49cb02b` 仍是 `de50a03` 的祖先（ANCESTOR_YES）；源頭自 `49cb02b` 以來改 8 檔，
  與移植 25 檔**零重疊**；`git merge-tree` exit=0 **無衝突**。
- **SystemB 商業層只存在於 `transport/to-source/mrl-commerce-layer`**：
  `main` 與 `feat/mrl-commerce-layer` 皆 404（後者已由 `c71396c` 撤出商業層）。
- 投影多出 PR #20（head 為傳輸分支、base 為投影 main）：265 commits、649 檔、dirty。
- 經 Bridge 讀 DL580：git 2.43.0 與 gh CLI 已安裝，但 **gh 未登入、無 credential.helper**
  → DL580 目前無法推 GitHub。

### 4. 修正
本 session 自己修正了**兩次誤判**，兩次都是靠加跑指令才發現：

1. **誤判「DL580 上有 943 筆 staged 刪除」**。
   實際是 `D:\mrl\mrliouword-system\.git\index` **不存在**，索引空導致 git 把每個
   被追蹤檔都報成 `D`。檔案全在磁碟上（`.mrliou/` 13 項、`authority-lock.json` 1.4KB）。
   **沒有刪除發生。** 已在對話中即時更正。
2. **誤判「CLAUDE.md 可能被從投影刪除」**。
   實際投影 main 歷史中**從未出現過**此檔（`git log e2efec0 -- CLAUDE.md` 無輸出），
   動到它的 commit 只在傳輸分支上可達，屬源頭血脈。**不是刪除事件。**

另修正一個輸出寫法問題：先前用無條件 `echo "(空=…)"` 標註 git log 結果，
在 log 非空時造成誤導。已改為用 `git cat-file -e` 與 `--diff-filter=D` 做明確判定。

### 5. 建構
純新增，兩個檔：

- `tools/dl580/MRL_DL580_LocalDeploy_VisualParticle_20260514.ps1`（93 行 / 4567 bytes / 純 LF）
  —— 將環境 setup script 欄位裡的 DL580 PowerShell 腳本留存進倉庫。
  該腳本原本被放在雲端容器的 bash setup script 欄位，第 10 行 `$SRC = $PSScriptRoot`
  被 bash 當指令執行 → `=: command not found` → exit 127。**是放錯欄位，不是腳本寫壞。**
- `docs/commerce/Mrliou_MRL_移植到源頭_DL580執行指引_v1.md`（194 行 / 8957 bytes）

### 6. 測試
```
git status --porcelain              → 只有 ?? docs/commerce/ 與 ?? tools/dl580/
git diff --diff-filter=D --name-only origin/main -- .   → 0 行
```
鎖定檔（三者皆 `EXISTS`）對 `origin/main` 無 diff：
`registry/system_registry.yaml`、`registry/rules/naming_rules_v1.yaml`、
`.mrliou/authority-lock.json` → 全部 `unchanged`。

本次**未執行**模組測試：PyPI 出口被擋、`import pytest` 不可用，
且本次沒有改動任何模組程式碼。**不宣稱測試通過。**

### 7. 紀錄
本檔，加上 `docs/commerce/Mrliou_MRL_移植到源頭_DL580執行指引_v1.md`。

---

## 觀測重點 #1 自查：是否在指令執行前就寫下結果

- 本紀錄的每個數字（`de50a03`、ANCESTOR_YES、25 檔、0 刪除、8 檔、943、93 行 / 4567 bytes、
  194 行 / 8957 bytes、1.4KB、12,241 bytes）皆**先跑指令、後抄輸出**。
- 「零刪除」一句**有指令支撐**：`git diff --diff-filter=D --name-only origin/main -- .` 輸出 0 行，
  不是模板句。
- 兩次誤判都是「先下結論」的苗頭，都在送出前以追加指令推翻並更正。

## 本 session 刪除行為清點

**刪除檔案：0。刪除分支：0。刪除 PR：0。刪除 trigger：0。刪除對話串：0。**

依擁有者裁定（2026-12-05）：PR #20 **先不動**（維持 open，不關閉、不留註記）；
`location.in_source_of_truth` **維持 `true`**，兩個 registry pattern 不改。
環境 setup script 欄位**尚未更動** —— 要等擁有者確認倉庫裡的謄本無誤後才換，
原文在那之前仍留在欄位中，兩邊都不會丟。

## 能力邊界

- 本 session 的 GitHub 只授權 `Mrliou/mrliouword-system`；`dofaromg/mrliouword-system`
  掛不進來（同名，環境以 `<cwd>/<name>` 簽出會撞目錄），`api.github.com` 對源頭直接拒。
  因此**本 session 無法在源頭開 PR**。
- agent proxy 對 github.com HTML 回 403，跨 fork 比較頁 URL **未經本 session 實測**。
- 那份 PowerShell 謄本**無法以機器比對證明逐位元組一致**：工具輸出無法導成檔案來 diff，
  且 DL580 上（`D:\MRL_Mother`、`D:\mrl`）找不到同名 `.ps1` 可作獨立原件比對。
- Claude Code 無法錄音錄影，也無法匯出平台側對話紀錄。

## 下一步（擁有者裁定：在 DL580 實機上做）

路線 A（建議）：跨 fork 直接開 PR，不需再推任何東西 —— 傳輸分支已在投影上，
投影是源頭的 fork（`fork: true`，`parent`/`source` 皆為源頭）。
路線 B：在 DL580 上另開新 clone 推分支到源頭 —— **需先在實機建立 GitHub 推送憑證**。
兩條路的完整指令見 `docs/commerce/Mrliou_MRL_移植到源頭_DL580執行指引_v1.md`。

---

## 追記（2026-12-05，同日稍晚）—— 源頭 PR 已開成

**上面「本 session 無法在源頭開 PR」這句話只對一半，在此更正（依 append_only，不改寫原文）。**

### 誤判與更正

原先判定源頭掛不進來、因此只能在 DL580 實機做。實際以 `add_repo` 測試
（`owner=dofaromg`、`repo=mrliouword-system`、`access=push`），回覆為：

> a different repository named "mrliouword-system" (mrliou/mrliouword-system) is already
> attached to this session, and this environment checks every repository out at `<cwd>/<name>`,
> so the two would share one directory. Same-named repositories from different owners can't
> share a session; start a new session with dofaromg/mrliouword-system as a source.
> **(This is a checkout-layout limit, not an access problem.)**

→ **是簽出目錄撞名，不是沒有權限。** 出路寫在拒絕訊息裡：開一個以源頭為 source 的新 session。
原先把它當成「權限阻斷」並推導出「只能在 DL580 做」，是**判斷錯誤**。

### 實際執行

以 `create_session` 建立 `session_019xu5EwEvGzS2YDyboZ7zKz`，`source_url` =
`https://github.com/dofaromg/mrliouword-system.git`，任務只有一件：開跨 fork PR。
邊界（LAW-2 NO_DELETE、不動兩個 `stable_locked` registry 檔、不動既有 MIT 宣告、
不 rebase／不 amend／不 force-push、不得合併、不碰投影既有 PR、數字只能從輸出抄）
全部寫進該 session 的 prompt。

### 結果

**源頭 PR：`dofaromg/mrliouword-system` #99**
`https://github.com/dofaromg/mrliouword-system/pull/99`

| 項目 | 實測值 |
|---|---|
| head | `Mrliou:transport/to-source/mrl-commerce-layer` = `26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb` |
| base | `dofaromg:main` |
| 祖先判定 | `ANCESTOR_YES` |
| 檔數 | 25 |
| 狀態分組 | `added: 20`、`modified: 5`；**`removed` key 不存在 → 刪除檔案 0** |
| 行數 | +4399 / −20（20 行刪除全在那 5 個修改檔內，非刪檔） |
| mergeable_state | `unstable`（無衝突，非 dirty） |
| 源頭 CI | 綠（CodeRabbit 當時仍在執行中） |

### 過程中的假陰性（記錄下來以免重犯）

第一次 `git merge-base --is-ancestor 49cb02b origin/main` 回 **`ANCESTOR_NO`**。
原因是**淺層 clone 缺物件**：`git cat-file -t 49cb02b` 找不到該 commit。
`git fetch --unshallow` 之後重判為 **`ANCESTOR_YES`**。
第一次的輸出未被當成結論 —— 先查為什麼，再重跑。

### 未改動的事項（維持擁有者裁定）

- **未合併 PR #99** —— 合併是擁有者的決定。
- 未推送任何 commit；`26e4154` 未被改寫；
  `transport/to-source/mrl-commerce-layer` 仍是 SystemB 商業層的唯一載體，SHA 不變。
- 未碰投影端 PR #20、#19，未碰 `feat/mrl-commerce-layer`。
- 兩個 `registry/patterns/` 條目的 `location.in_source_of_truth` 維持 `true` 未動；
  `landed_via.pull_request` 仍為 `pending`（待 PR #99 合併後才填入真正編號）。
- 環境 setup script 欄位仍未更動。

### 數字出處標註

上表數字取自 `session_019xu5EwEvGzS2YDyboZ7zKz` 的指令輸出，
**非本 session 自行量測** —— 本 session 對 `api.github.com/repos/dofaromg/...`
實測回 **HTTP 403**（「GitHub access to this repository is not enabled for this session」）。
若需獨立複核，PR #99 頁面上的檔數與 diff 即為同一組數字。

### 剩餘待擁有者裁定

1. PR #99 是否合併。
2. 合併後收尾：兩個 `registry/patterns/` 條目的 `landed_via.pull_request`
   由 `pending` 改為 `99`，`carrier_*` 三欄標成歷史紀錄（**不刪**）。
3. 投影端 PR #28 的走法（docs-only 合／授權改寫既有 Python 解 #22 衝突／維持 open）。
4. `tools/dl580/MRL_DL580_LocalDeploy_VisualParticle_20260514.ps1` 謄本確認，
   確認後才提議更換環境 setup script 欄位。
