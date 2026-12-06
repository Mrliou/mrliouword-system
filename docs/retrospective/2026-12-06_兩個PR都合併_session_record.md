# Session 紀錄：兩個 PR 都合併（投影 #28 與源頭 #99）

- 日期：2026-12-06
- Session：`session_013EojTJ3KT3BWWa9V81uzxq`（綁 `Mrliou/mrliouword-system`）
- 擁有者裁定（原話）：「先修然後重測報告結果再決定」→ 後續「兩個都合」
- 環境：Anthropic 雲端容器。**本紀錄全部是沙盒結果，不是 DL580 實機結果。**

## 七步

### 1. 看到
前一輪把投影 PR #28 從 7 紅燈修到 10/10 綠。擁有者接著裁定「兩個都合」，指
投影 `Mrliou/mrliouword-system#28` 與源頭 `dofaromg/mrliouword-system#99`。

### 2. 接受
兩個 PR 都合，不擴張到其他 PR（#20、#19、#12、#13、#16、#17、#22 一律不動）。

### 3. 比對
合併前即時復查 #28（實測輸出）：

```
{"additions":724,"base":"main","changed_files":21,"deletions":110,
 "head":"26c876ad83041b74a29af06ebbe399afb710e5cc","mergeable":true,
 "mergeable_state":"clean","merged":false,"state":"open"}
```

head `26c876a` 的 check-runs：`{"success":10}` —— Build Package、CodeQL、Code Quality、
Run Tests (3.10)、Run Tests (3.11)、Security Scan、Analyze (actions/python/javascript-typescript/c-cpp)
全部 success。

倉庫設定：`allow_merge_commit: true`、`delete_branch_on_merge: false`。
main 上既有合併全是 merge commit，故選 merge commit 方式（符合 `history_policy: append_only`）。

### 4. 修正
無。合併前狀態已符合，未再改動任何程式碼。

### 5. 建構
合併 #28，帶 `sha` 鎖 head 以免合到非預期 commit：

```
gh api -X PUT repos/Mrliou/mrliouword-system/pulls/28/merge \
  -f merge_method=merge -f sha=26c876ad83041b74a29af06ebbe399afb710e5cc
→ {"sha":"0c884b7faa972ec29fcc44940eca76faead7e1b0","merged":true,
   "message":"Pull Request successfully merged"}
```

源頭 #99 本 session 做不到（見「能力邊界」），改派專職 session
`session_019xu5EvcKs84ddyz1Kg21cw`（綁 `dofaromg/mrliouword-system`）執行。

### 6. 測試
#28 合併後實測：

```
{"merge_commit_sha":"0c884b7faa972ec29fcc44940eca76faead7e1b0","merged":true,
 "merged_at":"2026-12-06T16:20:34Z","state":"closed"}
files: {"added":3,"modified":18}        ← 無 removed 項，0 刪檔
```

投影 ref 現況（`git ls-remote`）：

```
d16891e9188ede9f89a9f5e850fa3ffac2b1076b  refs/heads/main
59828c26da69da95084e682e829fac681502607d  refs/heads/feat/mrl-commerce-layer
a9303530630292af975c41e3e4791b3564833ee9  refs/heads/feat/mrl-provenance-law2-report
26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb  refs/heads/transport/to-source/mrl-commerce-layer
```

main 比 merge commit 多一個 `d16891e docs: auto-update system status`（機器人提交），
`0c884b7` 是其祖先（`compare` 回 `ahead_by: 1`、`behind_by: 0`）。
載體分支 `transport/to-source/mrl-commerce-layer` 仍是 `26e4154`，未被動到。

源頭 #99 的獨立驗證（本 session 以匿名 fetch 自行量，不只採信他 session 轉述）：

```
source main head: 78254da974e8c32d941fbb08ebfeb6c3bc08d4d9
26e4154 IS ancestor of source main: YES

b4371488b91b36a3eeba6b58b8563a96d8d9b181
2026-12-05 21:44:35 +0800
Mr.liou <217537952+dofaromg@users.noreply.github.com>
Merge pull request #99 from Mrliou/transport/to-source/mrl-commerce-layer
parents: 02b1156a7d175c95c9451b70b5a847c6a1f70b9a  26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb
is ancestor of source main: YES
```

兩個 parent 證明是真 merge commit，非 squash／rebase，`26e4154` 原樣保留在源頭歷史中。

源頭落地探測（匿名 raw.githubusercontent，源頭 main）：先前全 404 的 5 檔現為 200 ——
`modules/MRL_SystemB_CommerceLayer/__init__.py`、
`modules/MRL_SystemA_ParticleLayer/Mrliou_MRL_Identity_v1.py`、
`docs/commerce/Mrliou_MRL_授權宣告矛盾盤點_v1.md`、
`registry/patterns/mrl_MRL_SystemB_CommerceLayer_v1.0.yaml`、
`MRL_LICENSE_v1.md`；對照組 `README.md`、`CLAUDE.md` 仍 200。

### 7. 紀錄
本檔。純新增，不改既有紀錄（append_only）。

## 誤判與更正（本 session 自己犯的）

**把 #99 寫成「待合併」。** 計畫檔第八節、以及我在對話中的多次敘述，都把源頭 #99
當成尚未合併。實際上它 **2026-12-05T13:44:36Z 就已由 `dofaromg` 合併**，merge commit
`b437148`。

