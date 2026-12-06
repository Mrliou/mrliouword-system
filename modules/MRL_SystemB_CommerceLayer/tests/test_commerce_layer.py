"""MRL_SystemB_CommerceLayer 的授權、計量與報告合約測試。

origin_signature: MrLiouWord
用 unittest 撰寫，所以在沒有 pytest 的環境也能以
`python3 -m unittest discover -s tests` 跑同一組斷言。
"""

import json
import math
import sys
import tempfile
import unittest
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = MODULE_DIR.parents[1]
sys.path.insert(0, str(REPO_ROOT))

from modules.MRL_SystemA_ParticleLayer import (  # noqa: E402
    MemoryAdapter,
    OriginSignatureError,
    PersonaAdapter,
    Mrliou_MRL_classify_source,
    Mrliou_MRL_normalize_authority,
    Mrliou_MRL_source_signature_values,
)
from modules.MRL_SystemB_CommerceLayer import (  # noqa: E402
    AXIS_CORPUS,
    MrliouMRLRateCardAuthorityError,
    Mrliou_MRL_invalid_usage,
    Mrliou_MRL_rate,
    Mrliou_MRL_rate_card_currency,
    Mrliou_MRL_sum_usage,
    Mrliou_MRL_usage_problem,
    AXIS_PARTICLE,
    AXIS_UNITS,
    AXIS_VERIFICATION,
    COMMERCE_AXES,
    ENV_SANDBOX,
    FOREIGN_CLAIMED,
    MRL_GRANTED,
    PHASE1_PRIVATE,
    PHASE2_EXTERNAL,
    UNGRANTED_PENDING,
    MrliouMRLGrant,
    MrliouMRLGrantError,
    MrliouMRLMeterError,
    MrliouMRLPhaseViolation,
    MrliouMRLUnpricedUnitError,
    Mrliou_MRL_authorize,
    Mrliou_MRL_build_commerce_report,
    Mrliou_MRL_check_signature_retention,
    Mrliou_MRL_classify_grant,
    Mrliou_MRL_format_commerce_report,
    Mrliou_MRL_load_rate_card,
    Mrliou_MRL_price,
    Mrliou_MRL_read_usage,
    Mrliou_MRL_record_usage,
)

# 以下名稱直接從模組取：套件 __all__ 的 53 個名字刻意不動
# （docs/commerce/Mrliou_MRL_移植到源頭_v1.md 的驗收指令會數它）。
from modules.MRL_SystemA_ParticleLayer.Mrliou_MRL_Provenance_v1 import (  # noqa: E402
    UNSIGNED_PENDING as UNSIGNED_PENDING_STATE,
)
from modules.MRL_SystemB_CommerceLayer.Mrliou_MRL_Commerce_Report_v1 import (  # noqa: E402
    ENV_DL580,
    ENV_UNSPECIFIED,
)
from modules.MRL_SystemB_CommerceLayer.Mrliou_MRL_License_v1 import (  # noqa: E402
    MrliouMRLCommerceError,
    Mrliou_MRL_read_network_phase,
)
from modules.MRL_SystemB_CommerceLayer.Mrliou_MRL_Metering_v1 import (  # noqa: E402
    USAGE_ENVIRONMENT_UNSPECIFIED,
    Mrliou_MRL_record_environment,
)

#: 同一個權威的保留名，依 .mrliou/authority-lock.json。全部必須被認得。
AUTHORITY_SPELLINGS = (
    "MrLiouWord",
    "MrLiou",
    "Mrliou",
    "Mr.liou",
    "MR.liou",
    "Mr. Liou",
    "mrliouword",
    "MRL",
    "MRL_",
    "dofaromg",
)

#: 不屬於本權威的簽名。放寬到連這些都認得，就等於把權威送出去。
FOREIGN_SPELLINGS = (
    "SomeOtherVendor",
    "foreign",
    "MRLSomething",
    "MrLiouWordFake",
    "mrliouword-system",
)


def _priced_card(rate="0.5", currency="TWD", axis=AXIS_PARTICLE,
                 unit="sdk_call"):
    """複製一份出貨費率表，填上單價與幣別——計價的兩個前提都要齊。"""
    card = deepcopy(Mrliou_MRL_load_rate_card())
    card["currency"] = currency
    card["rates"][axis][unit] = rate
    return card


def _grant(**overrides):
    base = dict(
        grantee="acme-internal",
        axes=(AXIS_CORPUS, AXIS_VERIFICATION),
        artifact_owner="Mr.liou",
        source_repo="dofaromg/mrliouword-system",
        projection_role="licensed_carrier",
        seats=3,
        scope=("trace",),
        phase=PHASE1_PRIVATE,
        environment=ENV_SANDBOX,
    )
    base.update(overrides)
    return MrliouMRLGrant(**base)


