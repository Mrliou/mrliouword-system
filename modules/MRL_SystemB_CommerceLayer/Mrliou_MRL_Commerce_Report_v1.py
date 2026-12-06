"""Mrliou MRL 授權與用量稽核報告。

module: Mrliou_MRL_Commerce_Report_v1
version: 1.0.0
origin_signature: MrLiouWord
particle: fx.trace.merkle  (Merkle 驗證, dom=trace, act=verify)

沿用 Mrliou_MRL_Law2_Report_v1 立下的「不會說謊」合約，一條都不打折：

1. 永不丟例外。違約與壞帳是報告要表達的**資料**，不是讓報告消失的例外。
2. 抽樣就明寫抽樣。total_rows / total_rows_known / checked / sampled /
   coverage / global_claim 六欄把範圍講死，局部觀測不得升格成全局結論。
3. 失敗全部列出，不截斷。依 LAW-2「只定位、不刪除」，每一筆都要能指回原處。
4. environment 必填。沙盒結果不得被寫成 DL580 實機結果。
5. 報告自身帶 MRL 身分與簽名，不是一包看不出所屬的通用鍵名。

另外多帶兩件商業層才有的事實：
- network_phase 與 phase_known：對外授權在 Phase 1 下不成立，報告要講出
  自己是在哪個階段下做的判定；階段讀不到就 phase_known=False，
  「不知道」不會被讀成「已開放」。
- unpriced：有用量但費率未填的 (環境, 軸別, 單位)。逐一列出，不以 0 計價
  充數。同一個單位在兩個環境都沒有費率就是兩筆——但「幾個單位未定價」要算
  相異的 (軸別, 單位)，不是算這個列表的長度。
- currency 與 Decimal 金額：金額以精確的十進位字串輸出並附幣別。沒有幣別就
  不是可請款的金額；用二進位浮點算出的 0.30000000000000004 也不是。
- 壞帳逐筆列出：帳本裡軸別、單位或 qty 不合法的列不會被靜默跳過。那種跳過
  會讓報告說 PASS 而真實用量憑空消失。
- 用量按 (environment, 軸別, 單位) 分列，並附 environments 分布：帳本裡
  environment 與本次宣告不符的列逐筆列成 failure（EnvironmentMismatch），
  global_claim 因此自動變 False。100 筆 sandbox 以 dl580 出報告不會是 PASS。

本函式**永不丟例外**這件事涵蓋費率表本身：他方簽名的費率表、沒有幣別的費率表、
帳本裡的未知單位，全部變成報告裡的 failure，而不是把報告炸掉。
"""

from __future__ import annotations

from decimal import Decimal
from itertools import islice
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

try:  # 套件內匯入
    from ..MRL_SystemA_ParticleLayer.Mrliou_MRL_Provenance_v1 import (
        Mrliou_MRL_locate,
    )
    from .Mrliou_MRL_License_v1 import (
        COMMERCE_AXES,
        FOREIGN_CLAIMED,
        GRANT_STATES,
        MRL_GRANTED,
        ORIGIN_SIGNATURE,
        UNGRANTED_PENDING,
        Mrliou_MRL_check_signature_retention,
        Mrliou_MRL_read_network_phase,
    )
    from .Mrliou_MRL_License_v1 import MrliouMRLCommerceError
    from .Mrliou_MRL_Metering_v1 import (
        MrliouMRLUnpricedUnitError,
        AXIS_UNITS,
        USAGE_ENVIRONMENT_UNSPECIFIED,
        Mrliou_MRL_invalid_usage,
        Mrliou_MRL_rate,
        Mrliou_MRL_exact_add,
        Mrliou_MRL_exact_mul,
        Mrliou_MRL_rate_card_currency,
        Mrliou_MRL_record_environment,
        Mrliou_MRL_sum_usage,
        Mrliou_MRL_usage_problem,
    )
