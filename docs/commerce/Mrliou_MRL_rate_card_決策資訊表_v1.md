# rate card 決策資訊表 v1 — 給權利人填價用

- 日期：2026-12-06
- 對象檔案：`modules/MRL_SystemB_CommerceLayer/Mrliou_MRL_rate_card_v1.json`（在源頭 `dofaromg/mrliouword-system`）
- **本文件不含任何價格，也不建議任何價格。** 定價是權利人（Mr.liou）的決定。
  這裡只整理「要填哪些格、每格的計價依據是什麼、填錯會怎樣」。

## 現況（實讀源頭 main）

八格全是 `null`，含幣別：

```
NULL  /currency
NULL  /rates/corpus_license/seat_year
NULL  /rates/corpus_license/corpus_scope
NULL  /rates/particle_sdk/particle_conversion
NULL  /rates/particle_sdk/sdk_call
NULL  /rates/private_deployment/deployment_case
NULL  /rates/private_deployment/maintenance_year
NULL  /rates/verification_report/audit_report
```

檔案自己寫的規則（逐字）：

> 每一筆單價都刻意留 null。定價是權利人（Mr.liou）的決定，程式不代填；
> 未填前 `Mrliou_MRL_rate` 會丟 `MrliouMRLUnpricedUnitError`，不以 0 計價。

> 幣別與單價一樣是計價的前提。`currency` 為 null 時即使單價填了也不輸出金額
> —— 沒有幣別的數字無法據以請款。填 ISO 4217 代碼，例如 TWD / USD。

## 要填的八格

### 0. 幣別

| 欄位 | `currency` |
|---|---|
| 格式 | ISO 4217 三碼，例如 `"TWD"`、`"USD"` |
| 為什麼是前提 | 它為 `null` 時，**單價填了也不輸出金額** |
| 要一併想的 | 單一幣別還是分區定價？現在的 schema 只有一個 `currency`，分區定價需要改 schema（會撞 deployment_boundary）—— 若要分區，先說 |

### 1. `corpus_license`（語料授權軸）

| 單位 | 計價依據 | 要決定的 |
|---|---|---|
| `seat_year` | 每個使用席位、每年 | 一席是一個人還是一個帳號？離職換人算不算新席？ |
| `corpus_scope` | 每一個語料範圍 | 「一個範圍」的邊界由誰認定？按資料量、按主題、還是按一份清單？ |

### 2. `particle_sdk`（粒子 SDK 軸）

| 單位 | 計價依據 | 要決定的 |
|---|---|---|
| `particle_conversion` | 每一次粒子轉換 | 失敗的轉換算不算？重試算一次還是多次？ |
| `sdk_call` | 每一次 SDK 呼叫 | 量級差很大的單價 —— 要不要階梯？**現在的 schema 一格只能放一個單價，階梯定價需要改結構，若要請先說** |

### 3. `private_deployment`（私有部署軸）

| 單位 | 計價依據 | 要決定的 |
|---|---|---|
| `deployment_case` | 每一個部署案 | 一案的範圍（單機／叢集／多站點）？DL580 自用算不算一案？ |
| `maintenance_year` | 每年維護 | 含什麼（版本更新／事故處理／SLA）？不含什麼？ |

### 4. `verification_report`（驗證報告軸）

| 單位 | 計價依據 | 要決定的 |
|---|---|---|
| `audit_report` | 每一份稽核報告 | 一份的工作量差異（快速核對 vs 完整稽核）要不要分級？ |

## 不在那八格裡、但會影響金額的兩件事

### 四捨五入

rate card 自己寫：

> 四捨五入位數與方式刻意不訂，那與費率同屬權利人的商業決定；報告輸出的是精確值。

目前金額全程 `Decimal` 精確計算、報告輸出精確值，**沒有做任何四捨五入**。
真正請款時需要決定：小數幾位、哪種進位（`ROUND_HALF_UP`／`ROUND_HALF_EVEN`／`ROUND_DOWN`）、
以及在哪一步做（每筆 round 後相加，或相加後才 round —— 兩者結果會不同）。
**這條沒決定之前，報告上的數字不能直接當請款金額。**

### 格式

單價可以填數字或十進位字串（例如 `"0.1"`）。
**建議填字串**，理由：JSON 的數字在某些解析器會先變成二進位浮點，
`0.1` 就不再是 `0.1`。填 `"0.1"` 可以確保全程走 `Decimal`。
這是格式建議，不是價格建議。

## 填好之後會發生什麼（行為說明，非待辦）

- `Mrliou_MRL_rate` 不再丟 `MrliouMRLUnpricedUnitError`，該單位開始可計價
- `Mrliou_MRL_price` 以 `Decimal` 精確乘加
- **部分填也能用**：填了的單位可計價，沒填的仍然丟例外、不以 0 計價。
  所以不需要八格一次填完

## 我沒做也不會做的事

- 不填任何價格、不建議任何價格區間、不「參考市場行情」
- 不改 `Mrliou_MRL_rate_card_v1.json`（它在源頭，且定價是權利人的決定）
- 不改 `status: "rates_pending_rights_holder"`
