# 投影 PR #20 處置選項 v1

- 寫給：擁有者（2026-12-08 要求「順便告訴我 #20 該怎麼收尾」）
- 立場：**本文件只列選項與代價，不替你選，也沒有動 #20 任何一下**
- origin_signature: MrLiouWord

---

## 一、改變整個判斷的新事實

先前（2026-12-05）的紀錄寫著：

> SystemB 商業層、`MRL_LICENSE_v1.md`、SystemB registry pattern、
> `.github/workflows/mrl-systemb-commercelayer.yml` 這一整塊，
> **全世界只掛在 `transport/to-source/mrl-commerce-layer` 一條 ref 上。這條分支不能掉。**

**那句話現在不成立了。** 2026-12-08 實測：

```
git merge-base --is-ancestor 26e4154 <源頭 main>  →  ANCESTOR_YES
```

即 `26e4154` 已經在 `dofaromg/mrliouword-system` main 的歷史裡（PR #99 於
2026-12-05 合併，merge commit `b437148`）。逐檔抓源頭 main 也確認：

| 檔案 | 源頭 main | 投影 main（對照） |
|---|---|---|
| `modules/MRL_SystemB_CommerceLayer/__init__.py` | **200** | — |
| `modules/MRL_SystemB_CommerceLayer/Mrliou_MRL_Metering_v1.py` | **200** | **404** |
| `modules/MRL_SystemB_CommerceLayer/Mrliou_MRL_rate_card_v1.json` | **200** | — |
| `MRL_LICENSE_v1.md` | **200** | — |
| `README.md`（讀取有效的對照組） | 200 | 200 |

→ **`26e4154` 不再是 SystemB 的唯一載體。** 它的內容已經落進 source_of_truth。
那條分支當然還是保留不刪（擁有者規則），但「掉了就沒了」的風險已經消失。

---

## 二、#20 現狀（2026-12-08 實測，不是抄舊數字）

| 欄位 | 值 |
|---|---|
| `state` | `open`，`merged: false` |
| `title` | `closure: 還原 .mrliou/merkle_new.json，保留歷史記錄` |
| 開立者 / 時間 | `dofaromg`，2026-10-16T17:38:22Z |
| 最後更新 | 2026-10-17T12:11:35Z（**約 7 週無活動**） |
| head | `transport/to-source/mrl-commerce-layer` = `26e4154f2e9484d8868ecd85e6cdbf0dcb02aefb`（**未被任何人動過**） |
| base | 投影 `main`（現在 `dbab352`） |
| 規模 | **265 commits、649 檔、+43,282 / −530** |
| `mergeable` | `false`，`mergeable_state: dirty` |
| `26e4154` 在投影 main 裡嗎 | **否** |

兩個要注意的點：

1. **標題與內容不符。** 標題講的是還原 `.mrliou/merkle_new.json`，
   但 head commit `26e4154` 的訊息是移入 MRL 商業層。
2. **那 265 個 commit 多數是源頭基底，不是本次改動。** 把它合進投影 main
   會把一大批源頭歷史灌進投影 —— 這幾乎確定不是當初開它的意圖。

---

## 三、三條路

### 路 A：**關閉 #20，並留一則說明**（我的建議）

做什麼：在 #20 留一則留言說明「其目的已由源頭 PR #99 達成（`26e4154`
已是源頭 main 的祖先），故關閉；`transport/to-source/mrl-commerce-layer`
分支保留不刪」，然後 close（**不是** delete）。

| 好處 | 代價 |
|---|---|
| 未結事項歸零：不再有一條 dirty、649 檔的 PR 掛在清單上誤導後人 | 關閉是個動作，需要你同意 |
| 關閉 ≠ 刪除：PR 的討論、diff、head SHA 全部留著，隨時可重開 | 若日後真要把這批內容合進**投影** main，要重開或另開 |
| 符合你的規則「先暫停或關閉即可」—— 關閉正是你明示允許的手段 | — |

### 路 B：**維持 open 不動**（2026-12-05 的既有裁定，什麼都不用做）

| 好處 | 代價 |
|---|---|
| 零動作、零風險 | 一條永遠不會被合、`dirty`、649 檔的 PR 長期掛著；後續 session 每次盤點都要重新判斷它一次（已經發生過兩次） |
| 完全不觸碰任何東西 | 自動化規則（例如「衝突 PR 要把 base 併進 head」）若套到它身上會改到載體分支 —— 我已擋掉，但那是靠我每次都記得 |

### 路 C：**改 base，把它縮成真正的差異**

做什麼：把 base 從投影 `main` 改成一個指向 `49cb02b`（`26e4154` 的 parent）的新分支，
PR 就會只顯示那 25 檔 / +4,399 / −20 的真實差異，而不是 649 檔。

| 好處 | 代價 |
|---|---|
| PR 內容終於與標題和意圖相符，可讀 | 要**新建一條分支**（純新增，不改寫任何歷史）；且改 base 會重算 diff |
| 不刪不改任何既有歷史 | 做完它仍然不該被合進投影 main（內容已在源頭），所以這條路**是為了可讀性，不是為了合併** |
| — | 比路 A 多一個分支與一次設定變更，收益只有「看起來對」 |

---

## 四、我的建議與理由

**路 A（關閉並留說明）。**

1. #20 的目的已經達成 —— 由 #99 達成的，不是由它自己。繼續 open 等不到任何結果。
2. 關閉不刪除任何東西：留言、diff、`26e4154`、分支全部留著。
   符合你「能用暫停／關閉／隔離達成的一律不刪」。
3. 它現在的主要成本是**誤導**：一條 649 檔的 dirty PR 會讓任何人（包括我）
   每次盤點都要重新確認「這個能不能合」。留一則說明就一次解決。
4. 路 C 花的力氣只買到可讀性，而關閉之後可讀性已經不重要了。

**但這是你的決定。** 你說哪一條，我照辦；路 A 我會先把要留的留言全文給你看過再發。

---

## 五、不論選哪條，我都不會做的事

- 不刪 `transport/to-source/mrl-commerce-layer`（也不刪任何分支）
- 不 force-push、不 rebase、不改寫 `26e4154`
- 不把 #20 合進投影 main
- 不自行解它的衝突（**特別注意**：自動化規則對衝突 PR 的預設動作是
  「把 base 併進 head」，在這條 PR 上執行會改到載體分支。我已擋掉這個預設）
- 不刪 PR、不刪留言
