"""LAW-0 authority and LAW-2 compatibility regressions.

origin_signature: MrLiouWord
Uses unittest so the same regressions also run without pytest installed.
"""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_DIR))

from MRL_SystemA_ParticleLayer import (  # noqa: E402 - legacy module import path
    FileIndexAdapter,
    MemoryAdapter,
    OriginSignatureError,
    ParticleLayerError,
    PersonaAdapter,
    RoundtripViolation,
    verify_law2,
)
from Mrliou_MRL_Law2_Report_v1 import (  # noqa: E402
    Mrliou_MRL_build_law2_report as build_report,
)
from Mrliou_MRL_Provenance_v1 import (  # noqa: E402
    FOREIGN_MARKED,
    MRL_OWNED,
    UNSIGNED_PENDING,
    Mrliou_MRL_classify_source,
    Mrliou_MRL_classify_source as classify,
)


class LawContractRegressions(unittest.TestCase):
    def test_conflicting_signatures_rejected_in_both_directions(self):
        for origin, signature in (
            ("MrLiouWord", "foreign"), ("foreign", "MrLiouWord")
        ):
            row = {"id": "conflict", "origin": origin,
                   "origin_signature": signature, "payload": {"x": [1, 2]}}
            original = deepcopy(row)
            self.assertEqual(classify(row), "foreign_marked")
            for adapter in (PersonaAdapter(), MemoryAdapter(), FileIndexAdapter()):
                with self.assertRaises(OriginSignatureError):
                    adapter.to_unified(row)
                with self.assertRaises(OriginSignatureError):
                    verify_law2(adapter, [row])
            report = build_report(PersonaAdapter(), [row], "sandbox")
            self.assertEqual(report["foreign_marked_located"], ["conflict"])
            self.assertEqual(report["failures"][0]["reason"], "OriginSignatureError")
            self.assertEqual(row, original)

    def test_authority_states_and_verbatim_roundtrip(self):
        for fields, state in (
            ({}, "unsigned_pending"),
            ({"origin": "MrLiouWord"}, "mrl_owned"),
            ({"origin_signature": "MrLiouWord"}, "mrl_owned"),
            ({"origin": "MrLiouWord", "origin_signature": "MrLiouWord"}, "mrl_owned"),
        ):
            row = {"id": "r", "nested": {"values": [1, None]}, **fields}
            original = deepcopy(row)
            adapter = MemoryAdapter()
            particle = adapter.to_unified(row)
            self.assertEqual(particle.source_provenance, state)
            self.assertEqual(adapter.from_unified(particle), original)
            self.assertEqual(row, original)
            self.assertEqual(particle.state, original)

    def test_missing_identifier_preserves_exception_and_report_diagnostic(self):
        adapter = PersonaAdapter()
        with self.assertRaises(ParticleLayerError) as raised:
            verify_law2(adapter, [{"origin": "MrLiouWord"}])
        self.assertIs(type(raised.exception), ParticleLayerError)
        self.assertIn("no identifier found", str(raised.exception))
        report = build_report(adapter, [{"origin": "MrLiouWord"}], "sandbox")
        self.assertEqual(report["failures"][0]["reason"], "ParticleLayerError")
        self.assertEqual(report["failures"][0]["located"], "row-1")

    def test_original_exception_instance_propagates(self):
        error = ValueError("original diagnostic")

        class RaisingAdapter(PersonaAdapter):
            def roundtrip_check(self, row):
                raise error
        with self.assertRaises(ValueError) as raised:
            verify_law2(RaisingAdapter(), [{"id": "r"}])
        self.assertIs(raised.exception, error)

    def test_real_mismatch_retains_roundtrip_violation(self):
        class MismatchAdapter(PersonaAdapter):
            def roundtrip_check(self, row):
                return False
        rows = [{"id": "bad"}]
        with self.assertRaises(RoundtripViolation):
            verify_law2(MismatchAdapter(), rows)
        report = build_report(MismatchAdapter(), rows, "sandbox")
        self.assertEqual(report["failure_count"], 1)
        self.assertEqual(report["failures"][0]["reason"], "RoundtripMismatch")

    def test_sample_never_requests_row_101(self):
        def guarded():
            for i in range(100):
                yield {"id": str(i)}
            raise AssertionError("read beyond sample")
        adapter = PersonaAdapter()
        self.assertEqual(verify_law2(adapter, guarded())["checked"], 100)
        for options in ({}, {"count_total": False}):
            report = build_report(adapter, guarded(), "sandbox", sample_n=100, **options)
            self.assertEqual(report["checked"], 100)
            self.assertIsNone(report["total_rows"])
            self.assertIsNone(report["coverage"])
            self.assertFalse(report["global_claim"])

    def test_large_and_unbounded_sources_remain_resumable(self):
        from itertools import count
        for indices in (range(10**9), count()):
            rows = ({"id": i} for i in indices)
            self.assertEqual(verify_law2(PersonaAdapter(), rows)["checked"], 100)
            self.assertEqual(next(rows)["id"], 100)

    def test_zero_sample_does_not_touch_source(self):
        def forbidden():
            raise AssertionError("zero sample read input")
            yield
        report = build_report(PersonaAdapter(), forbidden(), "sandbox", sample_n=0)
        self.assertEqual(report["checked"], 0)
        self.assertFalse(report["global_claim"])

    def test_explicit_total_count_and_full_verification(self):
        rows = [{"id": str(i)} for i in range(250)]
        report = build_report(PersonaAdapter(), iter(rows), "sandbox", sample_n=100,
                              count_total=True)
        self.assertEqual(report["total_rows"], 250)
        self.assertEqual(report["coverage"], 0.4)
        self.assertFalse(report["global_claim"])
        report = build_report(PersonaAdapter(), iter(rows[:3]), "sandbox", sample_n=100)
        self.assertEqual(report["total_rows"], 3)
        self.assertTrue(report["global_claim"])

    def test_mother_corpus_roundtrips_without_changes(self):
        corpus = json.loads((MODULE_DIR.parents[1] / "core/particle_dict.json").read_text())
        particles = corpus["particles"]
        for adapter in (PersonaAdapter(), MemoryAdapter(), FileIndexAdapter()):
            rows = [{"id": key, "origin": corpus["origin"], "particle": particle}
                    for key, particle in particles.items()]
            original = deepcopy(rows)
            report = build_report(adapter, rows, "sandbox")
            self.assertEqual(report["failure_count"], 0)
            self.assertTrue(report["global_claim"])
            self.assertEqual(report["provenance"]["mrl_owned"], len(particles))
            self.assertEqual(rows, original)


