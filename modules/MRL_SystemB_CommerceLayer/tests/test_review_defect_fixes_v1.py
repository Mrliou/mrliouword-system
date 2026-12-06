"""CodeRabbit 審查 Minor#2 / #3 / #4 / #5 的回歸測試。

origin_signature: MrLiouWord

四條都是「報告或判定看起來成立、實際上不成立」那一類，所以每一條都先在
這裡寫成一條會紅的測試，再去改程式：

- Minor#2  authority-lock 的四欄用 `str(x).strip()` 檢查，`str(None)` 是
           "None"（非空），所以 artifact_owner=None 的授權通得過，
           宣告欄位等於沒有宣告。
- Minor#3  完全沒給費率表時，報告的金額行印「費率表不可採用：簽名或幣別
           未過」——沒有任何費率表被拒，卻對一件沒發生的事下斷言。
- Minor#4  Mrliou_MRL_load_rate_card 用 json.loads 讀檔，單價若寫成 JSON
           數字會先變成二進位 float，精度在進 Decimal 之前就掉了。
- Minor#5  金額運算走預設 Decimal context（prec=28），超過 28 位有效位數
           的結果被靜默四捨五入，而費率表自己寫明「報告輸出的是精確值」。

用 unittest 撰寫，所以沒有 pytest 的環境也跑同一組斷言。
"""

import json
import sys
import tempfile
import unittest
from copy import deepcopy
from decimal import Decimal, localcontext
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = MODULE_DIR.parents[1]
sys.path.insert(0, str(REPO_ROOT))

from modules.MRL_SystemB_CommerceLayer import (  # noqa: E402
    AXIS_CORPUS,
    AXIS_PARTICLE,
    AXIS_VERIFICATION,
    COMMERCE_AXES,
    ENV_SANDBOX,
    PHASE1_PRIVATE,
    MrliouMRLGrant,
    MrliouMRLGrantError,
    MrliouMRLMeterError,
    MrliouMRLUnpricedUnitError,
    Mrliou_MRL_build_commerce_report,
    Mrliou_MRL_format_commerce_report,
    Mrliou_MRL_load_rate_card,
    Mrliou_MRL_price,
    Mrliou_MRL_rate,
    Mrliou_MRL_sum_usage,
    Mrliou_MRL_sum_usage_located,
)
from modules.MRL_SystemB_CommerceLayer.Mrliou_MRL_Metering_v1 import (  # noqa: E402
    MONEY_EXACT_PREC,
    Mrliou_MRL_exact_add,
    Mrliou_MRL_exact_mul,
)

AUTHORITY_LOCK_FIELDS = ("artifact_owner", "source_repo", "projection_role")


def _grant(**overrides):
    base = dict(
        grantee="acme-internal",
        axes=(AXIS_CORPUS, AXIS_VERIFICATION),
        artifact_owner="Mr.liou",
        source_repo="dofaromg/mrliouword-system",
        projection_role="licensed_carrier",
        seats=3,
        phase=PHASE1_PRIVATE,
        environment=ENV_SANDBOX,
    )
    base.update(overrides)
    return MrliouMRLGrant(**base)


def _priced_card(rate="0.5", currency="TWD", axis=AXIS_PARTICLE,
                 unit="sdk_call"):
    card = deepcopy(Mrliou_MRL_load_rate_card())
    card["currency"] = currency
    card["rates"][axis][unit] = rate
    return card


def _one_usage(axis=AXIS_PARTICLE, unit="sdk_call", qty=3):
    return [{"axis": axis, "unit": unit, "qty": qty,
             "environment": ENV_SANDBOX, "grantee": "acme-internal"}]


