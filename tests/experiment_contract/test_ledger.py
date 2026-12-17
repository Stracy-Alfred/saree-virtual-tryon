"""H06/H08/H09/H11/H12 observable synthetic accounting and admission."""

import unittest

from experiments.harness.ledger import Ledger, Limits, Usage, safe_log_record


class LedgerTests(unittest.TestCase):
    def test_terminal_failures_remain_in_denominator_and_cannot_be_retried(self):
        ids = ("P1-P01-G01-S1-101-correct", "P1-P01-G01-S1-202-correct",
               "P1-P02-G02-S1-101-correct")
        ledger = Ledger(ids)
        ledger.finish(ids[0], "complete")
        ledger.finish(ids[1], "timeout")
        self.assertEqual(ledger.report(), {
            "simulated": True, "planned": 3, "attempted": 2,
            "statuses": {"blocked": 0, "cancelled": 0, "complete": 1,
                         "failed": 0, "not_run": 0, "pending": 1, "timeout": 1},
            "incomplete": True, "decision": "NOT_ASSESSED", "ai_result": "NOT_MEASURED",
        })
        with self.assertRaises(ValueError):
            ledger.finish(ids[1], "complete")
        with self.assertRaises(ValueError):
            ledger.finish("P1-P09-G09-S1-101-correct", "complete")
        with self.assertRaises(ValueError):
            ledger.finish(ids[2], "retry")

    def test_resource_admission_fails_closed_at_exact_limits(self):
        limits = Limits(seconds=10, cost_cents=20, bytes=100, jobs=2)
        ledger = Ledger(("P1-P01-G01-S1-101-correct", "P1-P01-G01-S1-202-correct"))
        ledger.reserve(Usage(seconds=9, cost_cents=10, bytes=99, jobs=1), limits)
        for usage in (Usage(seconds=10, cost_cents=0, bytes=0, jobs=1),
                      Usage(seconds=0, cost_cents=20, bytes=0, jobs=1),
                      Usage(seconds=0, cost_cents=0, bytes=100, jobs=1),
                      Usage(seconds=0, cost_cents=0, bytes=0, jobs=2)):
            with self.subTest(usage=usage), self.assertRaises(ValueError):
                ledger.reserve(usage, limits)
        with self.assertRaises(ValueError):
            ledger.reserve(Usage(seconds=None, cost_cents=1, bytes=1, jobs=1), limits)

    def test_reservations_accumulate_before_admitting_next_job(self):
        ledger = Ledger(("P1-P01-G01-S1-101-correct", "P1-P01-G01-S1-202-correct",
                         "P1-P02-G02-S1-101-correct"))
        limits = Limits(seconds=10, cost_cents=20, bytes=100, jobs=3)
        ledger.reserve(Usage(4, 5, 20, 1), limits)
        ledger.reserve(Usage(4, 5, 20, 1), limits)
        self.assertEqual(ledger.reserved, Usage(8, 10, 40, 2))
        with self.assertRaises(ValueError):
            ledger.reserve(Usage(3, 1, 1, 1), limits)
        self.assertEqual(ledger.reserved, Usage(8, 10, 40, 2))

    def test_failure_blocks_dependent_expansion_until_reverified(self):
        ledger = Ledger(("P1-P01-G01-S1-101-correct", "P1-P01-G01-S1-202-correct"))
        ledger.fail_step("FAIL01", "WRITE_FAILED")
        with self.assertRaises(ValueError):
            ledger.reserve(Usage(1, 1, 1, 1), Limits(5, 5, 5, 2))
        ledger.resolve_failure("FAIL01", "VERIFIED_RECHECK")
        ledger.reserve(Usage(1, 1, 1, 1), Limits(5, 5, 5, 2))

    def test_withdrawal_cancels_started_dependent_jobs_not_unrelated_work(self):
        j1, j2, j3 = ("P1-P01-G01-S1-101-correct", "P1-P01-G01-S1-202-correct",
                      "P1-P02-G02-S1-101-correct")
        ledger = Ledger((j1, j2, j3), job_subjects={j1: ("P01",), j2: ("P02",), j3: ("P01",)})
        ledger.start(j1)
        ledger.start(j2)
        self.assertEqual(ledger.revoke_subject("P01"), (j1,))
        self.assertEqual(ledger.status(j1), "cancelled")
        self.assertEqual(ledger.status(j2), "running")
        with self.assertRaises(ValueError):
            ledger.start(j3)
        with self.assertRaises(ValueError):
            ledger.finish(j1, "complete")

    def test_report_contains_only_opaque_ids_and_is_deterministic(self):
        ledger = Ledger(("P1-P01-G01-S1-101-correct",))
        ledger.finish("P1-P01-G01-S1-101-correct", "blocked")
        first = ledger.report()
        self.assertEqual(first, ledger.report())
        self.assertTrue(first["simulated"])
        self.assertEqual(first["decision"], "NOT_ASSESSED")
        self.assertEqual(first["ai_result"], "NOT_MEASURED")
        self.assertNotIn("Alice", repr(first))
        with self.assertRaises(ValueError):
            Ledger(("P1-person-Alice-G01-S1-101-correct",))

    def test_log_boundary_rejects_injected_payload_fields_without_echoing(self):
        marker = "SYNTHETIC_PRIVATE_MARKER"
        self.assertEqual(safe_log_record("P1-P01-G01-S1-101-correct", "complete"),
                         {"job_id": "P1-P01-G01-S1-101-correct", "status": "complete", "simulated": True})
        with self.assertRaises(ValueError) as raised:
            safe_log_record("P1-P01-G01-S1-101-correct", marker)
        self.assertNotIn(marker, str(raised.exception))


if __name__ == "__main__":
    unittest.main()
