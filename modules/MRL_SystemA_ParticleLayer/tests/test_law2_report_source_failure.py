"""LAW-2 報告在「來源本身壞掉」時不得連同已累積的結果一起丟失。

origin_signature: MrLiouWord

審查編號 Minor#12。Mrliou_MRL_build_law2_report 的 docstring 寫明
`catch_errors=True` 時「報告因此永不丟例外」，但那只擋住
adapter.roundtrip_check 丟出的例外。來源可迭代物自己在中途丟例外時
（DB cursor 斷線、產生器內部出錯），例外是在 `for row in selected_rows`
取下一筆時發生的，整個函式連同已經驗完的 failures / provenance 計數
一起消失——已觀測到的違約因此查不到了，正是 LAW-2「只定位、不刪除」
要避免的事。

用 unittest 撰寫，所以沒有 pytest 的環境也跑同一組斷言。
"""

import sys
import unittest
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_DIR))

from MRL_SystemA_ParticleLayer import MemoryAdapter  # noqa: E402
from Mrliou_MRL_Law2_Report_v1 import (  # noqa: E402
    SOURCE_FAILURE_REASON,
    Mrliou_MRL_build_law2_report as build_report,
    Mrliou_MRL_format_law2_report as format_report,
)


class _SourceDied(RuntimeError):
    """只在這個測試裡用，代表來源自己壞掉（不是某一列的內容壞掉）。"""


def _rows_then_die(good=2):
    """先吐 good 筆可逆的列，然後來源自己壞掉。"""
    for index in range(good):
        yield {"id": f"ok-{index}", "origin": "MrLiouWord",
               "payload": {"x": [1, 2]}}
    raise _SourceDied("cursor died halfway")


class Law2ReportSurvivesSourceFailure(unittest.TestCase):
    def test_report_is_returned_not_discarded_when_source_raises(self):
        report = build_report(MemoryAdapter(), _rows_then_die(2), "sandbox")

        # 已經驗完的兩筆必須還在報告裡——它們是已觀測事實。
        self.assertEqual(report["checked"], 2)
        self.assertEqual(report["provenance"]["mrl_owned"], 2)

        # 來源壞掉要被列成一筆可定位的 failure，不是靜默吞掉。
        source_failures = [
            item for item in report["failures"]
            if item["reason"] == SOURCE_FAILURE_REASON
        ]
        self.assertEqual(len(source_failures), 1, report["failures"])
        self.assertEqual(source_failures[0]["located"], "row-source:after-row-2")
        self.assertIn("cursor died halfway", source_failures[0]["detail"])
        self.assertEqual(source_failures[0]["exception"], "_SourceDied")

        self.assertEqual(report["status"], "FAIL")

    def test_a_dead_source_never_claims_a_known_total_or_global_pass(self):
        report = build_report(MemoryAdapter(), _rows_then_die(2), "sandbox")
        # 來源在中途死掉，剩下有幾列無從得知：絕不猜一個總數。
        self.assertFalse(report["total_rows_known"])
        self.assertIsNone(report["total_rows"])
        self.assertIsNone(report["coverage"])
        self.assertTrue(report["sampled"])
        self.assertFalse(report["global_claim"])
        self.assertTrue(report["source_exhausted"] is False)

    def test_source_failure_on_the_very_first_row_still_returns_a_report(self):
        def dies_immediately():
            raise _SourceDied("nothing to read")
            yield {}  # pragma: no cover - 讓它成為產生器

        report = build_report(MemoryAdapter(), dies_immediately(), "sandbox")
        self.assertEqual(report["checked"], 0)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["failures"][0]["located"],
                         "row-source:after-row-0")
        self.assertFalse(report["global_claim"])

    def test_healthy_source_still_reports_exhausted_and_known_total(self):
        """修正不得改動原本正常路徑的合約。"""
        rows = [{"id": "a", "origin": "MrLiouWord"},
                {"id": "b", "origin": "MrLiouWord"}]
        report = build_report(MemoryAdapter(), iter(rows), "sandbox")
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["source_exhausted"])
        self.assertTrue(report["total_rows_known"])
        self.assertEqual(report["total_rows"], 2)
        self.assertEqual(report["coverage"], 1.0)
        self.assertTrue(report["global_claim"])

    def test_formatter_says_why_the_total_is_unknown(self):
        """總數未知的原因要講對：來源死掉 ≠ 為了有界消耗提前停止。"""
        dead = format_report(build_report(MemoryAdapter(), _rows_then_die(2),
                                          "sandbox"))
        self.assertIn("來源中途失敗", dead)
        self.assertNotIn("為有界消耗提前停止", dead)

        bounded = format_report(build_report(MemoryAdapter(),
                                             _rows_then_die(5), "sandbox",
                                             sample_n=2))
        self.assertIn("為有界消耗提前停止", bounded)
        self.assertNotIn("來源中途失敗", bounded)

    def test_catch_errors_false_still_propagates_the_source_exception(self):
        """catch_errors=False 的既有合約：例外原樣往外傳，型別不被改寫。"""
        with self.assertRaises(_SourceDied):
            build_report(MemoryAdapter(), _rows_then_die(1), "sandbox",
                         catch_errors=False)

    def test_sampling_limit_is_not_reported_as_source_exhaustion(self):
        """Codex 在 PR #102 抓到的：islice 用完不等於原來源走完。

        抽一筆、來源還有兩筆時，`islice` 一樣會 StopIteration；若據此寫
        `source_exhausted=True`，那個欄位就在說謊——原來源下一次 next()
        照樣吐得出東西。確認來源真的空了只能多取一筆，而那會破壞有界消耗，
        所以此時留 False，不猜。
        """
        source = iter([{"id": "a", "origin": "MrLiouWord"},
                       {"id": "b", "origin": "MrLiouWord"},
                       {"id": "c", "origin": "MrLiouWord"}])
        report = build_report(MemoryAdapter(), source, "sandbox", sample_n=1)
        self.assertEqual(report["checked"], 1)
        self.assertFalse(report["source_exhausted"])
        self.assertFalse(report["total_rows_known"])
        # 證明這條不是空測：原來源確實還有下一筆。
        self.assertEqual(next(source), {"id": "b", "origin": "MrLiouWord"})

    def test_source_shorter_than_the_sample_limit_is_exhaustion(self):
        """來源比抽樣上限短時，islice 的 StopIteration 真的代表來源走完。"""
        source = iter([{"id": "a", "origin": "MrLiouWord"}])
        report = build_report(MemoryAdapter(), source, "sandbox", sample_n=5)
        self.assertEqual(report["checked"], 1)
        self.assertTrue(report["source_exhausted"])
        self.assertTrue(report["total_rows_known"])
        self.assertEqual(report["total_rows"], 1)

    def test_bounded_sampling_is_unaffected_by_the_guard(self):
        """抽樣有界消耗：只取 sample_n 筆，來源沒被走到壞掉那一步。"""
        report = build_report(MemoryAdapter(), _rows_then_die(5), "sandbox",
                              sample_n=2)
        self.assertEqual(report["checked"], 2)
        self.assertEqual(report["status"], "PASS")
        self.assertFalse(report["total_rows_known"])
        self.assertEqual(
            [item for item in report["failures"]
             if item["reason"] == SOURCE_FAILURE_REASON],
            [],
        )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
