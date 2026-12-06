"""Mrliou MRL LAW-2 可逆往返查詢報告。

module: Mrliou_MRL_Law2_Report_v1
version: 1.0.0
origin_signature: MrLiouWord
particle: fx.trace.anchor (錨定 / 創建檢查點) + fx.trace.merkle (Merkle 驗證)

對應母體：core/particle_dict.json 的 philosophy「怎麼過去，就怎麼回來」。
LAW-2 的可逆往返（to_unified → from_unified → 原列）就是 Trace → Replay 這一段，
本模組產出的報告是那一段的證據。證據不能說謊，所以這份報告：

1. 永不丟例外。失敗是報告要表達的「資料」，不是讓報告消失的例外。
   原本的 verify_law2 在有違規時丟 RoundtripViolation，結果是最需要報告的時候
   根本沒有報告。
2. 抽樣就明寫抽樣。原本回傳 checked=100 卻不說母體有 250 列，讀起來與全驗通過
   完全一樣——那是把局部觀測升格成全局結論。這裡用 total_rows / sampled /
   coverage / global_claim 四個欄位把範圍講死。
3. 失敗全部列出，不截斷。原本例外訊息只帶 failures[:5]，其餘丟失。
   依 LAW-2「只定位、不刪除」，每一筆都要能指回原列。
4. 必填環境。依喚醒規則，沙盒結果不得寫成 DL580 實機結果，所以呼叫端必須明講
   自己在哪裡跑，報告原文帶出。
5. 報告自身帶 MRL 身分與簽名，不是一包看不出所屬的通用鍵名。

rows 只走一遍。抽樣預設最多讀取 sample_n 列；只有明確指定
count_total=True 才會掃描其餘來源以計數。未知總數不推測為全局驗證。
"""

from __future__ import annotations

from itertools import islice
from typing import Any, Dict, Iterable, List, Mapping, Optional

try:  # 套件內匯入（從母體 import modules.MRL_SystemA_ParticleLayer 時）
    from .Mrliou_MRL_Provenance_v1 import (
        MRL_OWNED,
        ORIGIN_SIGNATURE,
        PROVENANCE_STATES,
        UNSIGNED_PENDING,
        Mrliou_MRL_classify_source,
        Mrliou_MRL_locate,
    )
except ImportError:  # 相容既有用法：cd 進本目錄後直接 import
    from Mrliou_MRL_Provenance_v1 import (  # type: ignore[no-redef]
        MRL_OWNED,
        ORIGIN_SIGNATURE,
        PROVENANCE_STATES,
        UNSIGNED_PENDING,
        Mrliou_MRL_classify_source,
        Mrliou_MRL_locate,
    )

REPORT_NAME = "Mrliou_MRL_Law2_Report"
REPORT_VERSION = "1.0.0"

ENV_SANDBOX = "sandbox"
ENV_DL580 = "dl580"
ENV_UNSPECIFIED = "unspecified"
KNOWN_ENVIRONMENTS = (ENV_SANDBOX, ENV_DL580, ENV_UNSPECIFIED)

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"

#: 來源可迭代物自己丟例外時，記在 failures 裡的 reason。
#: 與某一列內容不可逆（RoundtripMismatch）分開命名：那是「這一列有問題」，
#: 這是「後面還有幾列從此無從得知」，兩者的補救動作完全不同。
SOURCE_FAILURE_REASON = "RowSourceFailure"