class AuthorityAliasEquivalence(unittest.TestCase):
    """mrliou = mrliouword = MRL = Mr.liou，同一個權威。"""

    def test_every_reserved_spelling_is_own_authority(self):
        for spelling in AUTHORITY_SPELLINGS:
            self.assertEqual(
                Mrliou_MRL_normalize_authority(spelling), "MrLiouWord", spelling
            )

    def test_aliases_are_granted_and_retained(self):
        for spelling in AUTHORITY_SPELLINGS:
            row = {"id": f"a-{spelling}", "origin": spelling}
            self.assertEqual(Mrliou_MRL_classify_grant(row), MRL_GRANTED, spelling)
            retention = Mrliou_MRL_check_signature_retention(row)
            self.assertTrue(retention["retained"], spelling)
            self.assertEqual(retention["located"], f"a-{spelling}")

    def test_aliases_are_not_judged_foreign_by_particle_layer(self):
        """修正前這些別名會 raise OriginSignatureError（把自有資料擋在門外）。"""
        for spelling in AUTHORITY_SPELLINGS:
            row = {"id": "p", "origin_signature": spelling}
            self.assertEqual(Mrliou_MRL_classify_source(row), "mrl_owned", spelling)
            particle = PersonaAdapter().to_unified(row)
            self.assertEqual(particle.source_provenance, "mrl_owned")
            # LAW-0 不放寬：粒子寫出去的簽名仍是正規形
            self.assertEqual(particle.origin_signature, "MrLiouWord")

    def test_foreign_spellings_still_rejected(self):
        for spelling in FOREIGN_SPELLINGS:
            row = {"id": "f", "origin": spelling}
            self.assertEqual(
                Mrliou_MRL_classify_grant(row), FOREIGN_CLAIMED, spelling
            )
            self.assertFalse(Mrliou_MRL_check_signature_retention(row)["retained"])
            with self.assertRaises(OriginSignatureError, msg=spelling):
                MemoryAdapter().to_unified(row)

    def test_conflicting_alias_and_foreign_is_still_foreign(self):
        """一欄別名、一欄他方 → 矛盾即他方，兩個方向都要擋。"""
        for origin, signature in (("MRL", "SomeOtherVendor"),
                                  ("SomeOtherVendor", "MRL")):
            row = {"id": "c", "origin": origin, "origin_signature": signature}
            self.assertEqual(Mrliou_MRL_classify_grant(row), FOREIGN_CLAIMED)
            self.assertEqual(Mrliou_MRL_classify_source(row), "foreign_marked")

    def test_structured_values_never_fold_into_an_alias(self):
        """摺疊會去掉標點，所以 str(["MRL"]) 曾摺成 "mrl" 而取得 MRL 權威。

        這是權威洗白，方向與未簽名資料被蓋章完全相同。只有真正的 str 能進入
        別名比對；結構化或畸形的值欄位裡有東西，但不是本權威的簽名。
        """
        for value in (["MRL"], ["MrLiouWord"], ["M", "R", "L"], ("MRL",),
                      {"MRL"}, {"a": "MRL"}, 0, 123, 1.5, b"MRL"):
            row = {"id": "s", "origin": value}
            self.assertIsNone(
                Mrliou_MRL_normalize_authority(value), repr(value)
            )
            self.assertEqual(
                Mrliou_MRL_classify_grant(row), FOREIGN_CLAIMED, repr(value)
            )
            self.assertEqual(
                Mrliou_MRL_classify_source(row), "foreign_marked", repr(value)
            )
            self.assertFalse(
                Mrliou_MRL_check_signature_retention(row)["retained"],
                repr(value),
            )
            with self.assertRaises(OriginSignatureError, msg=repr(value)):
                MemoryAdapter().to_unified(row)

    def test_both_layers_classify_through_the_same_values(self):
        """License 與 Provenance 必須對同一列給同一個判定，否則一層擋了
        另一層會漏。"""
        pairs = [(MRL_GRANTED, "mrl_owned"), (FOREIGN_CLAIMED, "foreign_marked"),
                 (UNGRANTED_PENDING, "unsigned_pending")]
        rows = [{"id": "g", "origin": "MRL"},
                {"id": "f", "origin": ["MRL"]},
                {"id": "u"}]
        for row, (grant_state, source_state) in zip(rows, pairs):
            self.assertEqual(Mrliou_MRL_classify_grant(row), grant_state)
            self.assertEqual(Mrliou_MRL_classify_source(row), source_state)

    def test_unsigned_stays_pending_and_is_not_upgraded(self):
        row = {"id": "u", "payload": {"x": 1}}
        self.assertEqual(Mrliou_MRL_classify_grant(row), UNGRANTED_PENDING)
        self.assertFalse(Mrliou_MRL_check_signature_retention(row)["retained"])
        for blank in ("", "   ", "___"):
            self.assertEqual(
                Mrliou_MRL_classify_grant({"id": "u", "origin": blank}),
                UNGRANTED_PENDING,
                repr(blank),
            )


class GrantContract(unittest.TestCase):
    def test_four_field_declaration_is_mandatory(self):
        """authority-lock invariant：四欄宣告缺一不可。"""
        for missing in ("artifact_owner", "source_repo", "projection_role"):
            with self.assertRaises(MrliouMRLGrantError, msg=missing):
                _grant(**{missing: "  "})

    def test_grant_accepts_alias_but_stores_canonical_form(self):
        for spelling in AUTHORITY_SPELLINGS:
            self.assertEqual(
                _grant(origin_signature=spelling).origin_signature, "MrLiouWord"
            )

    def test_grant_rejects_foreign_signature(self):
        for spelling in FOREIGN_SPELLINGS:
            with self.assertRaises(MrliouMRLGrantError, msg=spelling):
                _grant(origin_signature=spelling)

    def test_grant_rejects_unknown_axis_empty_axes_and_negative_seats(self):
        with self.assertRaises(MrliouMRLGrantError):
            _grant(axes=("saas_tier",))
        with self.assertRaises(MrliouMRLGrantError):
            _grant(axes=())
        with self.assertRaises(MrliouMRLGrantError):
            _grant(seats=-1)
        with self.assertRaises(MrliouMRLGrantError):
            _grant(phase="phase3_whatever")

    def test_grant_is_frozen(self):
        grant = _grant()
        with self.assertRaises(Exception):
            grant.seats = 999  # type: ignore[misc]

    def test_authorize_requires_axis_to_be_in_grant(self):
        grant = _grant(axes=(AXIS_CORPUS,))
        ack = Mrliou_MRL_authorize(grant, AXIS_CORPUS)
        self.assertEqual(ack["axis"], AXIS_CORPUS)
        self.assertEqual(ack["origin_signature"], "MrLiouWord")
        self.assertEqual(ack["network_phase"], PHASE1_PRIVATE)
        self.assertTrue(ack["phase_known"])
        with self.assertRaises(MrliouMRLGrantError):
            Mrliou_MRL_authorize(grant, AXIS_PARTICLE)
        with self.assertRaises(MrliouMRLGrantError):
            Mrliou_MRL_authorize(grant, "saas_tier")


