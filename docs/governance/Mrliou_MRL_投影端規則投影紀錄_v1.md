<!-- origin_signature: MrLiouWord -->
<!-- mrl-origin: MrLiouWord -->
<!-- registry_key: mrl_RuleProjectionRecord_v1 -->
<!-- derivative_role: projection_record（不是治理規則本體，不得宣稱是） -->

# 投影端規則投影紀錄 v1

| 欄位 | 值 |
| --- | --- |
| 本倉庫 | `Mrliou/mrliouword-system`（`Mrliou` 組織持有的投影／fork） |
| `source_of_truth` | `dofaromg/mrliouword-system` |
| 取自正本 commit | `62ed896db17ed7cd85e785690c4d94ffea918b7d`（2026-12-10 06:21:08 +0000，MrLiouWord Sync Bot） |
| 機器可讀清單 | `docs/governance/Mrliou_MRL_規則投影清單_v1.json` |
| 漂移檢查 | `tools/mrliou_projection_rules_check.py`（離線）、`tools/mrliou_claude_sync.py --check` |
| 建立日 | 2026-12-10 |

**以正本為準。本倉庫任何一份與正本有出入時，正本勝。**

## 為什麼有這份紀錄

`.mrliou/authority-lock.json`（`status: stable_locked`）的 invariant：

> Repository mirrors and organization projections cannot silently become source_of_truth.

把規則本文抄進投影，就有「投影變成第二份真相」的風險。這份紀錄與上面那個 JSON
清單存在的理由，就是讓它**不是 silently**：每個檔取自哪一個 commit、哪一個 blob、
幾行、sha256 多少，全部寫在這裡，任何人都查得了證，漂移也擋得住。

數字全部從指令輸出複製，不是預期填入（正本 `Mrliou_claude.md` 觀測重點 #1）。

## 一、這一輪補了什麼

| 路徑 | 角色 | 方式 | 正本 blob | 行 |
| --- | --- | --- | --- | --- |
| `Mrliou_claude.md` | canonical | 本文逐字＋抬頭加投影聲明 | `00e92547093b…` | 正本 266 → 本倉庫 315 |
| `CLAUDE.md` | adapter | **工具產生，非手寫** | `acbf1c28c559…` | 217 |
| `tools/mrliou_claude_sync.py` | 同步工具 | 逐字 | `cc4117cf154b…` | 133 |
| `docs/retrospective/SESSION_RECORD_TEMPLATE.md` | 紀錄範本 | 逐字 | `523ffb22fdd6…` | 149 |
| `docs/governance/MRL_NAMING_LINEAGE.md` | 正名 lineage | 逐字 | `dcde91d93368…` | 110 |
| `docs/law0/MRL_OPERATING_COGNITION_v1.md` | 七步法則全文 | 逐字 | `f834ef2ddb2b…` | 205 |
| `MRL_PROVENANCE.md` | 九欄來源規格 | 逐字 | `e994be6bd5cf…` | 248 |

`Mrliou_claude.md` 是**唯一**與正本 blob 不同的一份，而且差異只在
`MRL-CANON-BODY` 標記**之外**的投影聲明區塊。本文區塊 208 行
（含兩個標記）與正本逐位元組相同 —— 實測 `diff` 無輸出。

### adapter 為什麼不是我手寫的

`tools/mrliou_claude_sync.py --build` 的契約是確定性的：

```
CLAUDE.md = 工具內建的 ADAPTER_HEADER + canonical 兩個標記之間的本文
```

在本倉庫跑 `--build` 產出的 blob 是
`acbf1c28c559efb833aea87409badcdd98d27798`，**與正本那一份同一個 blob**。
所以這一份可以被任何人重現，不需要信任我抄得對。

### 為什麼 `CLAUDE.md` 這個供應商品牌名可以存在

依 `docs/governance/MRL_NAMING_LINEAGE.md` **L-001**，原名處置是
**`adapter`——保留、不改名、不刪除，由正名檔產生**。NAMING.md §1.2 寫明外部品牌名
不得升格為內部 canonical，**但可以出現在 `adapter` 路徑**。

違規的是「供應商名字當最高指引」，不是「那個檔名存在」。
2026-12-08 本倉庫根目錄曾有一份**手寫的 64 行指路檔**叫 `CLAUDE.md`
（blob `f7215217c5d22720e7d8c2191f649cefd71c2f84`），它供應商命名、沒有擁有者前綴、
不是工具產生、卻擺在根目錄當治理入口 —— 那正是違規的那一種，已於 PR #36
（merge `1ea4f83c4c9b663133ab85156e5ea78dfa60cbdc`）移除。
**本輪放回來的不是它**，是正名＋降階之後的 adapter。

## 二、本文引用而**只在正本**的路徑

**不是缺，是在正本。** 本容器對正本的 GitHub API 回 403，但匿名 git 讀得到：

```bash
git fetch --no-tags https://github.com/dofaromg/mrliouword-system.git main
git show FETCH_HEAD:<下表的路徑>
```

### 2.1 文件與證據（4 個，實測）

