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