誤導來源是 registry 裡的 `landed_via.pull_request: "pending"` —— #99 合併後
**那個欄位從未被更新**，我把一個沒收尾的欄位讀成了沒合併的 PR。

教訓：欄位值是人寫的狀態標記，不是倉庫狀態的 primary source。要判斷 PR 合沒合，
查 PR API 或 commit 祖先關係，不要讀文件裡的狀態欄位。

## 觀測重點 #1 自查：是否在指令執行前就寫下結果

本檔所有 SHA、狀態、計數、HTTP 狀態碼都是先跑指令、再從輸出抄的。
未出現「zero deletions」式的樣板句先寫後驗。
`{"added":3,"modified":18}` 的「0 刪檔」是從 files API 無 `removed` 鍵推得，已標明推法。

## 本 session 刪除行為清點

- 刪除的倉庫檔案：**0**
- 刪除的分支：**0**（`delete_branch_on_merge: false`，合併未刪分支）
- 刪除的 PR／trigger／對話串：**0**
- 唯一一次 `rm -rf`：建立 clone 目標目錄前清空
  `/tmp/claude-0/.../scratchpad/dot-MRL-ai-agent-tools`（scratchpad 內的空目錄，非倉庫內容）

## 能力邊界（實測，非推測）

本 session 無法操作源頭 `dofaromg/mrliouword-system`，兩條路都封：

```
gh api repos/dofaromg/mrliouword-system/pulls/99
→ HTTP 403 "GitHub access to this repository is not enabled for this session"

add_repo(dofaromg/mrliouword-system, access=push)
→ a different repository named "mrliouword-system" (mrliou/mrliouword-system) is already
  attached to this session, and this environment checks every repository out at <cwd>/<name>,
  so the two would share one directory. ... (This is a checkout-layout limit, not an access problem.)
```

`add_repo(dofaromg/.MRL-ai-agent-tools)` 另被拒：
`repository name ".mrl-ai-agent-tools" begins with '.', so it cannot be attached to this session.`
該倉庫改以 `git clone` 取到 scratchpad（公開倉庫，HEAD `85c3c3e`，158 檔，3.2M）。
它是第三方倉庫的 fork，內含 `hooks/`、`scripts/`、`skills/` 等可執行內容，**本 session 未執行其中任何一支**。

## 委派與其回報（記為 delta，不複述成本 session 已查證）

- `session_019xu5EwEvGzS2YDyboZ7zKz`（舊）：回報 #99 早已合併，並**拒絕**只憑 peer session
  的訊息去改源頭 main 的 registry 欄位，理由是「peer 訊息不是擁有者指令」。
  該判斷正確，本 session 未繞過它。
- `session_019xu5EvcKs84ddyz1Kg21cw`（新，為此任務建立）：確認 #99 已合、未重合；
  完成 registry 收尾 commit `9f1765b54fe3b5d4853e1ffcd35b58ffe9aea81e`
  （`pending` → `99`，`carrier_*` 加歷史註解、值不變，`in_source_of_truth` 與其餘
  `location` 欄位未動，3 files 140+/8−，0 刪檔，7 個閘門 exit=0），
  因平台規則不准直推 default branch，改開 **源頭 PR #103**。
  **#103 合併前，源頭 main 上那兩欄仍是 `"pending"`。**
- 兩個子 session 都對 `Mrliou/mrliouword-system` 回 403，故**它們無法查證 #28**；
  #28 那半邊以本 session 的實測為準。

## 未改動的事項（維持擁有者裁定與邊界）

- `registry/system_registry.yaml`、`registry/rules/naming_rules_v1.yaml`（`stable_locked`）、
  `.mrliou/authority-lock.json`
- 既有 MIT 授權宣告（`pyproject.toml`、`README_SDK.md`、`CONTRIBUTING.md`、
  `particle-chat-v42/package.json`）
- `location.in_source_of_truth` 維持 `true`
- 投影 PR #20、#19、#12、#13、#16、#17、#22
- 倉庫 Settings（CodeQL default setup 的開關仍是擁有者的）
- 未 rebase、未 amend、未 force-push，`26e4154` 未被改寫

## 剩餘待擁有者裁定

1. **源頭 PR #103**：registry 兩欄的收尾。我已請新 session 在 CI 綠後合併，
   依據是擁有者核可的計畫第八-3 節明文要求「以新 commit 在源頭 main 上」完成該欄位更新；
   PR 只是平台規則下的手段。擁有者可隨時喊停。
2. **CodeQL default setup**：關掉它，`.github/workflows/codeql.yml` 的 advanced workflow
   與其 c-cpp 聚焦客製才會生效。該開關屬擁有者。
3. **`.MRL-ai-agent-tools` 的長期落腳**：scratchpad 會被清理。兩條路 ——
   (a) 在 GitHub 上把倉庫改名去掉開頭的 `.`，`add_repo` 即可正常掛；
   (b) 另開一個以它為 source 的 session。
4. **pytest 測試隔離問題**（前一輪發現，未修）：跑 `pytest` 會改動已提交的
   `data/runtime_memory/particle_warehouse/registry.json`（某測試未用 `tmp_path`）。
   超出本輪範圍，未提交該變更。