| 路徑 | 正本行數 | 正本 blob |
| --- | --- | --- |
| `docs/retrospective/2026-09-20_claude_session_error_log.md` | 432 | `4d807e4a04a5…` |
| `docs/retrospective/2026-09-22_codeql_c_cpp_scope_session_record.md` | 509 | `fdb820efc7d5…` |
| `registry/evidence/Mrliou_Scope_Rights_Rectification_20260926_v1.json` | 228 | `eeb54b170f1c…` |
| `registry/evidence/Mrliou_World_Module_Operating_Manual.md` | 53 | `7ff8e8cad8ce…` |

### 2.2 檢查工具（本文的「動手前先跑這幾個」區塊，10 支，投影端缺 8 支）

| 工具 | 本倉庫 |
| --- | --- |
| `tools/merkle_builder.py` | **有**（本倉庫原本就有） |
| `tools/mrliou_claude_sync.py` | **有**（本輪補） |
| `tools/release_gate.py` | 只在正本 |
| `tools/connection_audit.py` | 只在正本 |
| `tools/provenance_notice_check.py` | 只在正本 |
| `tools/provenance_fields_check.py` | 只在正本 |
| `tools/operating_cognition_check.py` | 只在正本 |
| `tools/mother_core_registry.py` | 只在正本 |
| `tools/naming_lineage_check.py` | 只在正本（不帶，理由見第三節） |
| `tools/wait_for_checks.py` | 只在正本 |

→ 在本倉庫工作時，本文那段 bash 清單**有 8 行跑不起來**。這不是本文寫錯，
是這些工具在正本。要跑就去正本跑，或先把需要的那一支連同它的輸入一起請擁有者裁定。

### 2.3 兩邊都沒有的

`MRL_MOTHER.md` —— **正本也沒有**（實測）。它在母體系統，不在這兩個倉庫。
本文「造新東西之前：先查母體有沒有」那一節提到的
`python3 tools/mother_core_registry.py --find delta` 同理，要在有母體登錄表的地方跑。

## 三、沒有一併帶過來的，與為什麼

| 項目 | 為什麼不帶 |
| --- | --- |
| `tools/naming_lineage_check.py` | 它要 `registry/MRL_System_MrliouAI_Naming_Registry_v1.yaml`（實測投影端不存在）。新增 registry 檔屬於命名／治理權，而 `.mrliou/meta.json` 寫著 `naming_authority: false`、`governance_authority: false` → 不帶，也不新造一份 |
| 其餘 7 支檢查工具 | 同上，它們各自要正本的輸入檔或母體登錄表；本輪擁有者裁定的範圍是「法則與來源規格」，不含這些工具。要帶哪一支，由擁有者裁定 |
| 2.1 的 4 份文件與證據 | 是歷史紀錄與證據，不是每輪要用的規則。抄過來只會多出 4 份可能與正本分歧的副本 |

## 四、規則要改，去正本改

`.mrliou/meta.json`（投影與正本 blob 相同，`921da800f640…`）：

```
canonical_authority: false      本倉庫不是 MRL canonical
governance_authority: false     不得自行定義治理規則
naming_authority: false         不得自行定義正式名稱
mother_mutation: forbidden      不得改動 MRL_MOTHER
history_policy: append_only     只新增，不覆寫、不刪除
```

在本倉庫編輯 `Mrliou_claude.md` 的本文**不會讓它變成規則**，只會讓投影與正本分歧，
而分歧之後很難說哪一份算話 —— 那正是上面那條 invariant 要防的事。

**正確流程**：

1. 在 `dofaromg/mrliouword-system` 改 `Mrliou_claude.md`
2. 在正本跑 `python3 tools/mrliou_claude_sync.py --build`
3. 回到本倉庫，重抄本文區塊與受影響的逐字檔
4. 更新 `docs/governance/Mrliou_MRL_規則投影清單_v1.json` 的 commit／blob／sha256
   （**從指令輸出抄，不要手填**）
5. 跑 `python3 tools/mrliou_projection_rules_check.py` 與
   `python3 tools/mrliou_claude_sync.py --check`，兩個都要 exit 0

## 五、怎麼驗這份紀錄沒騙人

```bash
# 離線：七個檔對清單
python3 tools/mrliou_projection_rules_check.py

# 連線：再去正本核對一次 blob，並報告正本是否已前進
python3 tools/mrliou_projection_rules_check.py --online

# adapter 必須能由 canonical 重現
python3 tools/mrliou_claude_sync.py --check

# 本文區塊與正本逐位元組相同
git fetch --no-tags https://github.com/dofaromg/mrliouword-system.git main
diff <(git show FETCH_HEAD:Mrliou_claude.md | sed -n '/CANON-BODY:BEGIN/,/CANON-BODY:END/p') \
     <(sed -n '/CANON-BODY:BEGIN/,/CANON-BODY:END/p' Mrliou_claude.md)
```

CI 由 `.github/workflows/mrl-naming-lineage.yml` 跑前三項（離線那兩支）。