class PhaseGate(unittest.TestCase):
    """registry/system_registry.yaml：母體不公開；映射外部留到 Phase 2。"""

    def test_repo_registry_is_still_phase1(self):
        registry = REPO_ROOT / "registry" / "system_registry.yaml"
        self.assertIn("PHASE1_PRIVATE_LAN_ONLY", registry.read_text())

    def test_phase2_grant_blocked_under_phase1(self):
        grant = _grant(phase=PHASE2_EXTERNAL)
        with self.assertRaises(MrliouMRLPhaseViolation):
            Mrliou_MRL_authorize(grant, AXIS_CORPUS)

    def test_phase2_grant_allowed_once_registry_declares_phase2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "registry").mkdir()
            (root / "registry" / "system_registry.yaml").write_text(
                'network_phase: "PHASE2_EXTERNAL_MAPPING"\n', encoding="utf-8"
            )
            ack = Mrliou_MRL_authorize(
                _grant(phase=PHASE2_EXTERNAL), AXIS_CORPUS, repo_root=root
            )
            self.assertEqual(ack["network_phase"], PHASE2_EXTERNAL)
            self.assertTrue(ack["phase_known"])

    def test_unreadable_registry_falls_back_to_most_conservative_phase(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(MrliouMRLPhaseViolation):
                Mrliou_MRL_authorize(
                    _grant(phase=PHASE2_EXTERNAL), AXIS_CORPUS, repo_root=root
                )
            ack = Mrliou_MRL_authorize(_grant(), AXIS_CORPUS, repo_root=root)
            self.assertEqual(ack["network_phase"], PHASE1_PRIVATE)
            self.assertFalse(ack["phase_known"])


class MeteringContract(unittest.TestCase):
    def test_ledger_is_append_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "nested" / "usage.jsonl"
            for i in range(3):
                Mrliou_MRL_record_usage(
                    ledger, "acme", AXIS_PARTICLE, "sdk_call", i + 1, ENV_SANDBOX
                )
            lines = ledger.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            first = json.loads(lines[0])
            self.assertEqual(first["qty"], 1)
            self.assertEqual(first["origin_signature"], "MrLiouWord")
            self.assertEqual(first["environment"], ENV_SANDBOX)
            self.assertTrue(first["recorded_at"].endswith("Z"))
            # 再寫一筆不得動到既有的行
            Mrliou_MRL_record_usage(
                ledger, "acme", AXIS_PARTICLE, "sdk_call", 9, ENV_SANDBOX
            )
            again = ledger.read_text(encoding="utf-8").splitlines()
            self.assertEqual(again[:3], lines)

    def test_environment_is_mandatory(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "usage.jsonl"
            with self.assertRaises(MrliouMRLMeterError):
                Mrliou_MRL_record_usage(
                    ledger, "acme", AXIS_PARTICLE, "sdk_call", 1, "  "
                )
            self.assertFalse(ledger.exists())

    def test_unknown_axis_unit_grantee_and_qty_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "usage.jsonl"
            for kwargs in (
                {"axis": "saas_tier", "unit": "sdk_call"},
                {"axis": AXIS_PARTICLE, "unit": "seat_year"},
            ):
                with self.assertRaises(MrliouMRLMeterError, msg=str(kwargs)):
                    Mrliou_MRL_record_usage(
                        ledger, "acme", qty=1, environment=ENV_SANDBOX, **kwargs
                    )
            with self.assertRaises(MrliouMRLMeterError):
                Mrliou_MRL_record_usage(
                    ledger, "  ", AXIS_PARTICLE, "sdk_call", 1, ENV_SANDBOX
                )
            with self.assertRaises(MrliouMRLMeterError):
                Mrliou_MRL_record_usage(
                    ledger, "acme", AXIS_PARTICLE, "sdk_call", -1, ENV_SANDBOX
                )

    def test_non_finite_and_non_numeric_quantities_never_reach_the_ledger(self):
        """NaN / ±Inf 通得過 `qty < 0`，但 json 會寫成 NaN / Infinity——

        那不是合法 JSON，別的解析器讀不回來，而這是 append-only 的帳本：
        寫壞的那一行永遠在裡面。
        """
        self.assertFalse(float("nan") < 0)  # 舊的負數檢查擋不住它
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "usage.jsonl"
            for qty in (float("nan"), float("inf"), float("-inf"),
                        "5", True, None, [1]):
                with self.assertRaises(MrliouMRLMeterError, msg=repr(qty)):
                    Mrliou_MRL_record_usage(
                        ledger, "acme", AXIS_PARTICLE, "sdk_call", qty,
                        ENV_SANDBOX,
                    )
            self.assertFalse(ledger.exists())
            # 合法的值照寫，且寫出來是能讀回來的合法 JSON
            Mrliou_MRL_record_usage(
                ledger, "acme", AXIS_PARTICLE, "sdk_call", 2.5, ENV_SANDBOX
            )
            text = ledger.read_text(encoding="utf-8")
            self.assertNotIn("NaN", text)
            self.assertNotIn("Infinity", text)
            self.assertEqual(json.loads(text)["qty"], 2.5)
            self.assertTrue(math.isfinite(json.loads(text)["qty"]))

    def test_malformed_line_is_surfaced_not_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "usage.jsonl"
            Mrliou_MRL_record_usage(
                ledger, "acme", AXIS_PARTICLE, "sdk_call", 1, ENV_SANDBOX
            )
            with ledger.open("a", encoding="utf-8") as handle:
                handle.write("{not json\n")
                handle.write("[1, 2]\n")
            records = list(Mrliou_MRL_read_usage(ledger))
            self.assertEqual(len(records), 3)
            self.assertEqual(
                [bool(r.get("malformed")) for r in records], [False, True, True]
            )

    def test_missing_ledger_reads_empty_without_raising(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                list(Mrliou_MRL_read_usage(Path(tmp) / "nope.jsonl")), []
            )


class UnpricedNeverZero(unittest.TestCase):
    """對照 cost_tracker.py:44-45 的靜默歸零：這裡一定要吵。"""

    def setUp(self):
        self.card = Mrliou_MRL_load_rate_card()

    #: 費率表應該覆蓋的單價筆數（所有軸別的所有單位）。
    EXPECTED_RATE_ENTRIES = sum(len(units) for units in AXIS_UNITS.values())

    def test_shipped_rate_card_covers_every_declared_axis_and_unit(self):
        """覆蓋先驗一次，下面兩條逐筆斷言才有內容可斷。

        審查編號 Minor#13：原本那兩條直接 `for ... in self.card["rates"]`，
        rates 若是 `{}`（或少了某個軸別）迴圈體一次都不會執行，測試照樣
        PASS——一個驗不到東西的綠燈，比紅燈更危險。
        """
        self.assertEqual(set(self.card["rates"]), set(COMMERCE_AXES))
        for axis in COMMERCE_AXES:
            self.assertEqual(
                set(self.card["rates"][axis]), set(AXIS_UNITS[axis]), axis
            )

    def test_shipped_rate_card_has_no_rates_filled(self):
        self.assertEqual(self.card["status"], "rates_pending_rights_holder")
        checked = 0
        for axis, units in self.card["rates"].items():
            self.assertIn(axis, COMMERCE_AXES)
            for unit, value in units.items():
                self.assertIsNone(value, f"{axis}/{unit}")
                checked += 1
        # 空的 rates 不得被讀成「所有單價都是 null」。
        self.assertEqual(checked, self.EXPECTED_RATE_ENTRIES)

    def test_unset_rate_raises_instead_of_returning_zero(self):
        checked = 0
        for axis, units in self.card["rates"].items():
            for unit in units:
                with self.assertRaises(MrliouMRLUnpricedUnitError):
                    Mrliou_MRL_price(self.card, axis, unit, 1000)
                checked += 1
        self.assertEqual(checked, self.EXPECTED_RATE_ENTRIES)

    def test_non_numeric_rate_raises(self):
        for bad in ("3.00", True, [], {}):
            card = deepcopy(self.card)
            card["rates"][AXIS_PARTICLE]["sdk_call"] = bad
            with self.assertRaises(MrliouMRLUnpricedUnitError, msg=repr(bad)):
                Mrliou_MRL_price(card, AXIS_PARTICLE, "sdk_call", 1)

    def test_filled_rate_prices_correctly(self):
        card = _priced_card(rate="0.25")
        self.assertEqual(
            Mrliou_MRL_price(card, AXIS_PARTICLE, "sdk_call", 40), Decimal("10.00")
        )

    def test_currency_is_required_before_any_price(self):
        """單價填了但幣別沒填，仍然不得輸出金額。"""
        card = _priced_card(currency=None)
        with self.assertRaises(MrliouMRLUnpricedUnitError):
            Mrliou_MRL_rate_card_currency(card)
        with self.assertRaises(MrliouMRLUnpricedUnitError):
            Mrliou_MRL_price(card, AXIS_PARTICLE, "sdk_call", 10)
        for blank in ("", "   ", 123, []):
            with self.assertRaises(MrliouMRLUnpricedUnitError, msg=repr(blank)):
                Mrliou_MRL_rate_card_currency(_priced_card(currency=blank))

    def test_rate_card_authority_checked_at_the_point_of_pricing(self):
        """只在 load 檢查簽名是不夠的——呼叫端可以自己湊一個 dict 傳進來。"""
        card = _priced_card()
        card["origin_signature"] = "SomeOtherVendor"
        with self.assertRaises(MrliouMRLRateCardAuthorityError):
            Mrliou_MRL_rate(card, AXIS_PARTICLE, "sdk_call")
        with self.assertRaises(MrliouMRLRateCardAuthorityError):
            Mrliou_MRL_price(card, AXIS_PARTICLE, "sdk_call", 1)
        for spelling in AUTHORITY_SPELLINGS:  # 別名簽的費率表仍可用
            ok = _priced_card()
            ok["origin_signature"] = spelling
            self.assertEqual(
                Mrliou_MRL_rate(ok, AXIS_PARTICLE, "sdk_call"), Decimal("0.5")
            )

    def test_money_uses_exact_decimal_not_binary_float(self):
        """0.1 × 3 在 float 下是 0.30000000000000004；金額不得長這樣。"""
        self.assertNotEqual(0.1 * 3, 0.3)
        card = _priced_card(rate="0.1")
        self.assertEqual(
            Mrliou_MRL_price(card, AXIS_PARTICLE, "sdk_call", 3), Decimal("0.3")
        )
        report = Mrliou_MRL_build_commerce_report(
            [{"id": "a", "origin": "MRL"}], ENV_SANDBOX,
            usage_records=[{"axis": AXIS_PARTICLE, "unit": "sdk_call",
                            "qty": 3, "environment": ENV_SANDBOX}],
            rate_card=card,
        )
        self.assertEqual(report["amount_total"], "0.3")
        self.assertEqual(report["currency"], "TWD")

    def test_foreign_signed_rate_card_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = deepcopy(self.card)
            card["origin_signature"] = "SomeOtherVendor"
            path = Path(tmp) / "card.json"
            path.write_text(json.dumps(card), encoding="utf-8")
            with self.assertRaises(MrliouMRLMeterError):
                Mrliou_MRL_load_rate_card(path)


class ReportHonesty(unittest.TestCase):
    def test_report_never_raises_and_lists_every_failure(self):
        artifacts = [
            {"id": "ok-1", "origin": "MRL"},
            {"id": "unsigned-1"},
            {"id": "foreign-1", "origin": "SomeOtherVendor"},
            {"id": "unsigned-2"},
        ]
        original = deepcopy(artifacts)
        report = Mrliou_MRL_build_commerce_report(artifacts, ENV_SANDBOX)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["failure_count"], 3)
        self.assertEqual(len(report["failures"]), 3)
        self.assertEqual(
            report["grants"],
            {"mrl_granted": 1, "foreign_claimed": 1, "ungranted_pending": 2},
        )
        self.assertEqual(
            report["ungranted_pending_located"], ["unsigned-1", "unsigned-2"]
        )
        self.assertEqual(report["foreign_claimed_located"], ["foreign-1"])
        self.assertFalse(report["global_claim"])
        self.assertEqual(report["origin_signature"], "MrLiouWord")
        self.assertEqual(report["environment"], ENV_SANDBOX)
        self.assertTrue(report["environment_known"])
        self.assertEqual(artifacts, original)  # 只讀不改（LAW-2）
        self.assertIn("違約／失敗", Mrliou_MRL_format_commerce_report(report))

    def test_clean_full_check_claims_globally(self):
        artifacts = [{"id": f"a-{i}", "origin": "Mr.liou"} for i in range(5)]
        report = Mrliou_MRL_build_commerce_report(artifacts, ENV_SANDBOX)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["global_claim"])
        self.assertEqual(report["total_rows"], 5)
        self.assertEqual(report["coverage"], 1.0)
        self.assertFalse(report["sampled"])

    def test_sampling_is_bounded_and_never_claims_a_total_it_did_not_count(self):
        def guarded():
            for i in range(100):
                yield {"id": str(i), "origin": "MrLiouWord"}
            raise AssertionError("read beyond sample")

        report = Mrliou_MRL_build_commerce_report(
            guarded(), ENV_SANDBOX, sample_n=100
        )
        self.assertEqual(report["checked"], 100)
        self.assertIsNone(report["total_rows"])
        self.assertFalse(report["total_rows_known"])
        self.assertIsNone(report["coverage"])
        self.assertTrue(report["sampled"])
        self.assertFalse(report["global_claim"])
        self.assertIn("總數未知", Mrliou_MRL_format_commerce_report(report))

    def test_count_total_reports_real_coverage(self):
        artifacts = [{"id": str(i), "origin": "MRL"} for i in range(250)]
        report = Mrliou_MRL_build_commerce_report(
            artifacts, ENV_SANDBOX, sample_n=100, count_total=True
        )
        self.assertEqual(report["total_rows"], 250)
        self.assertEqual(report["coverage"], 0.4)
        self.assertTrue(report["sampled"])
        self.assertFalse(report["global_claim"])

    def test_unknown_environment_is_passed_through_verbatim(self):
        report = Mrliou_MRL_build_commerce_report([], "my-laptop")
        self.assertEqual(report["environment"], "my-laptop")
        self.assertFalse(report["environment_known"])
        self.assertIn("未知環境名", Mrliou_MRL_format_commerce_report(report))

    def test_usage_without_rate_card_is_counted_not_priced(self):
        report = Mrliou_MRL_build_commerce_report(
            [{"id": "a", "origin": "MRL"}],
            ENV_SANDBOX,
            usage_records=[
                {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 10,
                 "environment": ENV_SANDBOX},
                {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 5,
                 "environment": ENV_SANDBOX},
            ],
        )
        # amount_state 於 PR #102 加入：沒有可採用的費率表時，這一列的費率
        # 「有沒有填」還沒被問到，不能印成「未填費率」。斷言仍是完整相等。
        self.assertEqual(report["usage"], [
            {"axis": AXIS_PARTICLE, "unit": "sdk_call",
             "environment": ENV_SANDBOX, "qty": "15",
             "amount_state": "no_usable_rate_card"}
        ])
        self.assertIsNone(report["amount_total"])
        self.assertIsNone(report["currency"])
        self.assertFalse(report["priced"])
        self.assertEqual(report["unpriced"], [])

    def test_unpriced_units_are_listed_and_total_is_not_zeroed(self):
        card = deepcopy(Mrliou_MRL_load_rate_card())
        card["currency"] = "TWD"  # 幣別有了，但單價仍未填
        report = Mrliou_MRL_build_commerce_report(
            [{"id": "a", "origin": "MRL"}],
            ENV_SANDBOX,
            usage_records=[{"axis": AXIS_PARTICLE, "unit": "sdk_call",
                            "qty": 10, "environment": ENV_SANDBOX}],
            rate_card=card,
        )
        self.assertEqual(
            report["unpriced"],
            # environment 是 unpriced 契約的一部分：要講得出是哪個環境的
            # 這個單位沒有費率，否則混環境時看不出來。
            [{"axis": AXIS_PARTICLE, "unit": "sdk_call",
              "environment": ENV_SANDBOX, "qty": "10"}],
        )
        self.assertIsNone(report["amount_total"])
        self.assertFalse(report["priced"])
        self.assertIn("無法計價", Mrliou_MRL_format_commerce_report(report))

    def test_priced_usage_totals(self):
        report = Mrliou_MRL_build_commerce_report(
            [{"id": "a", "origin": "MRL"}],
            ENV_SANDBOX,
            usage_records=[{"axis": AXIS_PARTICLE, "unit": "sdk_call",
                            "qty": 10, "environment": ENV_SANDBOX}],
            rate_card=_priced_card(),
        )
        self.assertEqual(report["amount_total"], "5.0")
        self.assertEqual(report["currency"], "TWD")
        self.assertTrue(report["priced"])
        self.assertEqual(report["unpriced"], [])
        self.assertIn("合計 5.0 TWD", Mrliou_MRL_format_commerce_report(report))

    def test_report_never_prices_with_an_unusable_rate_card(self):
        """他方簽名或沒有幣別的費率表：整張不採用，且報告不得丟例外。"""
        foreign = _priced_card()
        foreign["origin_signature"] = "SomeOtherVendor"
        for card, reason in (
            (foreign, "MrliouMRLRateCardAuthorityError"),
            (_priced_card(currency=None), "MrliouMRLUnpricedUnitError"),
        ):
            report = Mrliou_MRL_build_commerce_report(
                [{"id": "a", "origin": "MRL"}], ENV_SANDBOX,
                usage_records=[
                    {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 10,
                     "environment": ENV_SANDBOX}
                ],
                rate_card=card,
            )
            self.assertEqual(report["status"], "FAIL", reason)
            self.assertFalse(report["priced"])
            self.assertIsNone(report["amount_total"])
            self.assertIn(
                reason, [f["reason"] for f in report["failures"]]
            )
            self.assertEqual(
                [f["located"] for f in report["failures"]], ["rate_card"]
            )

    def test_unknown_axis_or_unit_in_ledger_is_reported_in_both_modes(self):
        """已知軸 + 未知單位曾讓『永不丟例外』的報告直接炸掉。"""
        for records in (
            [{"axis": "saas_tier", "unit": "seat", "qty": 1}],
            [{"axis": AXIS_PARTICLE, "unit": "bogus_unit", "qty": 1}],
        ):
            for card in (None, _priced_card()):
                report = Mrliou_MRL_build_commerce_report(
                    [], ENV_SANDBOX, usage_records=records, rate_card=card
                )
                self.assertEqual(report["status"], "FAIL", str(records))
                self.assertIn(
                    "InvalidUsageRecord",
                    [f["reason"] for f in report["failures"]],
                )
                self.assertEqual(report["usage"], [])

    def test_invalid_quantities_are_surfaced_not_dropped(self):
        """qty 缺漏、字串或 bool 的列不得被靜默跳過後報 PASS。"""
        for qty in (None, "10", True, [1]):
            record = {"axis": AXIS_PARTICLE, "unit": "sdk_call"}
            if qty is not None:
                record["qty"] = qty
            report = Mrliou_MRL_build_commerce_report(
                [], ENV_SANDBOX, usage_records=[record]
            )
            self.assertEqual(report["status"], "FAIL", repr(qty))
            self.assertEqual(report["usage"], [], repr(qty))
            self.assertIn(
                "InvalidUsageRecord",
                [f["reason"] for f in report["failures"]],
            )
        self.assertIsNotNone(
            Mrliou_MRL_usage_problem(
                {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": "10"}
            )
        )
        self.assertIsNone(
            Mrliou_MRL_usage_problem(
                {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 10}
            )
        )
        self.assertEqual(
            Mrliou_MRL_sum_usage(
                [{"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 10,
                  "environment": ENV_SANDBOX}]
            ),
            {(ENV_SANDBOX, AXIS_PARTICLE, "sdk_call"): Decimal(10)},
        )

    def test_malformed_usage_generator_is_not_silently_dropped(self):
        def records():
            yield {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
                   "environment": ENV_SANDBOX}
            yield {"malformed": True, "located": "usage.jsonl:2", "detail": "x"}

        report = Mrliou_MRL_build_commerce_report(
            [], ENV_SANDBOX, usage_records=records()
        )
        self.assertEqual(
            [f["reason"] for f in report["failures"]], ["InvalidUsageRecord"]
        )
        self.assertEqual(report["failures"][0]["located"], "usage.jsonl:2")
        self.assertEqual(
            Mrliou_MRL_invalid_usage([{"malformed": True, "detail": "x"}]),
            [{"located": "usage-1", "detail": "x"}],
        )


class MotherCorpusAcceptance(unittest.TestCase):
    """驗收語料用母體自己的 core/particle_dict.json，不是自編的例子。"""

    def setUp(self):
        self.corpus = json.loads(
            (REPO_ROOT / "core" / "particle_dict.json").read_text(encoding="utf-8")
        )

    def test_corpus_origin_is_this_authority(self):
        self.assertEqual(
            Mrliou_MRL_normalize_authority(self.corpus["origin"]), "MrLiouWord"
        )
        self.assertEqual(self.corpus["philosophy"], "怎麼過去，就怎麼回來")

    def test_signed_corpus_passes_retention_for_every_alias(self):
        particles = self.corpus["particles"]
        for spelling in AUTHORITY_SPELLINGS:
            rows = [
                {"id": key, "origin": spelling, "particle": body}
                for key, body in particles.items()
            ]
            original = deepcopy(rows)
            report = Mrliou_MRL_build_commerce_report(rows, ENV_SANDBOX)
            self.assertEqual(report["status"], "PASS", spelling)
            self.assertEqual(report["grants"]["mrl_granted"], len(particles))
            self.assertTrue(report["global_claim"], spelling)
            self.assertEqual(rows, original)

    def test_stripped_corpus_is_located_as_breach_not_laundered(self):
        particles = self.corpus["particles"]
        rows = [{"id": key, "particle": body} for key, body in particles.items()]
        report = Mrliou_MRL_build_commerce_report(rows, ENV_SANDBOX)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["grants"]["ungranted_pending"], len(particles))
        self.assertEqual(len(report["ungranted_pending_located"]), len(particles))
        self.assertEqual(report["failure_count"], len(particles))
        self.assertTrue(
            all(f["reason"] == "SignatureNotRetained" for f in report["failures"])
        )

    def test_license_clause_text_matches_what_we_enforce(self):
        clause = (
            REPO_ROOT / "docs" / "references" / "licenses" / "chatserver-license.txt"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "must retain the origin_signature: MrLiouWord in all copies", clause
        )
        report = Mrliou_MRL_build_commerce_report([], ENV_SANDBOX)
        self.assertEqual(
            report["clause"], "chatserver-license.txt GRANT OF LICENSE 1"
        )