def Mrliou_MRL_build_law2_report(
    adapter: Any,
    rows: Iterable[Mapping[str, Any]],
    environment: str,
    sample_n: Optional[int] = None,
    count_total: bool = False,
    catch_errors: bool = True,
) -> Dict[str, Any]:
    """驗證 LAW-2 可逆往返並回傳一份不會說謊的報告。

    Args:
        adapter: 任一 SystemAAdapter 實例。
        rows: 來源列。只走一遍。
        environment: 必填。這次驗收實際跑在哪裡（sandbox / dl580）。
        sample_n: 只驗前 N 列；None 表示全驗。
        count_total: 達到 sample_n 之後是否繼續把剩下的列「數完」以求出
            total_rows。預設 False，抽樣讀取有界。指定 True 會把整個
            可迭代物走完——對資料庫 cursor 是整表掃描，對無界的產生器則永不返回。
            呼叫端若需要「到 sample_n 就停」的有界消耗，傳 False：此時不會謊報
            總數，而是 total_rows=None、total_rows_known=False、coverage=None。
        catch_errors: 轉換過程中丟出的例外是否收進報告（預設 True，報告因此
            永不丟例外）。**來源 `rows` 自己在中途丟出的例外也算在內**：那時
            報告仍然回傳，已驗完的結果留在裡面，來源失敗記成一筆
            reason=SOURCE_FAILURE_REASON 的 failure，並且 source_failed=True、
            total_rows_known=False——剩下有幾列無從得知，絕不補一個總數。
            傳 False 則例外原樣往外傳，型別與訊息都不被改寫——既有的
            verify_law2 需要這個行為來維持它原本的合約。

    Returns:
        報告字典。status 由實際結果決定；global_claim 只有在「全驗、總數已知、
        且全數通過」時才為 True——局部觀測永遠不得被讀成全局結論。
    """
    env = str(environment).strip() or ENV_UNSPECIFIED

    total_rows = 0
    checked = 0
    stopped_early = False
    failures: List[Dict[str, Any]] = []
    provenance_counts: Dict[str, int] = {state: 0 for state in PROVENANCE_STATES}
    unsigned_located: List[str] = []
    foreign_located: List[str] = []

    bounded = sample_n is not None and not count_total
    selected_rows = islice(rows, max(0, sample_n)) if bounded else rows

    # 來源用手動 next() 走，而不是 for：`for row in ...` 時來源自己丟出的例外
    # （DB cursor 斷線、產生器內部出錯）會直接穿出這個函式，把已經驗完的
    # failures 與三態計數一起帶走——已觀測到的違約因此查不到了，正是 LAW-2
    # 「只定位、不刪除」要避免的事。catch_errors=True 的合約是報告永不丟
    # 例外，而那個合約原本只擋住 adapter.roundtrip_check 的例外。
    iterator = iter(selected_rows)
    source_exhausted = False
    source_failed = False
    while True:
        try:
            row = next(iterator)
        except StopIteration:
            # bounded 時 iterator 是 islice，它用完**不等於**原來源走完：
            # 抽一筆、來源還有三筆時，islice 一樣會 StopIteration，而原來源
            # 下一次 next() 照樣吐得出東西。要確認來源真的空了只能多取一筆，
            # 那就破壞了有界消耗。所以只有兩種情況算真的走完：沒有設上限，
            # 或是驗到的筆數還沒到上限（來源先用完了）。其餘留 False，
            # 不猜。
            source_exhausted = (
                not bounded or checked < max(0, sample_n or 0)
            )
            break
        except Exception as exc:
            if not catch_errors:
                # 既有合約：例外原樣往外傳，型別與訊息都不被改寫。
                raise
            source_failed = True
            failures.append(
                {
                    "located": f"row-source:after-row-{total_rows}",
                    "reason": SOURCE_FAILURE_REASON,
                    "detail": str(exc),
                    "exception": type(exc).__name__,
                    "source_provenance": None,
                }
            )
            break

        if sample_n is not None and checked >= sample_n:
            # 已達抽樣上限：只計數，不再驗證，讓 total_rows 保持誠實。
            total_rows += 1
            continue

        total_rows += 1
        fallback = f"row-{total_rows}"

        checked += 1
        mapping = dict(row)

        state = Mrliou_MRL_classify_source(mapping)
        provenance_counts[state] = provenance_counts.get(state, 0) + 1
        located = Mrliou_MRL_locate(mapping, fallback)

        if state == UNSIGNED_PENDING:
            unsigned_located.append(located)
        elif state != MRL_OWNED:
            foreign_located.append(located)

        if not catch_errors:
            # 例外原樣往外傳：型別、訊息與 traceback 都不被改寫。
            if not adapter.roundtrip_check(mapping):
                failures.append(
                    {
                        "located": located,
                        "reason": "RoundtripMismatch",
                        "detail": "from_unified(to_unified(row)) != row",
                        "source_provenance": state,
                    }
                )
            continue

        try:
            reversible = adapter.roundtrip_check(mapping)
        except Exception as exc:  # 報告要表達失敗，不是被失敗打斷
            failures.append(
                {
                    "located": located,
                    "reason": type(exc).__name__,
                    "detail": str(exc),
                    "source_provenance": state,
                }
            )
            continue

        if not reversible:
            failures.append(
                {
                    "located": located,
                    "reason": "RoundtripMismatch",
                    "detail": "from_unified(to_unified(row)) != row",
                    "source_provenance": state,
                }
            )

    if bounded and checked >= max(0, sample_n):
        stopped_early = True

    # stopped_early 表示為了有界消耗而提前停下，source_failed 表示來源中途
    # 死掉；兩者剩下有幾列都無從得知。此時絕不猜一個總數：寧可明說「總數
    # 未知」，也不要讓局部看起來像全局。來源死掉時同樣不得自稱「全驗」。
    total_rows_known = not stopped_early and not source_failed
    sampled = (
        stopped_early
        or source_failed
        or (sample_n is not None and total_rows > checked)
    )
    total_value: Optional[int] = total_rows if total_rows_known else None
    coverage: Optional[float] = None
    if total_rows_known:
        coverage = 1.0 if total_rows == 0 else round(checked / total_rows, 6)
    status = STATUS_PASS if not failures else STATUS_FAIL

    return {
        # 報告自身的 MRL 身分與權威簽名
        "Mrliou_MRL_report": REPORT_NAME,
        "Mrliou_MRL_version": REPORT_VERSION,
        "origin_signature": ORIGIN_SIGNATURE,
        "law": "LAW-2",
        "table": getattr(adapter, "table_name", "unknown"),
        "domain": getattr(adapter, "domain", "unknown"),
        # 驗收範圍：抽樣絕不偽裝成全驗
        "total_rows": total_value,
        "total_rows_known": total_rows_known,
        "checked": checked,
        "sampled": sampled,
        "coverage": coverage,
        "global_claim": total_rows_known and not sampled and not failures,
        # 來源是否真的走完。只有「確定走完」才為 True：抽樣到達上限時留
        # False，因為那時來源還有沒有下一筆無從得知（確認就得多取一筆）。
        # source_failed 為 True 時「總數未知」的原因是來源中途失敗，不是為了
        # 有界消耗提前停止——兩者不得混為一句話。
        "source_exhausted": source_exhausted,
        "source_failed": source_failed,
        # 結果：由實際狀況決定，失敗全部列出不截斷
        "status": status,
        "failures": failures,
        "failure_count": len(failures),
        # 來源權威三態
        "provenance": dict(provenance_counts),
        "unsigned_pending_located": unsigned_located,
        "foreign_marked_located": foreign_located,
        # 環境：沙盒結果不得被讀成 DL580 實機結果
        "environment": env,
        "environment_known": env in KNOWN_ENVIRONMENTS,
    }