class Minor2AuthorityLockMustBeDeclaredNotStringified(unittest.TestCase):
    """Minor#2：四欄宣告必須是真的有宣告，不是 str() 之後看起來非空。"""

    def test_baseline_grant_is_valid(self):
        self.assertEqual(_grant().artifact_owner, "Mr.liou")

    def test_none_is_not_a_declaration(self):
        for name in AUTHORITY_LOCK_FIELDS:
            with self.subTest(field=name):
                with self.assertRaises(MrliouMRLGrantError):
                    _grant(**{name: None})
        with self.assertRaises(MrliouMRLGrantError):
            _grant(grantee=None)

    def test_non_string_values_are_not_declarations(self):
        for value in (123, 0, [], ["Mr.liou"], {}, {"owner": "Mr.liou"}, True):
            for name in AUTHORITY_LOCK_FIELDS:
                with self.subTest(field=name, value=repr(value)):
                    with self.assertRaises(MrliouMRLGrantError):
                        _grant(**{name: value})
            with self.subTest(field="grantee", value=repr(value)):
                with self.assertRaises(MrliouMRLGrantError):
                    _grant(grantee=value)

    def test_blank_strings_are_still_rejected(self):
        for value in ("", "   ", "\t\n"):
            for name in AUTHORITY_LOCK_FIELDS + ("grantee",):
                with self.subTest(field=name, value=repr(value)):
                    with self.assertRaises(MrliouMRLGrantError):
                        _grant(**{name: value})

    def test_error_message_names_the_offending_field(self):
        for name in AUTHORITY_LOCK_FIELDS:
            with self.subTest(field=name):
                with self.assertRaises(MrliouMRLGrantError) as caught:
                    _grant(**{name: None})
                self.assertIn(name, str(caught.exception))


class Minor3AbsentRateCardIsNotARejectedRateCard(unittest.TestCase):
    """Minor#3：沒給費率表 ≠ 費率表被拒。報告不得對沒發生的事下斷言。"""

    def test_absent_rate_card_records_no_rejection(self):
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(), rate_card=None,
        )
        self.assertEqual(len(report["usage"]), 1)
        self.assertIsNone(report["amount_total"])
        self.assertFalse(report["priced"])
        self.assertEqual(report["unpriced"], [])
        # 一筆 rate_card 的拒絕紀錄都不該有——根本沒給費率表。
        self.assertEqual(
            [item for item in report["failures"]
             if item.get("located") == "rate_card"],
            [],
        )
        self.assertFalse(report["rate_card_present"])
        self.assertFalse(report["rate_card_rejected"])

    def test_absent_rate_card_money_line_does_not_claim_a_rejection(self):
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(), rate_card=None,
        )
        text = Mrliou_MRL_format_commerce_report(report)
        self.assertNotIn("簽名或幣別未過", text)
        self.assertNotIn("費率表不可採用", text)
        self.assertIn("未提供費率表", text)

    def test_a_genuinely_rejected_rate_card_still_says_so(self):
        """修正不得把真正該講的拒絕一起消音。"""
        for broken, why in (
            ({"origin_signature": "SomeOtherVendor"}, "簽名"),
            ({"currency": None}, "幣別"),
        ):
            with self.subTest(why=why):
                card = _priced_card()
                card.update(broken)
                report = Mrliou_MRL_build_commerce_report(
                    artifacts=[], environment=ENV_SANDBOX,
                    usage_records=_one_usage(), rate_card=card,
                )
                self.assertTrue(report["rate_card_present"])
                self.assertTrue(report["rate_card_rejected"])
                located = [item for item in report["failures"]
                           if item.get("located") == "rate_card"]
                self.assertEqual(len(located), 1, report["failures"])
                text = Mrliou_MRL_format_commerce_report(report)
                self.assertIn("費率表不可採用", text)

    def test_usable_rate_card_is_present_and_not_rejected(self):
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(), rate_card=_priced_card(),
        )
        self.assertTrue(report["rate_card_present"])
        self.assertFalse(report["rate_card_rejected"])
        self.assertTrue(report["priced"])
        self.assertIn("合計", Mrliou_MRL_format_commerce_report(report))

    def test_no_usage_and_no_rate_card_still_reads_as_metering_only(self):
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=[], rate_card=None,
        )
        self.assertIn("未提供費率表",
                      Mrliou_MRL_format_commerce_report(report))

    def test_legacy_report_without_the_new_field_keeps_old_text(self):
        """舊版報告字典沒有 rate_card_rejected，格式化不得崩掉。"""
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(), rate_card=None,
        )
        legacy = {key: value for key, value in report.items()
                  if key not in ("rate_card_present", "rate_card_rejected")}
        text = Mrliou_MRL_format_commerce_report(legacy)
        self.assertIn("無法計價", text)