class Pr99UnsignedSourceNotLaundered(unittest.TestCase):
    """A1：未簽名的第三方來源不得因 LAW-0 的簽名而被升格成自有。

    UnifiedParticle.source_provenance 記住「來源本來有沒有簽名」，但
    to_mrl() 就是 asdict()，而粒子的 origin_signature 恆為 MrLiouWord。
    分類器若只讀 ORIGIN_KEYS，envelope 就會被判成 mrl_owned。
    """

    def test_envelope_of_an_unsigned_row_stays_unsigned_pending(self):
        row = {"id": "u-1", "name": "third party"}
        self.assertEqual(Mrliou_MRL_classify_source(row), UNSIGNED_PENDING)

        particle = PersonaAdapter().to_unified(row)
        self.assertEqual(particle.source_provenance, UNSIGNED_PENDING)

        envelope = particle.to_mrl()
        # LAW-0：粒子的簽名確實是 MrLiouWord，一個字都不改
        self.assertEqual(envelope["origin_signature"], "MrLiouWord")
        # 但來源的出身沒有被抹掉，分類器也讀到了
        self.assertEqual(envelope["source_provenance"], UNSIGNED_PENDING)
        self.assertEqual(Mrliou_MRL_classify_source(envelope), UNSIGNED_PENDING)

    def test_signed_row_is_still_own_authority(self):
        for spelling in ("MrLiouWord", "MRL", "Mr.liou", "mrliou"):
            with self.subTest(spelling=spelling):
                row = {"id": "s-1", "origin": spelling}
                particle = PersonaAdapter().to_unified(row)
                self.assertEqual(particle.source_provenance, MRL_OWNED)
                self.assertEqual(
                    Mrliou_MRL_classify_source(particle.to_mrl()), MRL_OWNED
                )

    def test_declared_provenance_only_tightens(self):
        # 自己寫 mrl_owned 不得升格
        self.assertEqual(
            Mrliou_MRL_classify_source(
                {"id": "u", "source_provenance": MRL_OWNED}
            ),
            UNSIGNED_PENDING,
        )
        # 他方簽名 + 宣告自有 → 仍是他方
        self.assertEqual(
            Mrliou_MRL_classify_source(
                {"id": "u", "origin": "SomeOtherVendor",
                 "source_provenance": MRL_OWNED}
            ),
            FOREIGN_MARKED,
        )
        # 認不出來的宣告歸「待找回」，不指控第三方
        self.assertEqual(
            Mrliou_MRL_classify_source(
                {"id": "u", "origin": "MRL", "source_provenance": "typo"}
            ),
            UNSIGNED_PENDING,
        )
        # 空字串／空白視為沒有宣告，行為不變
        for blank in ("", "   "):
            self.assertEqual(
                Mrliou_MRL_classify_source(
                    {"id": "u", "origin": "MRL", "source_provenance": blank}
                ),
                MRL_OWNED,
            )

    def test_law2_roundtrip_is_unaffected(self):
        """多讀一欄不得破壞可逆往返：from_unified 回的是原列。"""
        for row in (
            {"id": "u-1", "name": "third party"},
            {"id": "s-1", "origin": "MRL"},
        ):
            with self.subTest(row=row):
                adapter = PersonaAdapter()
                original = deepcopy(row)
                self.assertTrue(adapter.roundtrip_check(row))
                self.assertEqual(row, original)  # 只讀不改


if __name__ == "__main__":
    unittest.main()