def Mrliou_MRL_format_law2_report(report: Mapping[str, Any]) -> str:
    """把報告排成人看的一段文字，範圍與環境一律寫在裡面。"""
    checked = report.get("checked")
    total = report.get("total_rows")
    if not report.get("sampled"):
        scope = f"全驗 {checked} 列"
    elif report.get("total_rows_known"):
        scope = f"抽樣 {checked}/{total} 列（覆蓋率 {report.get('coverage')}）"
    elif report.get("source_failed"):
        # 總數未知的原因要講對：來源死掉與有界抽樣的補救動作完全不同。
        scope = f"驗了 {checked} 列（總數未知：來源中途失敗，見 failures）"
    else:
        scope = f"抽樣 {checked} 列（總數未知：為有界消耗提前停止）"

    if report.get("global_claim"):
        claim = "可以"
    else:
        claim = "不可（範圍不足或有失敗）"

    env = str(report.get("environment"))
    if not report.get("environment_known"):
        env = f"{env}（未知環境名，原文帶出）"

    prov = report.get("provenance", {})
    prov_text = "  ".join(
        f"{state}={prov.get(state, 0)}" for state in PROVENANCE_STATES
    )

    head = (
        f"{report.get('Mrliou_MRL_report')}"
        f" v{report.get('Mrliou_MRL_version')}"
        f" — {report.get('table')}"
        f" [{report.get('law')}] {report.get('status')}"
    )
    lines = [
        head,
        f"  範圍      : {scope}",
        f"  全局結論  : {claim}",
        f"  環境      : {env}",
        f"  來源權威  : {prov_text}",
        f"  簽名      : {report.get('origin_signature')}",
    ]

    unsigned = report.get("unsigned_pending_located") or []
    if unsigned:
        lines.append("  未簽名待定: " + ", ".join(unsigned))
    foreign = report.get("foreign_marked_located") or []
    if foreign:
        lines.append("  他方簽名  : " + ", ".join(foreign))
    for failure in report.get("failures", []):
        lines.append(
            f"  失敗      : {failure['located']}"
            f" {failure['reason']} — {failure['detail']}"
        )
    return "\n".join(lines)

