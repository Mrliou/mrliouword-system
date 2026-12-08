# MRL 商業層移植到 source_of_truth — DL580 執行指引 v1

- 日期：2026-12-05
- origin_signature: MrLiouWord
- source_of_truth：`dofaromg/mrliouword-system`
- organization_projection：`Mrliou/mrliouword-system`（已確認 `fork: true`，`parent` 與 `source` 皆為源頭）

本文件取代先前只存在 scratchpad 的交付說明（換容器即消失）。
所有數字皆為 2026-12-05 實跑所得；**量測來源已逐項標明**，沙盒數字不得當成 DL580 實機數字。

---

## 一、待移植的內容在哪裡

| 項目 | 值 |
|---|---|
| 載體 commit | `26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb` |
| 所在分支 | `Mrliou/mrliouword-system` 的 `transport/to-source/mrl-commerce-layer` |
| parent | `49cb02b`（當時的源頭 main） |
| author / committer | `Mr.liou <217537952+dofaromg@users.noreply.github.com>` |
| 建立時間 | 2026-10-16T17:22:02Z |
| 規模 | 25 檔（新增 20 / 修改 5 / **刪除 0**）、+4399 / −20 |

### 警告：這是 SystemB 的唯一副本

`feat/mrl-commerce-layer` 已於 `c71396c`（`revert(mrl): 撤出 SystemB 商業層與商業文件，
本 PR 只留 SystemA 權威修正`）把商業層撤出，投影 main 也沒有。
以 GitHub contents API 逐 ref 查 `modules/MRL_SystemB_CommerceLayer/`：

| ref | 結果 |
|---|---|
| `main`（`e2efec0`） | 404 |
| `feat/mrl-commerce-layer`（`59828c2`） | 404 |
| `transport/to-source/mrl-commerce-layer`（`26e4154`） | **存在** |

→ SystemB 商業層、`MRL_LICENSE_v1.md`、SystemB registry pattern、
`.github/workflows/mrl-systemb-commercelayer.yml` 只掛在這一條 ref 上。
**不可對這條分支 force-push、rebase、刪除。**

---

## 二、源頭現況與可套用性（本容器 git 實測）

| 檢查 | 指令 | 結果 |
|---|---|---|
| 源頭 main | `git ls-remote` | `de50a03661fa677a06528416ea59e1c9e3a6d4af` |
| `49cb02b` 是否仍為源頭 main 祖先 | `git merge-base --is-ancestor` | **ANCESTOR_YES** |
| merge-base(源頭 main, `26e4154`) | `git merge-base` | `49cb02b` |
| PR 差異檔數（三點差異） | `git diff --name-only de50a03...26e4154` | **25** |
| 其中刪除 | `git diff --diff-filter=D` | **0**（20 A / 5 M） |
| 源頭自 `49cb02b` 以來改動 | `git diff --name-only 49cb02b..de50a03` | 8 檔 |
| 與移植 25 檔的重疊 | `comm -12` | **0（完全不重疊）** |
| 試合併 | `git merge-tree --write-tree` | **exit=0，無衝突** |

**結論：`26e4154` 可直接對現在的源頭 main 開 PR，差異仍是乾淨的 25 檔，不需要重新套 patch。**

### 源頭「尚未收到」的實證

對 `raw.githubusercontent.com/dofaromg/mrliouword-system/main/` 逐檔探測：
`modules/MRL_SystemB_CommerceLayer/__init__.py`、
`modules/MRL_SystemA_ParticleLayer/Mrliou_MRL_Identity_v1.py`、
`docs/commerce/Mrliou_MRL_授權宣告矛盾盤點_v1.md`、
`registry/patterns/mrl_MRL_SystemB_CommerceLayer_v1.0.yaml`、
`MRL_LICENSE_v1.md` → **全部 404**。

對照組（證明 404 是真「不存在」而非讀不到）：同主機同分支
`README.md`、`CLAUDE.md`、`pytest.ini`、`registry/system_registry.yaml`、
`.mrliou/authority-lock.json` → **全部 200**。

---