except ImportError:  # 相容 cd 進本目錄後直接 import
    import sys

    sys.path.insert(
        0, str(Path(__file__).resolve().parents[1] / "MRL_SystemA_ParticleLayer")
    )
    from Mrliou_MRL_Provenance_v1 import (  # type: ignore[no-redef]
        Mrliou_MRL_locate,
    )
    from Mrliou_MRL_License_v1 import (  # type: ignore[no-redef]
        COMMERCE_AXES,
        FOREIGN_CLAIMED,
        GRANT_STATES,
        MRL_GRANTED,
        ORIGIN_SIGNATURE,
        UNGRANTED_PENDING,
        Mrliou_MRL_check_signature_retention,
        Mrliou_MRL_read_network_phase,
    )
    from Mrliou_MRL_License_v1 import (  # type: ignore[no-redef]
        MrliouMRLCommerceError,
    )
    from Mrliou_MRL_Metering_v1 import (  # type: ignore[no-redef]
        MrliouMRLUnpricedUnitError,
        AXIS_UNITS,
        USAGE_ENVIRONMENT_UNSPECIFIED,
        Mrliou_MRL_invalid_usage,
        Mrliou_MRL_rate,
        Mrliou_MRL_exact_add,
        Mrliou_MRL_exact_mul,
        Mrliou_MRL_rate_card_currency,
        Mrliou_MRL_record_environment,
        Mrliou_MRL_sum_usage,
        Mrliou_MRL_usage_problem,
    )

REPORT_NAME = "Mrliou_MRL_Commerce_Report"
REPORT_VERSION = "1.0.0"

ENV_SANDBOX = "sandbox"
ENV_DL580 = "dl580"
#: 直接取 Metering 的常數，不另寫一份字面值：兩處各寫一次就會漂移，
#: 而「未指明」這個名字同時是加總維度的 key 與報告的環境名。
ENV_UNSPECIFIED = USAGE_ENVIRONMENT_UNSPECIFIED
KNOWN_ENVIRONMENTS = (ENV_SANDBOX, ENV_DL580, ENV_UNSPECIFIED)

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"