class Minor4RateCardJsonMustNotGoThroughBinaryFloat(unittest.TestCase):
    """Minor#4：單價寫成 JSON 數字時，精度不得在進 Decimal 前就掉。"""

    #: 超過 float 能精確表示的位數：float 會把它折成 0.12345678901234568。
    LONG_RATE = "0.12345678901234567890123"

    def _write_card(self, tmp, rate_literal):
        card = deepcopy(Mrliou_MRL_load_rate_card())
        card["currency"] = "TWD"
        text = json.dumps(card)
        # 直接換成 JSON 數字字面值（不加引號），才會走 parse_float。
        text = text.replace('"sdk_call": null', f'"sdk_call": {rate_literal}')
        path = Path(tmp) / "card.json"
        path.write_text(text, encoding="utf-8")
        return path

    def test_json_number_rate_keeps_every_digit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_card(tmp, self.LONG_RATE)
            card = Mrliou_MRL_load_rate_card(path)
            rate = Mrliou_MRL_rate(card, AXIS_PARTICLE, "sdk_call")
            self.assertEqual(rate, Decimal(self.LONG_RATE))
            self.assertEqual(str(rate), self.LONG_RATE)

    def test_float_round_trip_would_have_lost_digits(self):
        """證明上一條不是空測：同一個字面值走 float 真的會掉位數。"""
        self.assertNotEqual(
            Decimal(str(float(self.LONG_RATE))), Decimal(self.LONG_RATE)
        )

    def test_integer_and_string_rates_still_load(self):
        for literal, expected in (("2", Decimal("2")),
                                  ('"0.25"', Decimal("0.25"))):
            with self.subTest(literal=literal):
                with tempfile.TemporaryDirectory() as tmp:
                    path = self._write_card(tmp, literal)
                    card = Mrliou_MRL_load_rate_card(path)
                    self.assertEqual(
                        Mrliou_MRL_rate(card, AXIS_PARTICLE, "sdk_call"),
                        expected,
                    )

    def test_non_finite_json_literals_are_still_refused(self):
        for literal in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(literal=literal):
                with tempfile.TemporaryDirectory() as tmp:
                    path = self._write_card(tmp, literal)
                    card = Mrliou_MRL_load_rate_card(path)
                    # Mrliou_MRL_rate 會把 MeterError 收成
                    # MrliouMRLUnpricedUnitError（兩者同為
                    # MrliouMRLCommerceError 的子類，但不互相繼承）。
                    with self.assertRaises(MrliouMRLUnpricedUnitError):
                        Mrliou_MRL_rate(card, AXIS_PARTICLE, "sdk_call")