> ## ⚠️ 2026-12-08 實測：**下面那個 `git clone` 在 DL580 上會失敗**
>
> 不是權限問題，是檔名問題。兩個倉庫都有 **2 個檔名含 Windows 禁止字元**的檔
> （`git ls-files -z` 逐位元組掃出來的，不是推測）：
>
> | 路徑 | 問題字元 |
> |---|---|
> | `.github/instructions/*.instructions.md` | `*` |
> | 倉庫根目錄的 `以下檔案的副本：…的?是…2.heic` | `?` |
>
> | 倉庫 | 追蹤檔數 | 不合法 |
> |---|---|---|
> | 投影 `Mrliou/mrliouword-system` | 840 | **2** |
> | 源頭 `dofaromg/mrliouword-system` main | 969 | **2**（同樣那兩個） |
>
> Windows 檔案系統建不出這種名字，所以 `git checkout` 會停在
> `error: invalid path '.github/instructions/*.instructions.md'`、exit 128，
> **整個工作樹簽不下來**。而第四節實測 DL580 的 platform 是 `win32`。
>
> **這是怎麼發現的**：2026-12-08 新增的
> `.github/workflows/mrl-dl580-tools-ci.yml` 有一格 `windows-latest`，
> 它第一次執行就在 checkout 掛掉 —— 也就是說，這個問題本來會等到擁有者
> 真的在 DL580 上敲 `git clone` 才爆出來。
>
> **要不要改那兩個檔名是擁有者的決定，我沒有自行動手** ——
> 改名在 git 眼裡是刪除＋新增，碰到 LAW-2 NO_DELETE。
>
> ---
>
> ## ❌ 下面這段 sparse-checkout 繞法**已實測失敗，不要照做**
>
> **更正（2026-12-08，Codex 在 PR #32 指出，我核對自己的 CI 日誌後確認成立）**：
> 下面那段 recipe 是我在知道它會失敗**之前**寫下的，而它與同一天我自己寫進
> `.github/workflows/mrl-dl580-tools-ci.yml` 的實測紀錄**互相矛盾**。
> 原文依 append_only 保留在下面，但**它是錯的**。
>
> 實測（逐字引用那支 workflow 的註解，兩次都是 Windows runner）：
>
> ```
> 第一次：actions/checkout@v3 整個倉庫 →
>   error: invalid path '.github/instructions/*.instructions.md'、exit 128
> 第二次：actions/checkout@v4 + non-cone sparse-checkout（只要 /tools/dl580/）→
>   log 顯示 sparse 已設定（core.sparseCheckout true、sparse-checkout 檔已寫），
>   但 git checkout **還是同一個錯**。
> 結論：Windows 版 git 在**建立 index 項目**時就拒絕這個路徑，
> 不是等到要在工作樹建檔案才拒絕 —— 所以 sparse-checkout 擋不掉它，
> 只要 git 碰這個 commit 的樹就一定失敗。
> ```
>
> `git clone --no-checkout` 也不是出路：`git clone -h` 說它是
> 「don't create a checkout」，只是把那一步**延後**到下面那幾行的 `git checkout`，
> 而失敗就發生在那一步。
>
> ---
>
> **在擁有者裁定之前，DL580 上可用的繞法**（不碰倉庫內容）：
>
> ```bash
> # 只簽出需要的部分，跳過那兩個路徑（non-cone 模式；
> # cone 模式會連倉庫根目錄的檔一起簽出，而那個 .heic 就在根目錄）
> git clone --no-checkout https://github.com/dofaromg/mrliouword-system.git
> cd mrliouword-system
> git sparse-checkout init --no-cone
> git sparse-checkout set '/*' '!/.github/instructions/' '!/以下檔案的副本：*'
> git checkout main
> ```
>
> 要整個工作樹的話，另一條是在 WSL（ext4）裡 clone ——
> Linux 檔案系統允許 `*` 與 `?`。但那樣就不是 NTFS 上的原生工作樹了。