def Mrliou_MRL_build_commerce_report(
    artifacts: Iterable[Mapping[str, Any]],
    environment: str,
    usage_records: Optional[Iterable[Mapping[str, Any]]] = None,
    rate_card: Optional[Mapping[str, Any]] = None,
    sample_n: Optional[int] = None,
    count_total: bool = False,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """檢查載體是否保留簽名、彙總用量，回一份不會說謊的報告。

    Args:
        artifacts: 受授權的載體紀錄。只走一遍，只讀不改。
        environment: 必填。這次稽核實際跑在哪裡（sandbox / dl580）。
        usage_records: 計量帳本的紀錄（Mrliou_MRL_read_usage 的輸出）。
        rate_card: 費率表。給了才算金額；未填價的單位列進 unpriced。
        sample_n: 只檢查前 N 筆；None 表示全檢。
        count_total: 達到 sample_n 後是否把剩下的「數完」以求出 total。
            預設 False——有界消耗，對無界來源不會卡死。此時不謊報總數，
            而是 total_rows=None、total_rows_known=False、coverage=None。
        repo_root: 覆寫 registry 的尋找起點（測試用）。

    Returns:
        報告字典。status 由實際結果決定；global_claim 只有在「全檢、總數已知、
        且無任何違約與壞帳」時才為 True。
    """
    env = str(environment).strip() or ENV_UNSPECIFIED
    network_phase, phase_known = Mrliou_MRL_read_network_phase(repo_root)

    total_rows = 0
    checked = 0
    stopped_early = False
    failures: List[Dict[str, Any]] = []
    grant_counts: Dict[str, int] = {state: 0 for state in GRANT_STATES}
    ungranted_located: List[str] = []
    foreign_located: List[str] = []

    # 有界抽樣：預設只讀 sample_n 筆，連第 N+1 筆都不向來源索取。
    # 與 Mrliou_MRL_Law2_Report_v1 同一作法——在迴圈裡才 break 已經晚了，
    # 那一刻產生器已經被要求產出下一筆（對 DB cursor 就是多一次取值）。
    bounded = sample_n is not None and not count_total
    selected = islice(artifacts, max(0, sample_n)) if bounded else artifacts
    for artifact in selected:
        if sample_n is not None and checked >= sample_n:
            # 已達抽樣上限：只計數，不再檢查，讓 total_rows 保持誠實。
            total_rows += 1
            continue

        total_rows += 1
        fallback = f"artifact-{total_rows}"
        checked += 1

        mapping = dict(artifact)
        try:
            retention = Mrliou_MRL_check_signature_retention(mapping, fallback)
        except Exception as exc:  # 報告要表達失敗，不是被失敗打斷
            failures.append(
                {
                    "located": Mrliou_MRL_locate(mapping, fallback),
                    "reason": type(exc).__name__,
                    "detail": str(exc),
                    "grant_state": None,
                }
            )
            continue

        state = retention["state"]
        grant_counts[state] = grant_counts.get(state, 0) + 1
        located = retention["located"]

        if state == UNGRANTED_PENDING:
            ungranted_located.append(located)
            if retention.get("retained"):
                # 簽名在、而且屬於本權威，但這一列自己宣告來源未簽名。
                # 不成立的是**授權**，不是簽名的保留——原因必須分開講，
                # 否則報告會對一個簽名明明在的載體說它沒保留簽名。
                failures.append(
                    {
                        "located": located,
                        "reason": "UnsignedProvenanceDeclared",
                        "detail": (
                            "載體保留了 origin_signature，但自己宣告 "
                            f"source_provenance="
                            f"{retention.get('declared_provenance')!r}；"
                            "未簽名來源不取得授權"
                        ),
                        "grant_state": state,
                    }
                )
            else:
                failures.append(
                    {
                        "located": located,
                        "reason": "SignatureNotRetained",
                        "detail": (
                            "chatserver-license.txt GRANT OF LICENSE 1: "
                            "載體未保留 origin_signature"
                        ),
                        "grant_state": state,
                    }
                )
        elif state == FOREIGN_CLAIMED:
            foreign_located.append(located)
            failures.append(
                {
                    "located": located,
                    "reason": "ForeignSignatureClaimed",
                    "detail": (
                        "載體標了不屬於本權威的簽名："
                        f"{retention['signatures']}"
                    ),
                    "grant_state": state,
                }
            )

    if bounded and checked >= max(0, sample_n):
        stopped_early = True

    # 用量與金額：費率未填就列進 unpriced，絕不以 0 計價
    # 先 materialize 一次：usage_records 常常是 Mrliou_MRL_read_usage 的
    # 產生器，走第二遍會是空的，壞行就會被靜默漏掉。
    records = [r for r in (usage_records or []) if isinstance(r, Mapping)]
    usage_total_failed = False
    try:
        usage_totals = Mrliou_MRL_sum_usage(records)
    except MrliouMRLCommerceError as exc:
        # 加總算不出精確值時，不得讓例外穿出報告——那會把已經收集到的
        # artifact failures 一起帶走，正是 Minor#12 的形狀。
        # 這一條是 Codex 在 PR #102 上抓到的：為了修 Minor#5 讓
        # Mrliou_MRL_sum_usage 會丟 typed 例外，報告這一側卻沒有接。
        usage_total_failed = True
        usage_totals = {}
        failures.append(
            {
                "located": "usage:sum",
                "reason": type(exc).__name__,
                "detail": str(exc),
                "grant_state": None,
            }
        )

    # 帳本裡軸別／單位／qty 不合法的列：逐筆列出，不靜默跳過。
    for problem in Mrliou_MRL_invalid_usage(records):
        failures.append(
            {
                "located": problem["located"],
                "reason": "InvalidUsageRecord",
                "detail": problem["detail"],
                "grant_state": None,
            }
        )

    # environment：每一筆用量自己說它在哪裡跑。與本次稽核宣告的 environment
    # 不一致的列**逐筆**列成 failure，於是 global_claim 自動變 False。
    # 加總維度已經帶上 environment（Mrliou_MRL_sum_usage），這裡再把「宣告
    # 與事實不符」講出來——100 筆 sandbox 以 dl580 出報告，不能是 PASS。
    # 已經被判為壞帳的列不重複列（InvalidUsageRecord 那邊已經指到它了）。
    environment_counts: Dict[str, int] = {}
    for index, record in enumerate(records, start=1):
        if Mrliou_MRL_usage_problem(record) is not None:
            continue
        record_env = Mrliou_MRL_record_environment(record)
        environment_counts[record_env] = environment_counts.get(record_env, 0) + 1
        if record_env == env:
            continue
        failures.append(
            {
                "located": record.get("located") or f"usage-{index}",
                "reason": "EnvironmentMismatch",
                "detail": (
                    f"用量紀錄的 environment={record_env!r} 與本次稽核宣告的 "
                    f"environment={env!r} 不一致；"
                    "沙盒用量不得被讀成 DL580 實機用量"
                ),
                "grant_state": None,
            }
        )
    environments = [
        {"environment": name, "records": count}
        for name, count in sorted(environment_counts.items())
    ]
    environment_mismatch = sorted(
        name for name in environment_counts if name != env
    )

    # 費率表先整體驗一次：簽名屬於本權威、且宣告了幣別。任一不成立就整張
    # 費率表不採用——他方定的價與沒有幣別的數字都不是可請款的金額。
    # 這裡絕不讓例外逃出去：報告的合約是永不丟例外。
    currency: Optional[str] = None
    rate_card_usable = rate_card is not None
    if rate_card is not None:
        try:
            currency = Mrliou_MRL_rate_card_currency(rate_card)
            # 取一次價以觸發簽名檢查，不管結果（單價未填是另一回事）
            try:
                Mrliou_MRL_rate(rate_card, COMMERCE_AXES[0],
                                next(iter(AXIS_UNITS[COMMERCE_AXES[0]])))
            except MrliouMRLUnpricedUnitError:
                pass
        except MrliouMRLCommerceError as exc:
            rate_card_usable = False
            currency = None
            failures.append(
                {
                    "located": "rate_card",
                    "reason": type(exc).__name__,
                    "detail": str(exc),
                    "grant_state": None,
                }
            )

    usage: List[Dict[str, Any]] = []
    unpriced: List[Dict[str, Any]] = []
    # 加總失敗時金額一律 None：usage_totals 是空的，若仍從 0 起算，有費率表
    # 時會算出「合計 0」——那是把一筆算不出來的真實用量說成零。
    amount_sum: Optional[Decimal] = (
        Decimal(0) if rate_card_usable and not usage_total_failed else None
    )

    for axis in COMMERCE_AXES:
        for (record_env, rec_axis, unit), qty in sorted(usage_totals.items()):
            if rec_axis != axis:
                continue
            entry: Dict[str, Any] = {
                "axis": axis,
                "unit": unit,
                # 哪個環境產生的用量，逐列講明：混環境不再被合成一個數字。
                "environment": record_env,
                "qty": str(qty),
                # 這一列為什麼沒有金額，逐列講明。只看 amount is None 會把
                # 三種完全不同的狀況印成同一句「未填費率」：沒有可採用的
                # 費率表、費率真的沒填、以及費率填了但算不出精確值。
                # 後兩者差別很大——費率明明填了卻說「未填費率」是不實陳述。
                "amount_state": "no_usable_rate_card",
            }
            if rate_card_usable and rate_card is not None:
                try:
                    rate = Mrliou_MRL_rate(rate_card, axis, unit)
                except MrliouMRLCommerceError as exc:
                    entry["amount"] = None
                    entry["amount_state"] = "rate_missing"
                    entry["unpriced_reason"] = str(exc)
                    unpriced.append(
                        {
                            "axis": axis,
                            "unit": unit,
                            # 哪個環境的這個單位沒有費率，講明白：少了它，
                            # 同一個單位在兩個環境各出現一次，看起來像兩個
                            # 單位未定價。
                            "environment": record_env,
                            "qty": str(qty),
                        }
                    )
                    amount_sum = None
                else:
                    entry["rate"] = str(rate)
                    try:
                        # 精確運算：`rate * qty` 走呼叫端的 Decimal context，
                        # 預設 prec=28 會把超過 28 位有效位數的金額靜默修掉。
                        amount = Mrliou_MRL_exact_mul(
                            rate, qty, f"amount for {axis}/{unit}"
                        )
                        running = (
                            None
                            if amount_sum is None
                            else Mrliou_MRL_exact_add(
                                amount_sum, amount, "amount_total"
                            )
                        )
                    except MrliouMRLCommerceError as exc:
                        # 算不出精確值就不輸出金額：列成一筆可定位的失敗，
                        # 絕不印一個看起來確定、實際上被四捨五入過的數字。
                        # 這一筆不進 unpriced——單價是填了的，講成「未填費率」
                        # 會是另一個不實陳述。
                        entry["amount"] = None
                        entry["amount_state"] = "uncomputable"
                        entry["unpriced_reason"] = str(exc)
                        failures.append(
                            {
                                "located": (
                                    f"usage:{record_env}/{axis}/{unit}"
                                ),
                                "reason": type(exc).__name__,
                                "detail": str(exc),
                                "grant_state": None,
                            }
                        )
                        amount_sum = None
                    else:
                        entry["amount"] = str(amount)
                        entry["amount_state"] = "priced"
                        entry["currency"] = currency
                        amount_sum = running
            usage.append(entry)

    amount_total: Optional[str] = (
        str(amount_sum) if amount_sum is not None else None
    )

    total_rows_known = not stopped_early
    sampled = stopped_early or (sample_n is not None and total_rows > checked)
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
        "clause": "chatserver-license.txt GRANT OF LICENSE 1",
        # 稽核範圍：抽樣絕不偽裝成全檢
        "total_rows": total_value,
        "total_rows_known": total_rows_known,
        "checked": checked,
        "sampled": sampled,
        "coverage": coverage,
        "global_claim": total_rows_known and not sampled and not failures,
        # 結果：失敗全部列出不截斷
        "status": status,
        "failures": failures,
        "failure_count": len(failures),
        # 授權三態
        "grants": dict(grant_counts),
        "ungranted_pending_located": ungranted_located,
        "foreign_claimed_located": foreign_located,
        # 用量與金額：未填價一律列出，不以 0 充數
        "usage": usage,
        "unpriced": unpriced,
        "amount_total": amount_total,
        "currency": currency,
        "priced": (
            rate_card_usable
            and bool(currency)
            and not unpriced
            # 金額真的算出來了才算計價成立。少了這一項，當單價填了卻算不出
            # 精確值時 priced 會是 True 而 amount_total 是 None。
            and amount_total is not None
        ),
        # 「沒給費率表」與「費率表被拒」是兩件事，報告要分得開：少了這兩欄，
        # 格式化只能從 amount_total is None 猜，於是完全沒給費率表時會印出
        # 「費率表不可採用：簽名或幣別未過」——對一件沒發生的事下斷言。
        "rate_card_present": rate_card is not None,
        "rate_card_rejected": rate_card is not None and not rate_card_usable,
        # 用量加總本身失敗（精確度放不下）。此時 usage 是空的，但那不表示
        # 沒有用量——所以不能讓報告讀起來像「只計量不計價」。
        "usage_total_failed": usage_total_failed,
        # 階段門：對外授權在 Phase 1 下不成立
        "network_phase": network_phase,
        "phase_known": phase_known,
        # 環境：沙盒結果不得被讀成 DL580 實機結果
        "environment": env,
        "environment_known": env in KNOWN_ENVIRONMENTS,
        # 用量實際來自哪些環境，與宣告不符的有哪些。
        # 局部觀測（sandbox）不得升格成全局結論（dl580）。
        "environments": environments,
        "environment_mismatch": environment_mismatch,
    }