class Minor5MoneyArithmeticMustBeExact(unittest.TestCase):
    """Minor#5：預設 prec=28 會靜默四捨五入；費率表宣稱輸出精確值。"""

    #: 32 位有效位數。乘以 3 就已經超過預設 context 的 28 位；自乘需要 63 位。
    #: 刻意放在費率（可以是十進位字串）而不是 qty——帳本的 qty 依契約必須是
    #: JSON 數字，那是另一條規則，不在這裡動。
    WIDE = "1.0000000000000000000000000000001"

    @staticmethod
    def _exact(left, right):
        with localcontext() as ctx:
            ctx.prec = MONEY_EXACT_PREC
            return Decimal(left) * Decimal(right)

    def test_default_context_would_have_rounded(self):
        """證明這條不是空測：同一個乘法在預設 context 下真的被改過。"""
        self.assertNotEqual(
            Decimal(self.WIDE) * Decimal(self.WIDE),
            self._exact(self.WIDE, self.WIDE),
        )

    def test_price_is_exact_beyond_28_digits(self):
        card = _priced_card(rate=self.WIDE)
        self.assertEqual(
            Mrliou_MRL_price(card, AXIS_PARTICLE, "sdk_call", self.WIDE),
            self._exact(self.WIDE, self.WIDE),
        )

    def test_exact_helpers_agree_with_high_precision_arithmetic(self):
        self.assertEqual(
            Mrliou_MRL_exact_mul(Decimal(self.WIDE), Decimal(self.WIDE), "t"),
            self._exact(self.WIDE, self.WIDE),
        )
        with localcontext() as ctx:
            ctx.prec = MONEY_EXACT_PREC
            expected = Decimal("1e-40") + Decimal("1")
        self.assertEqual(
            Mrliou_MRL_exact_add(Decimal("1e-40"), Decimal("1"), "t"),
            expected,
        )

    def test_sum_usage_does_not_round_a_wide_total(self):
        # qty 依帳本契約是 JSON 數字，所以用整數湊出 31 位的加總：
        # 10**30 + 1 = 1000000000000000000000000000001，預設 prec=28 會把
        # 尾端那個 1 靜默修掉。
        records = [
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 10 ** 30,
             "environment": ENV_SANDBOX},
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
             "environment": ENV_SANDBOX},
        ]
        totals = Mrliou_MRL_sum_usage(records)
        self.assertEqual(len(totals), 1, totals)
        total = list(totals.values())[0]
        self.assertEqual(total, Decimal(10 ** 30 + 1))
        # 證明這條不是空測：預設 context 下「+1」與「+2」被修成同一個數字，
        # 尾端的差異整個消失；精確運算下兩者不同。
        self.assertEqual(
            Decimal(10 ** 30) + Decimal(1), Decimal(10 ** 30) + Decimal(2)
        )
        self.assertNotEqual(Decimal(10 ** 30 + 1), Decimal(10 ** 30 + 2))

    def test_report_amount_total_is_exact(self):
        card = _priced_card(rate=self.WIDE)
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(qty=3), rate_card=card,
        )
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["amount_total"],
                         str(self._exact(self.WIDE, "3")))
        self.assertTrue(report["priced"])
        # 空測防護：這個金額真的超過預設 context 放得下的位數。
        self.assertNotEqual(report["amount_total"],
                            str(Decimal(self.WIDE) * Decimal(3)))

    def test_ordinary_amounts_are_unchanged(self):
        """修正不得改動一般金額的輸出形狀。"""
        card = _priced_card(rate="0.1")
        self.assertEqual(
            Mrliou_MRL_price(card, AXIS_PARTICLE, "sdk_call", 3),
            Decimal("0.3"),
        )
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(qty=3), rate_card=card,
        )
        self.assertEqual(report["amount_total"], "0.3")
        self.assertEqual(report["currency"], "TWD")

    def test_an_inexpressible_amount_is_reported_not_silently_rounded(self):
        """真的超出保護位數時，要變成一筆可定位的 failure，報告仍不丟例外。"""
        huge = "1." + "0" * (MONEY_EXACT_PREC + 10) + "1"
        card = _priced_card(rate=huge)
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(qty=3), rate_card=card,
        )
        self.assertIsNone(report["amount_total"])
        self.assertFalse(report["priced"])
        self.assertTrue(report["failures"])

    def test_usage_sum_precision_failure_does_not_discard_the_report(self):
        """Codex 在 PR #102 抓到的：為了修 Minor#5 讓 sum_usage 會丟例外，
        但報告呼叫它時沒有接——那會把已收集的 artifact failures 一起帶走，
        正是 Minor#12 的形狀，由這次修正重新製造出來的。
        """
        records = [
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1e200,
             "environment": ENV_SANDBOX},
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
             "environment": ENV_SANDBOX},
        ]
        # 先證明加總本身真的放不下（這條不是空測）。
        with self.assertRaises(MrliouMRLMeterError):
            Mrliou_MRL_sum_usage(records)

        for card, why in ((None, "沒有費率表"), (_priced_card(), "有費率表")):
            with self.subTest(why=why):
                report = Mrliou_MRL_build_commerce_report(
                    artifacts=[{"id": "unsigned-1"}], environment=ENV_SANDBOX,
                    usage_records=records, rate_card=card,
                )
                self.assertTrue(report["usage_total_failed"])
                self.assertEqual(report["status"], "FAIL")
                summed = [item for item in report["failures"]
                          if item["located"].startswith("usage:")
                          and "cannot be computed exactly" in item["detail"]]
                self.assertEqual(len(summed), 1, report["failures"])
                # 失敗要指得回那一組，不是一句含混的「usage:sum」。
                self.assertEqual(
                    summed[0]["located"],
                    f"usage:{ENV_SANDBOX}/{AXIS_PARTICLE}/sdk_call",
                )
                # 已收集的 artifact 觀測沒有被帶走。
                self.assertEqual(report["grants"]["ungranted_pending"], 1)
                # 絕不出現「合計 0」——那是把算不出來的用量說成零。
                self.assertIsNone(report["amount_total"])
                self.assertFalse(report["priced"])
                text = Mrliou_MRL_format_commerce_report(report)
                self.assertIn("用量加總無法精確計算", text)
                self.assertNotIn("只計量不計價", text)

    def test_a_filled_rate_is_never_reported_as_未填費率(self):
        """CodeRabbit 在 PR #102 抓到的：算不出精確值時逐列印「未填費率」，
        而 `entry["rate"]` 明明是填了的——又是一句不實陳述，由本 PR 新寫的
        精確運算路徑產生。
        """
        huge = "1." + "0" * (MONEY_EXACT_PREC + 10) + "1"
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(qty=3), rate_card=_priced_card(rate=huge),
        )
        entry = report["usage"][0]
        self.assertEqual(entry["amount_state"], "uncomputable")
        self.assertIsNone(entry["amount"])
        # 證明不是空測：費率確實在 entry 裡，而且就是那個填進去的值。
        self.assertEqual(entry["rate"], huge)
        text = Mrliou_MRL_format_commerce_report(report)
        self.assertIn("無法精確計算", text)
        self.assertNotIn("未填費率", text)

    def test_each_reason_for_a_missing_amount_reads_differently(self):
        """三種「沒有金額」要分得開：沒有可採用費率表／費率未填／算不出。"""
        cases = (
            (None, "no_usable_rate_card", "未計價（無可採用費率表）"),
            (_priced_card(rate="0.5", axis=AXIS_CORPUS, unit="seat_year"),
             "rate_missing", "未填費率"),
        )
        for card, state, wording in cases:
            with self.subTest(state=state):
                report = Mrliou_MRL_build_commerce_report(
                    artifacts=[], environment=ENV_SANDBOX,
                    usage_records=_one_usage(qty=3), rate_card=card,
                )
                entry = report["usage"][0]
                self.assertEqual(entry["amount_state"], state)
                self.assertIn(wording,
                              Mrliou_MRL_format_commerce_report(report))

    def test_a_priced_row_is_marked_priced(self):
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(qty=3), rate_card=_priced_card(rate="0.5"),
        )
        entry = report["usage"][0]
        self.assertEqual(entry["amount_state"], "priced")
        self.assertEqual(entry["amount"], "1.5")

    def test_legacy_entry_without_amount_state_keeps_old_wording(self):
        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX,
            usage_records=_one_usage(qty=3), rate_card=None,
        )
        legacy = dict(report)
        legacy["usage"] = [{k: v for k, v in report["usage"][0].items()
                            if k != "amount_state"}]
        self.assertIn("未填費率", Mrliou_MRL_format_commerce_report(legacy))

    def test_one_failing_group_does_not_erase_the_others(self):
        """CodeRabbit 在 PR #102 的追問：我原本的修法把 usage_totals 整個
        清空，於是加總成功的組別也一起消失——又是「已觀測事實被失敗帶走」。
        """
        records = [
            # 這一組加總放不下（1e200 + 1 需要 201 位）
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1e200,
             "environment": ENV_SANDBOX},
            {"axis": AXIS_PARTICLE, "unit": "sdk_call", "qty": 1,
             "environment": ENV_SANDBOX},
            # 這兩組完全算得出來，不該被帶走
            {"axis": AXIS_PARTICLE, "unit": "particle_conversion", "qty": 7,
             "environment": ENV_SANDBOX},
            {"axis": AXIS_PARTICLE, "unit": "particle_conversion", "qty": 5,
             "environment": ENV_SANDBOX},
            {"axis": AXIS_CORPUS, "unit": "seat_year", "qty": 2,
             "environment": ENV_SANDBOX},
        ]
        totals, failures = Mrliou_MRL_sum_usage_located(records)
        self.assertEqual(len(failures), 1, failures)
        self.assertEqual(failures[0]["located"],
                         f"usage:{ENV_SANDBOX}/{AXIS_PARTICLE}/sdk_call")
        self.assertEqual(
            totals[(ENV_SANDBOX, AXIS_PARTICLE, "particle_conversion")],
            Decimal(12),
        )
        self.assertEqual(totals[(ENV_SANDBOX, AXIS_CORPUS, "seat_year")],
                         Decimal(2))
        self.assertNotIn((ENV_SANDBOX, AXIS_PARTICLE, "sdk_call"), totals)

        report = Mrliou_MRL_build_commerce_report(
            artifacts=[], environment=ENV_SANDBOX, usage_records=records,
            rate_card=_priced_card(rate="0.5", axis=AXIS_PARTICLE,
                                   unit="particle_conversion"),
        )
        shown = {(e["axis"], e["unit"]): e for e in report["usage"]}
        # 算得出來的兩組還在，而且 particle_conversion 還算出了金額。
        self.assertIn((AXIS_PARTICLE, "particle_conversion"), shown)
        self.assertIn((AXIS_CORPUS, "seat_year"), shown)
        self.assertEqual(shown[(AXIS_PARTICLE, "particle_conversion")]["qty"],
                         "12")
        self.assertEqual(shown[(AXIS_PARTICLE, "particle_conversion")]["amount"],
                         "6.0")
        # 失敗那一組不出現在 usage，但以可定位的 failure 存在。
        self.assertNotIn((AXIS_PARTICLE, "sdk_call"), shown)
        self.assertTrue(report["usage_total_failed"])
        # 整體金額仍然不可得——不得因為「大部分算出來了」就給一個總數。
        self.assertIsNone(report["amount_total"])
        self.assertFalse(report["priced"])
        self.assertEqual(report["status"], "FAIL")

    def test_sum_usage_located_matches_sum_usage_when_everything_is_exact(self):
        """全部算得出來時，兩支加總必須給出完全一樣的 totals（合約不變）。"""
        records = _one_usage(qty=3) + [
            {"axis": AXIS_CORPUS, "unit": "seat_year", "qty": 2,
             "environment": ENV_SANDBOX},
        ]
        totals, failures = Mrliou_MRL_sum_usage_located(records)
        self.assertEqual(failures, [])
        self.assertEqual(totals, Mrliou_MRL_sum_usage(records))

    def test_axis_units_cover_every_axis(self):
        """Minor#13 的同形保險：這個檔案裡的軸別常數不是空的。"""
        self.assertEqual(len(COMMERCE_AXES), 4)
        self.assertIn(AXIS_PARTICLE, COMMERCE_AXES)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