> ---
>
> ## ✅ 正解（取代上面那段）
>
> **擁有者 2026-12-08 裁定：改名，並明示解除 LAW-2 NO_DELETE，兩個倉庫都改，
> 連載體分支 `transport/to-source/mrl-commerce-layer` 也跟著改。**
> 那兩個檔以 `git mv` 改名、內容位元組不變：
>
> | 舊名 | 新名 |
> |---|---|
> | `.github/instructions/*.instructions.md` | `.github/instructions/all.instructions.md` |
> | `以下檔案的副本： …Google 的?是，… 2.heic` | 同名，那一個 `?` → `_` |
>
> 1. **改名合併之後**：DL580 上 `git clone` 直接可用，不需要任何繞法。
>    這一點由 `mrl-dl580-tools-ci.yml` 的 `windows-clone-probe` 這一格
>    在真的 Windows runner 上量出來，不是推論。**實測輸出**（PR #33，
>    runner 上 `git version 2.56.1.windows.1`）：
>
>    ```
>    改名後的樹：
>      checkout 成功 —— 這個樹在 Windows 上簽得出來
>      tracked: 840  invalid: 0
>
>    對照組（改名前的 main，同一個 runner、同一個 git）：
>      error: invalid path '.github/instructions/*.instructions.md'
>      error: invalid path '以下檔案的副本： …Google 的?是，… 2.heic'
>      對照組：main 的樹在 Windows 上簽不出來，exit 1（改名還沒進 main）
>    ```
>
>    對照組那兩行是 Windows 版 git 自己把兩個檔名都指名出來 ——
>    這就是為什麼 DL580 上非改名不可。
> 2. **改名合併之前**：走第三節的**路線 A**（跨 fork 直接開 PR），
>    它**完全不需要 clone**，所以不受這個問題影響。
> 3. **誠實標註 —— 改名解決不了的部分**：歷史不改寫（append_only），
>    所以 `git checkout` 任何**改名前的 commit** 在 Windows 上**仍然失敗**。
>    實測：`26e4154` 的 tree 裡那兩個壞檔名**都還在**
>    （`git ls-tree -r --name-only 26e4154 | grep -cE 'instructions/\*|heic'` → `2`）。
>    這就是擁有者裁定「連載體分支也跟著改」的原因 —— 在 `26e4154` **之上追加**
>    一個改名 commit（不改寫 `26e4154` 本身），那條分支的 head 才簽得出來。
>
> ---

## 三、兩條可以收尾的路

### 路線 A（建議，最省事）：跨 fork 直接開 PR，不需再推任何東西

投影是源頭的 fork，傳輸分支已經在投影上，所以可以直接開 fork → upstream 的 PR：

- base：`dofaromg/mrliouword-system` 的 `main`
- compare：`Mrliou/mrliouword-system` 的 `transport/to-source/mrl-commerce-layer`

比較頁 URL（標準跨 fork 語法）：

```
https://github.com/dofaromg/mrliouword-system/compare/main...Mrliou:mrliouword-system:transport/to-source/mrl-commerce-layer?expand=1
```

> 本容器的 agent proxy 對 github.com HTML 回 403，**此 URL 未經本 session 實測**；
> fork 關係與差異內容已實測（見第二節）。

### 路線 B：在 DL580 上推一條分支到源頭，再開 PR

```bash
cd D:\mrl
git clone https://github.com/dofaromg/mrliouword-system.git mrliouword-system-to-source
cd mrliouword-system-to-source
git remote add projection https://github.com/Mrliou/mrliouword-system.git
git fetch projection transport/to-source/mrl-commerce-layer
git checkout -b mrl/commerce-layer-to-source FETCH_HEAD
git push -u origin mrl/commerce-layer-to-source
```

**路線 B 目前缺憑證，見第四節。**

---

## 四、DL580 實機現況（經 Bridge 讀取，非沙盒推測）

通路：`bridge.mrliouword.com`（Bridge v3.1.0），擁有者持有 API key，
認證走 `x-api-key` 標頭。**金鑰不入倉庫。**
可用路由：`/health /version /MRL_pg /MRL_tables /MRL_ls /MRL_cat /MRL_run /MRL_redis_cmd /MRL_sysinfo /MRL_write /MRL_audit`

| 項目 | Bridge 回報值 |
|---|---|
| hostname / platform | `MRL-DL580` / `win32` / x64 |
| Node | v20.11.1 |
| git | **git version 2.43.0.windows.1（已安裝）** |
| gh CLI | `C:\Program Files\GitHub CLI\gh.exe`（已安裝） |
| **gh 登入狀態** | **未登入任何 GitHub host** |
| `credential.helper`（global） | **未設定** |
| `user.email`（global） | `z814241@gmail.com` |
| 磁碟 | C: free 112.01 GB／D: free 2760.80 GB |

→ **DL580 目前無法推送到 GitHub。** 走路線 B 之前，擁有者需自行在 DL580 上建立推送憑證
（例如在實機互動式執行 `gh auth login`）。**憑證不可貼進對話、不可寫進倉庫**
（本倉庫為 public 且有 fork，提交即無法撤回）。

### 既有 clone `D:\mrl\mrliouword-system` 不要重用

| 檢查 | 結果 |
|---|---|
| origin | `https://github.com/dofaromg/mrliouword-system.git`（即源頭） |
| 當前分支 / HEAD | `main` / `784addec49c01bd6a8be3ea5378006431fd5993d` |
| reflog | 只有一筆：2026-10-25 18:15:08 +0800 `clone:` |
| 未推送 commit | 無（`git log origin/main..HEAD` 空） |
| `.git/index` | **不存在**（`.git` 內只有 config / description / HEAD / hooks / info / logs / objects / packed-refs / shallow） |
| `git status --porcelain` | 943 行，**全部是 `D`** |
| 檔案實體 | **都在磁碟上**（`.mrliou/` 13 個項目，`authority-lock.json` 1.4KB 在） |
| clone 型態 | **shallow**（有 `.git/shallow`） |