def Mrliou_MRL_format_commerce_report(report: Mapping[str, Any]) -> str:
    """把報告排成人看的一段文字，範圍、階段與環境一律寫在裡面。"""
    checked = report.get("checked")
    total = report.get("total_rows")
    if not report.get("sampled"):
        scope = f"全檢 {checked} 筆"
    elif report.get("total_rows_known"):
        scope = f"抽樣 {checked}/{total} 筆（覆蓋率 {report.get('coverage')}）"
    else:
        scope = f"抽樣 {checked} 筆（總數未知：為有界消耗提前停止）"

    claim = "可以" if report.get("global_claim") else "不可（範圍不足或有違約）"

    env = str(report.get("environment"))
    if not report.get("environment_known"):
        env = f"{env}（未知環境名，原文帶出）"

    phase = str(report.get("network_phase"))
    if not report.get("phase_known"):
        phase = f"{phase}（讀不到 registry，取最保守的一態）"

    grants = report.get("grants", {})
    grant_text = "  ".join(
        f"{state}={grants.get(state, 0)}" for state in GRANT_STATES
    )

    environments = report.get("environments") or []
    if not environments:
        usage_env_text = "無用量紀錄"
    else:
        usage_env_text = "  ".join(
            f"{item['environment']}={item['records']}" for item in environments
        )
        mismatch = report.get("environment_mismatch") or []
        if mismatch:
            usage_env_text += f"（與宣告不符：{', '.join(mismatch)}）"

    rejected = report.get("rate_card_rejected")
    present = report.get("rate_card_present")
    if rejected is None:
        # 舊版報告沒有這兩欄，只能退回舊判準。舊判準會把「根本沒給費率表」
        # 誤判成「費率表被拒」——那正是 Minor#3；新版報告一律有這兩欄，
        # 不會走到這一行。
        rejected = report.get("amount_total") is None and bool(
            report.get("usage")
        )
        present = rejected

    if report.get("priced"):
        money = f"合計 {report.get('amount_total')} {report.get('currency')}"
    elif report.get("usage_total_failed"):
        # 連計量都沒算出來，就不能說「只計量不計價」。
        money = "無法計價（用量加總無法精確計算；見 failures）"
    elif report.get("unpriced"):
        unpriced_units = {
            (entry.get("axis"), entry.get("unit"))
            for entry in report["unpriced"]
        }
        money = f"無法計價（{len(unpriced_units)} 個單位未填費率）"
    elif rejected:
        money = "無法計價（費率表不可採用：簽名或幣別未過）"
    elif present:
        # 費率表可採用、單價也填了，但金額算不出精確值。原因在 failures 裡，
        # 不能含混成「未提供費率表」。
        money = "無法計價（費率表可採用，但金額無法精確計算；見 failures）"
    else:
        money = "未提供費率表，只計量不計價"

    head = (
        f"{report.get('Mrliou_MRL_report')}"
        f" v{report.get('Mrliou_MRL_version')}"
        f" [{report.get('clause')}] {report.get('status')}"
    )
    lines = [
        head,
        f"  範圍      : {scope}",
        f"  全局結論  : {claim}",
        f"  階段      : {phase}",
        f"  環境      : {env}",
        f"  用量環境  : {usage_env_text}",
        f"  授權三態  : {grant_text}",
        f"  金額      : {money}",
        f"  簽名      : {report.get('origin_signature')}",
    ]

    for entry in report.get("usage", []):
        amount = entry.get("amount")
        state = entry.get("amount_state")
        if amount is not None:
            shown = f"{amount} {entry.get('currency') or ''}".strip()
        elif state == "uncomputable":
            # 費率是填了的，算不出精確值是另一件事。
            shown = "無法精確計算（費率已填；見 failures）"
        elif state == "no_usable_rate_card":
            # 沒有可採用的費率表時，這一列的費率「有沒有填」根本還沒被問到。
            shown = "未計價（無可採用費率表）"
        else:
            # state == "rate_missing"，或舊版報告沒有這個欄位（退回舊措辭）。
            shown = "未填費率"
        lines.append(
            f"  用量      : [{entry.get('environment')}]"
            f" {entry['axis']}/{entry['unit']}"
            f" × {entry['qty']} → {shown}"
        )
    ungranted = report.get("ungranted_pending_located") or []
    if ungranted:
        lines.append("  未簽名待補: " + ", ".join(ungranted))
    foreign = report.get("foreign_claimed_located") or []
    if foreign:
        lines.append("  他方簽名  : " + ", ".join(foreign))
    for failure in report.get("failures", []):
        lines.append(
            f"  違約／失敗: {failure['located']}"
            f" {failure['reason']} — {failure['detail']}"
        )
    return "\n".join(lines)
