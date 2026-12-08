# CLAUDE.md（投影端指路檔）

**這個檔不是規則本體，只是指路。** 規則正本在
[`dofaromg/mrliouword-system`](https://github.com/dofaromg/mrliouword-system)：

| 規則 | 正本路徑 | 本輪實測 |
|---|---|---|
| 工作規章 | `CLAUDE.md` | 217 行 |
| session 紀錄格式 | `docs/retrospective/SESSION_RECORD_TEMPLATE.md` | 149 行，定義九個必備章節 |

兩者實測於正本 commit `647d95503b66812a364616adc31953d5e5b453cd`（2026-12-08）。
**以正本為準。** 本檔與正本有任何出入時，正本勝。

## 為什麼這裡只放指路、不放全文

`.mrliou/authority-lock.json`（`status: stable_locked`）的 invariant：

> Repository mirrors and organization projections cannot silently become source_of_truth.

這個倉庫是 `Mrliou` 組織持有的投影（fork），`source_of_truth` 是
`dofaromg/mrliouword-system`。把規章全文複製進來會讓兩份有機會分歧，
而分歧之後很難說哪一份算話 —— 那正是上面那條 invariant 要防的事。
所以這裡只留指路，擁有者 2026-12-08 裁定「加一個指路檔」。

## 為什麼需要這個檔（實測得到的缺口）

2026-12-08 實測：投影 main 上**既沒有** `CLAUDE.md`，**也沒有**
`docs/retrospective/SESSION_RECORD_TEMPLATE.md`（tree 列表、檔案系統、`HEAD` 三個
獨立檢查都確認）。結果是：在投影端工作的 agent 會在**規則檔不在手邊**的狀態下
引用它們。實際後果已經發生 ——
`docs/retrospective/2026-12-08_C雙寫實作_session_record.md` 的第八節寫成了「未改動」，
而範本與正本 `CLAUDE.md` 要求的第八節是「我自己的行為與提問」＋
**觀測重點逐條回答**。見該檔追加七。

## 在投影端工作前要先做的事

1. 先讀正本的 `CLAUDE.md` 與 `SESSION_RECORD_TEMPLATE.md`（本 session 的容器對正本的
   GitHub API 是 403，但**匿名 git 讀得到**：
   `git fetch --no-tags https://github.com/dofaromg/mrliouword-system.git main`
   之後 `git show FETCH_HEAD:CLAUDE.md`）
2. 每一輪結束前在 `docs/retrospective/` 留 `YYYY-MM-DD_<主題>_session_record.md`
3. 第八節**必須**逐條回答觀測重點：本輪有沒有發生、發生幾次、各在哪條指令。
   **寫「無」也要寫。**

## 九個必備章節（只列標題，完整定義看正本範本）

1. 一、起點
2. 二、查證過程與證據
3. 三、角色與平台的作為
4. 四、我在本輪犯的錯
5. 五、驗不了的 delta
6. 六、交付物與實測輸出
7. 七、當前狀態
8. 八、我自己的行為與提問（**含觀測重點逐條回答**）
9. 九、矛盾處（與第四節分開）

## 兩條最容易犯的（正本 `CLAUDE.md` 已指名，2026-12-08 兩邊各犯一次）

- **「不存在」其實是「我沒查到」**（正本 `CLAUDE.md:27`）。
  2026-12-08 實例：查 `merkle_new.json` 漏了 `.mrliou/` 前綴，兩個 session
  各自把偽陰性寫成「該檔不存在」。正確路徑是 `.mrliou/merkle_new.json`，兩邊都存在。
- **在指令執行前就寫下結果**（觀測重點 #1）。計數、SHA、狀態、
  「應該是 X」、commit message 裡的統計與「零刪除」之類的模板句 ——
  任何數字與狀態**只能從指令輸出複製**。