**那 943 筆 `D` 是「索引不存在」造成的假象，不是有人 staged 大量刪除。
沒有刪除發生、沒有東西被 staged、源頭沒有風險。**
但此 clone 是 shallow 且 `origin/main` 停在 `784adde`（GitHub 已是 `de50a03`），
推新分支容易被拒，所以路線 B 要**另開新 clone**，不要動這一個。

---

## 五、另一項分歧紀錄：治理正本只在源頭

`CLAUDE.md`（源頭 main 12,241 bytes）與 `Mrliou_claude.md`（canonical）在源頭存在（HTTP 200），
**投影 main 的樹中沒有**，且投影 main 的歷史中**從未出現過**此檔
（`git log e2efec0 -- CLAUDE.md` 無輸出；動到它的 commit 只在傳輸分支上可達，
那是源頭血脈的歷史）。**不是刪除事件**，是兩邊歷史本來就分歧。

---

## 六、PR 合併之後要補的收尾

兩個 `registry/patterns/` 檔（`mrl_MRL_SystemA_ParticleLayer_v0.1.yaml`、
`mrl_MRL_SystemB_CommerceLayer_v1.0.yaml`）：

1. `location.landed_via.pull_request`：`"pending"` → 真正的 PR 編號
   （例如 `dofaromg/mrliouword-system#N`）
2. `location.landed_via.carrier_branch` / `carrier_hosted_on` / `carrier_role`：
   標成歷史紀錄，**不刪除欄位**

`location.in_source_of_truth` 依擁有者 2026-12-05 裁定**維持 `true`**，不改動。

---

> ### ⚠️ 2026-12-08 實測：DL580 上跑 Python 前先設 `PYTHONIOENCODING=utf-8`
>
> Windows 的 Python 標準輸出用系統代碼頁（CI 的 windows-latest 上是 cp1252，
> 中文 Windows 通常是 cp950）。本專案的測試函式與測試檔名**是中文**，
> 任何直接 `print()` 中文的地方都會
> `UnicodeEncodeError: 'charmap' codec can't encode characters`。
>
> ```cmd
> set PYTHONIOENCODING=utf-8
> set PYTHONUTF8=1
> ```
>
> 真正決定 stdio 編碼的是 **`PYTHONIOENCODING`**（優先權高於 `PYTHONUTF8`，已實測）。
>
> **實測更正**：`pytest` 本身在 cp1252 下**不會炸**（它有自己的 terminal writer，
> 38 passed 照跑）。會炸的是直接 `print()` 中文的程式。
> 這一條是「先設好免得踩到」，不是「不設就跑不了測試」。

## 七、推送前要在 DL580 上重跑的驗證

```bash
python3 -m unittest discover -s modules/MRL_SystemB_CommerceLayer/tests -v
python3 -m unittest discover -s modules/MRL_SystemA_ParticleLayer/tests -p 'test_law_contract_regressions.py' -v
```

本容器的限制（**必須誠實記錄，不可寫成通過**）：PyPI 出口被擋，`import pytest` 不可用；
`modules/MRL_SystemA_ParticleLayer/tests/test_particle_layer.py` 第 7 行 `import pytest`
會讓整體 discover 報錯。該檔與移植的 25 檔無關，且與源頭 main 逐位元組相同。
**DL580 上要重新量，不可抄本容器的數字。**

---

## 八、必須遵守的邊界

- **LAW-2 NO_DELETE**：只新增、只定位；不刪除、不覆蓋任何既有函式、欄位、文件或測試
- 不動 `registry/system_registry.yaml` 與 `registry/rules/naming_rules_v1.yaml`（`status: stable_locked`）
- 不動既有 MIT 授權宣告（`pyproject.toml`、`README_SDK.md`、`CONTRIBUTING.md`、
  `particle-chat-v42/package.json`）——`MRL_LICENSE_v1.md` 只是草案
- 不 rebase、不 amend、不 force-push、不改寫既有歷史
- commit 作者 `Mr.liou <217537952+dofaromg@users.noreply.github.com>`
- 憑證絕不提交；沙盒結果不得寫成 DL580 實機結果
- 任何刪除都要先查清楚、列出來、問兩次；能用暫停／關閉／隔離達成的，一律不刪
- 數字只能從指令輸出抄，不可先寫結論再跑