class Pr99ReviewRegressions(unittest.TestCase):
    """PR #99 審查指出的六條缺陷，每條一組回歸測試。

    每一條都先在修補前跑過並看到它失敗（實測輸出附在
    docs/retrospective/2026-12-05_pr99_systemab_defects_session_record.md），
    所以這些不是照著修法反寫的斷言。
    """

    # ---------------- A1 未簽名來源不得被洗成 MRL 已授權 ----------------
    def test_unsigned_source_envelope_is_not_laundered_into_a_grant(self):
        """粒子 envelope 的 origin_signature 恆為 MrLiouWord（LAW-0），
        所以授權判定必須另讀 source_provenance，否則未簽名的第三方來源
        轉成 envelope 之後就被判成 mrl_granted。

        但**不成立的是授權，不是簽名的保留**：簽名在場，retained 就該是
        True。初版把 retained 綁在授權狀態上，於是報告會對一個簽名明明在
        的載體印「載體未保留 origin_signature」——不實陳述。
        """
        envelope = {
            "id": "u",
            "origin_signature": "MrLiouWord",
            "source_provenance": UNSIGNED_PENDING_STATE,
        }
        self.assertEqual(Mrliou_MRL_classify_grant(envelope), UNGRANTED_PENDING)
        retention = Mrliou_MRL_check_signature_retention(envelope)
        # 授權不成立……
        self.assertEqual(retention["state"], UNGRANTED_PENDING)
        # ……但簽名確實保留著，不得被說成沒保留。
        self.assertTrue(retention["retained"])
        self.assertEqual(retention["signature_state"], MRL_GRANTED)
        self.assertEqual(retention["declared_provenance"], UNSIGNED_PENDING_STATE)
        # LAW-0 一個字都沒改：簽名還在，被改變的只有判定。
        self.assertEqual(envelope["origin_signature"], "MrLiouWord")

    def test_absent_signature_still_reports_as_not_retained(self):
        """簽名真的被抹掉時，retained 必須還是 False——上一條不能把它放寬。"""
        retention = Mrliou_MRL_check_signature_retention({"id": "u"})
        self.assertFalse(retention["retained"])
        self.assertEqual(retention["signature_state"], UNGRANTED_PENDING)
        self.assertEqual(retention["state"], UNGRANTED_PENDING)
        self.assertIsNone(retention["declared_provenance"])

    def test_report_names_the_real_reason_for_each_ungranted_row(self):
        """兩種 ungranted_pending 的違約原因不得混為一談。

        簽名在、但自己宣告未簽名 → UnsignedProvenanceDeclared。
        簽名被抹掉               → SignatureNotRetained。
        初版兩者都印「載體未保留 origin_signature」，對前者是不實陳述。
        """
        declared = {
            "id": "declared",
            "path": "declared.txt",
            "origin_signature": "MrLiouWord",
            "source_provenance": UNSIGNED_PENDING_STATE,
        }
        report = Mrliou_MRL_build_commerce_report([declared], "sandbox")
        reasons = {f["reason"] for f in report["failures"]}
        self.assertIn("UnsignedProvenanceDeclared", reasons)
        self.assertNotIn("SignatureNotRetained", reasons)
        detail = next(
            f["detail"] for f in report["failures"]
            if f["reason"] == "UnsignedProvenanceDeclared"
        )
        self.assertIn("保留了 origin_signature", detail)

        stripped = {"id": "stripped", "path": "stripped.txt"}
        report2 = Mrliou_MRL_build_commerce_report([stripped], "sandbox")
        reasons2 = {f["reason"] for f in report2["failures"]}
        self.assertIn("SignatureNotRetained", reasons2)
        self.assertNotIn("UnsignedProvenanceDeclared", reasons2)

    def test_unpriced_is_per_environment_but_counts_distinct_units(self):
        """同一個未定價單位在兩個環境各有用量時，不得被數成兩個單位。

        加上 environment 維度之後，unpriced 逐環境各一筆（要知道是哪個環境
        沒有費率）；但報告說「N 個單位未填費率」時 N 必須是相異的
        (軸別, 單位)。初版直接取列表長度，1 個單位印成 2 個。
        """
        # 幣別填了、費率仍是 null：這樣才會走到 unpriced 而不是停在幣別關卡
        card = _priced_card(
            rate=None, currency="TWD", axis=AXIS_CORPUS, unit="seat_year"
        )
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "usage.jsonl"
            Mrliou_MRL_record_usage(
                ledger, "g", AXIS_CORPUS, "seat_year", 1, ENV_SANDBOX
            )
            Mrliou_MRL_record_usage(
                ledger, "g", AXIS_CORPUS, "seat_year", 1, "dl580"
            )
            rows = [
                r for r in Mrliou_MRL_read_usage(ledger)
                if not r.get("malformed")
            ]
        report = Mrliou_MRL_build_commerce_report(
            [{"origin_signature": "MrLiouWord", "path": "a.txt"}],
            ENV_SANDBOX,
            usage_records=rows,
            rate_card=card,
        )
        unpriced = report["unpriced"]
        # 逐環境各一筆，而且每一筆都講得出是哪個環境
        self.assertEqual(len(unpriced), 2)
        self.assertEqual(
            {entry["environment"] for entry in unpriced},
            {ENV_SANDBOX, "dl580"},
        )
        # 但只有一個單位沒有費率
        self.assertEqual(
            len({(entry["axis"], entry["unit"]) for entry in unpriced}), 1
        )
        self.assertIn(
            "1 個單位未填費率",
            Mrliou_MRL_format_commerce_report(report),
        )

    def test_declared_provenance_can_only_tighten_never_grant(self):
        """在列上自己寫 source_provenance='mrl_owned' 不得取得授權。"""
        self.assertEqual(
            Mrliou_MRL_classify_grant({"id": "u", "source_provenance": "mrl_owned"}),
            UNGRANTED_PENDING,
        )
        self.assertEqual(
            Mrliou_MRL_classify_grant(
                {"id": "u", "origin": "SomeOtherVendor",
                 "source_provenance": "mrl_owned"}
            ),
            FOREIGN_CLAIMED,
        )
        # 認不出來的宣告歸「待找回」，不歸「指控第三方」。
        self.assertEqual(
            Mrliou_MRL_classify_grant(
                {"id": "u", "origin": "MRL", "source_provenance": "typo_state"}
            ),
            UNGRANTED_PENDING,
        )
        # 宣告 foreign_marked 的列即使簽了本權威，也判他方。
        self.assertEqual(
            Mrliou_MRL_classify_grant(
                {"id": "u", "origin": "MRL", "source_provenance": "foreign_marked"}
            ),
            FOREIGN_CLAIMED,
        )

    def test_no_provenance_field_keeps_previous_behaviour(self):
        """沒有 source_provenance 的紀錄（例如授權本身）行為不變。"""
        self.assertEqual(
            Mrliou_MRL_classify_grant({"id": "a", "origin": "Mr.liou"}),
            MRL_GRANTED,
        )
        grant = MrliouMRLGrant(
            grantee="acme", axes=(AXIS_CORPUS,), artifact_owner="acme",
            source_repo="acme/repo", projection_role="licensee",
        )
        self.assertEqual(
            Mrliou_MRL_classify_grant(grant.to_dict()), MRL_GRANTED
        )

    def test_report_locates_unsigned_envelopes_as_a_breach(self):
        report = Mrliou_MRL_build_commerce_report(
            [{"id": "u-1", "origin_signature": "MrLiouWord",
              "source_provenance": UNSIGNED_PENDING_STATE}],
            ENV_SANDBOX,
        )
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["global_claim"])
        self.assertEqual(report["grants"][UNGRANTED_PENDING], 1)
        self.assertEqual(report["ungranted_pending_located"], ["u-1"])

    # ---------------- A2 network_phase 整值比對 ----------------
    def _registry(self, line):
        root = Path(tempfile.mkdtemp())
        (root / "registry").mkdir()
        (root / "registry" / "system_registry.yaml").write_text(
            f"system: probe\n{line}\n", encoding="utf-8"
        )
        return root

    def test_network_phase_is_matched_whole_not_as_a_prefix(self):
        """帶後綴的值不得被讀成 Phase 2。

        原本的前綴比對會把 "PHASE2_EXTERNAL_MAPPING-disabled" capture 成
        PHASE2_EXTERNAL_MAPPING、phase_known=True——一個本來是「關掉」的值
        反而開了對外授權的門。
        """
        cases = {
            'network_phase: "PHASE1_PRIVATE_LAN_ONLY"': (PHASE1_PRIVATE, True),
            "network_phase: PHASE1_PRIVATE_LAN_ONLY": (PHASE1_PRIVATE, True),
            "network_phase: 'PHASE1_PRIVATE_LAN_ONLY'": (PHASE1_PRIVATE, True),
            'network_phase: "PHASE1_PRIVATE_LAN_ONLY"   ': (PHASE1_PRIVATE, True),
            'network_phase: "PHASE1_PRIVATE_LAN_ONLY"  # 母體不公開':
                (PHASE1_PRIVATE, True),
            'network_phase: "PHASE2_EXTERNAL_MAPPING"': (PHASE2_EXTERNAL, True),
            # 以下全部必須落進保守 fallback 且 known=False
            'network_phase: "PHASE2_EXTERNAL_MAPPING-disabled"':
                (PHASE1_PRIVATE, False),
            "network_phase: PHASE2_EXTERNAL_MAPPING-disabled":
                (PHASE1_PRIVATE, False),
            'network_phase: "PHASE2_EXTERNAL_MAPPING-pending-owner-approval"':
                (PHASE1_PRIVATE, False),
            'network_phase: "PHASE2_EXTERNAL_MAPPING':  # 引號未閉合
                (PHASE1_PRIVATE, False),
            'network_phase: "PHASE3_SOMETHING_NEW"': (PHASE1_PRIVATE, False),
            "other_key: PHASE2_EXTERNAL_MAPPING": (PHASE1_PRIVATE, False),
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual(
                    Mrliou_MRL_read_network_phase(self._registry(line)), expected
                )

    def test_phase2_grant_is_blocked_when_the_registry_value_has_a_suffix(self):
        grant = MrliouMRLGrant(
            grantee="acme", axes=(AXIS_CORPUS,), artifact_owner="acme",
            source_repo="acme/repo", projection_role="licensee",
            phase=PHASE2_EXTERNAL,
        )
        root = self._registry(
            'network_phase: "PHASE2_EXTERNAL_MAPPING-disabled"'
        )
        with self.assertRaises(MrliouMRLPhaseViolation):
            Mrliou_MRL_authorize(grant, AXIS_CORPUS, root)

    def test_missing_registry_still_falls_back_to_phase1_unknown(self):
        self.assertEqual(
            Mrliou_MRL_read_network_phase(Path(tempfile.mkdtemp())),
            (PHASE1_PRIVATE, False),
        )

    # ---------------- B1 檔尾缺換行 ----------------
    def test_append_after_an_interrupted_write_does_not_swallow_the_record(self):
        """上一次寫入沒有換行時，新紀錄不得被黏進壞行而靜默遺失。"""
        ledger = Path(tempfile.mkdtemp()) / "ledger.jsonl"
        ledger.write_bytes(b'{"qty":')  # 中斷的寫入，檔尾無換行
        written = Mrliou_MRL_record_usage(
            ledger, "acme", AXIS_PARTICLE, "sdk_call", 7, ENV_DL580
        )
        self.assertEqual(written["qty"], 7)
        records = list(Mrliou_MRL_read_usage(ledger))
        self.assertEqual(len(records), 2)
        # 壞行留在原處，可指回去（LAW-2 只定位不刪除）
        self.assertTrue(records[0]["malformed"])
        self.assertEqual(records[0]["located"], "ledger.jsonl:1")
        # 新紀錄讀得回來，而且進得了加總
        self.assertEqual(records[1]["qty"], 7)
        self.assertEqual(
            Mrliou_MRL_sum_usage(records),
            {(ENV_DL580, AXIS_PARTICLE, "sdk_call"): Decimal(7)},
        )
        # append-only：既有的壞位元組一個都沒被改寫
        self.assertTrue(ledger.read_bytes().startswith(b'{"qty":\n'))

    def test_normal_append_does_not_insert_a_blank_line(self):
        ledger = Path(tempfile.mkdtemp()) / "ledger.jsonl"
        for _ in range(3):
            Mrliou_MRL_record_usage(
                ledger, "acme", AXIS_PARTICLE, "sdk_call", 1, ENV_DL580
            )
        self.assertEqual(len(ledger.read_bytes().splitlines()), 3)
        self.assertEqual(len(list(Mrliou_MRL_read_usage(ledger))), 3)

    # ---------------- B2 UTF-8 截斷行 ----------------
    def test_truncated_utf8_line_is_one_malformed_record_not_a_crash(self):
        """寫入端 ensure_ascii=False，所以中文欄位本來就是多位元組；
        append 在字元中途斷掉不得讓整份報告失敗。"""
        ledger = Path(tempfile.mkdtemp()) / "ledger.jsonl"
        good = json.dumps(
            {"grantee": "甲", "axis": AXIS_PARTICLE, "unit": "sdk_call",
             "qty": 1, "environment": ENV_DL580},
            ensure_ascii=False,
        ).encode("utf-8")
        truncated = '{"grantee": "中文測試'.encode("utf-8")[:-1]
        ledger.write_bytes(good + b"\n" + truncated + b"\n")

        records = list(Mrliou_MRL_read_usage(ledger))
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["qty"], 1)
        self.assertTrue(records[1]["malformed"])
        self.assertEqual(records[1]["located"], "ledger.jsonl:2")
        self.assertIn("utf-8", records[1]["detail"])

        report = Mrliou_MRL_build_commerce_report(
            [], ENV_DL580, usage_records=Mrliou_MRL_read_usage(ledger)
        )
        self.assertEqual(report["status"], "FAIL")
        self.assertIn(
            "InvalidUsageRecord", [f["reason"] for f in report["failures"]]
        )
        self.assertFalse(report["global_claim"])

    # ---------------- B3 rates 非 mapping ----------------
    def test_rate_card_with_non_mapping_rates_raises_a_typed_error(self):
        for broken in ([1], "nope", 5):
            with self.subTest(rates=broken):
                card = {"origin_signature": "MrLiouWord", "currency": "TWD",
                        "rates": broken}
                with self.assertRaises(MrliouMRLMeterError):
                    Mrliou_MRL_rate(card, AXIS_CORPUS, "seat_year")
                # 報告的合約是永不丟例外：整張費率表不採用並列成 failure。
                report = Mrliou_MRL_build_commerce_report(
                    [], ENV_SANDBOX, rate_card=card
                )
                self.assertEqual(report["status"], "FAIL")
                self.assertIn(
                    "rate_card", [f["located"] for f in report["failures"]]
                )
                self.assertFalse(report["priced"])

    def test_absent_or_null_rates_is_still_merely_unpriced(self):
        """rates 缺漏或 null 不是結構錯誤，仍然只是「未填價」。"""
        for rates in (None, {}):
            card = {"origin_signature": "MrLiouWord", "currency": "TWD"}
            if rates is not None:
                card["rates"] = rates
            with self.assertRaises(MrliouMRLUnpricedUnitError):
                Mrliou_MRL_rate(card, AXIS_CORPUS, "seat_year")

    def test_typed_error_is_a_commerce_error_and_attributeerror_is_not(self):
        """修法是丟 typed 例外，不是把報告的 except 放寬去吞 AttributeError
        ——那會連真正的程式錯誤一起吞掉。"""
        self.assertTrue(issubclass(MrliouMRLMeterError, MrliouMRLCommerceError))
        self.assertFalse(issubclass(AttributeError, MrliouMRLCommerceError))

    # ---------------- C environment 進加總維度 ----------------
    def test_usage_is_summed_per_environment(self):
        records = [
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 2,
             "environment": ENV_SANDBOX},
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 3,
             "environment": ENV_DL580},
        ]
        self.assertEqual(
            Mrliou_MRL_sum_usage(records),
            {
                (ENV_SANDBOX, AXIS_PARTICLE, "sdk_call"): Decimal(2),
                (ENV_DL580, AXIS_PARTICLE, "sdk_call"): Decimal(3),
            },
        )

    def test_mixed_environment_ledger_cannot_claim_the_declared_environment(self):
        """100 筆 sandbox + 1 筆 dl580 以 dl580 出報告：
        原本合成一個 101、failure_count=0、global_claim=True、PASS。"""
        records = [
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
             "environment": ENV_SANDBOX}
            for _ in range(100)
        ] + [
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
             "environment": ENV_DL580}
        ]
        report = Mrliou_MRL_build_commerce_report(
            [], ENV_DL580, usage_records=records
        )
        # 用量不再被合成一個數字
        self.assertEqual(
            report["usage"],
            [
                {"axis": AXIS_PARTICLE, "unit": "sdk_call",
                 "environment": ENV_DL580, "qty": "1",
                 "amount_state": "no_usable_rate_card"},
                {"axis": AXIS_PARTICLE, "unit": "sdk_call",
                 "environment": ENV_SANDBOX, "qty": "100",
                 "amount_state": "no_usable_rate_card"},
            ],
        )
        self.assertEqual(
            report["environments"],
            [{"environment": ENV_DL580, "records": 1},
             {"environment": ENV_SANDBOX, "records": 100}],
        )
        self.assertEqual(report["environment_mismatch"], [ENV_SANDBOX])
        # 不一致的列逐筆列出，不截斷
        mismatches = [
            f for f in report["failures"] if f["reason"] == "EnvironmentMismatch"
        ]
        self.assertEqual(len(mismatches), 100)
        self.assertFalse(report["global_claim"])
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("與宣告不符", Mrliou_MRL_format_commerce_report(report))

    def test_matching_environment_has_no_mismatch_failure(self):
        records = [
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
             "environment": ENV_DL580}
            for _ in range(5)
        ]
        report = Mrliou_MRL_build_commerce_report(
            [], ENV_DL580, usage_records=records
        )
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["global_claim"])
        self.assertEqual(report["environment_mismatch"], [])
        self.assertEqual(
            report["environments"], [{"environment": ENV_DL580, "records": 5}]
        )

    def test_record_without_environment_is_unspecified_not_silently_counted(self):
        record = {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 4}
        self.assertEqual(
            Mrliou_MRL_record_environment(record), USAGE_ENVIRONMENT_UNSPECIFIED
        )
        report = Mrliou_MRL_build_commerce_report(
            [], ENV_DL580, usage_records=[record]
        )
        self.assertEqual(report["environment_mismatch"],
                         [USAGE_ENVIRONMENT_UNSPECIFIED])
        self.assertFalse(report["global_claim"])
        # 用量仍然看得見，只是歸「未指明」，不是被丟掉
        self.assertEqual(report["usage"][0]["qty"], "4")
        self.assertEqual(
            report["usage"][0]["environment"], USAGE_ENVIRONMENT_UNSPECIFIED
        )

    def test_non_string_environment_is_reported_as_an_invalid_record(self):
        for bad in (5, "", "   ", True):
            with self.subTest(environment=bad):
                record = {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
                          "environment": bad}
                self.assertIsNotNone(Mrliou_MRL_usage_problem(record))
                report = Mrliou_MRL_build_commerce_report(
                    [], ENV_DL580, usage_records=[record]
                )
                self.assertEqual(report["status"], "FAIL")
                self.assertIn(
                    "InvalidUsageRecord",
                    [f["reason"] for f in report["failures"]],
                )

    def test_unspecified_environment_constants_do_not_drift(self):
        """Metering 與 Report 各有一個「未指明」常數，必須同值。"""
        self.assertEqual(ENV_UNSPECIFIED, USAGE_ENVIRONMENT_UNSPECIFIED)

    def test_empty_ledger_reports_no_environments(self):
        report = Mrliou_MRL_build_commerce_report([], ENV_DL580)
        self.assertEqual(report["environments"], [])
        self.assertEqual(report["environment_mismatch"], [])
        self.assertTrue(report["global_claim"])
        self.assertIn("無用量紀錄", Mrliou_MRL_format_commerce_report(report))


if __name__ == "__main__":
    unittest.main()
