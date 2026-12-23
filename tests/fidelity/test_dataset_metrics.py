"""Exercise dataset metrics independently of image decoding and storage."""

import unittest

from mvp.fidelity.dataset_metrics import summarize_metrics


def sample(number, assessment=None, *opinions, tags=None):
    return {
        "pair_id": f"{number:064x}", "kind": "synthetic", "split": "holdout",
        "assessments": {} if assessment is None else {"border": assessment},
        "reviews": [{"reviewer": index, "labels": {} if opinion is None else {"border": opinion}}
                    for index, opinion in enumerate(opinions, 1)],
        "tags": tags or {},
    }


def summarize(*cases):
    return summarize_metrics(cases, kind="synthetic", split="holdout")


class DatasetMetricsTests(unittest.TestCase):
    def test_selective_confusion_and_denominators(self):
        report = summarize(
            sample(1, "reject", "changed", "changed"), sample(2, "reject", "same", "same"),
            sample(3, "pass", "changed", "changed"), sample(4, "pass", "same", "same"),
            sample(5, "warning", "changed", "changed"), sample(6, "abstain", "same", "same"),
            sample(7, None, "changed", "changed"), sample(8, "pass"),
        )
        border = report["categories"]["border"]
        self.assertEqual(border["confusion"], {"tp": 1, "fp": 1, "fn": 1, "tn": 1, "total": 4})
        self.assertEqual(border["predictions"], {"pass": 3, "reject": 2, "warning": 1, "abstain": 1, "unavailable": 1})
        expected = {"precision": (1, 2), "recall": (1, 2), "f1": (2, 4), "comparison_coverage": (4, 8),
                    "human_coverage": (7, 8), "labelled_firm_coverage": (4, 7), "positive_detection_rate": (1, 4),
                    "warning_rate": (1, 8), "abstention_rate": (1, 8), "prediction_coverage": (7, 8),
                    "firm_coverage": (5, 8), "reviewer_disagreement": (0, 7)}
        for metric, (numerator, denominator) in expected.items():
            with self.subTest(metric=metric):
                actual = border["metrics"][metric]
                self.assertEqual(actual, {"numerator": numerator, "denominator": denominator,
                                          "value": numerator / denominator, "reason": None})
        self.assertEqual(report["cases"][-1]["categories"]["border"]["comparison"], "not_compared")

    def test_disagreement_partial_opinions_and_unassessable_are_not_truthed(self):
        report = summarize(
            sample(1, "reject", "changed", "same", "unassessable"),
            sample(2, "pass", "same", "same", None),
            sample(3, "pass", "same", "same", "unassessable"),
            sample(4, "pass", "same"), sample(5, "reject", "changed", "changed", "changed"),
        )
        border = report["categories"]["border"]
        self.assertEqual(border["human"], {"changed": 1, "same": 0, "disagreement": 1,
                                          "insufficient_reviewers": 1, "unassessable": 1, "missing_labels": 1})
        self.assertEqual(border["confusion"]["total"], 1)
        self.assertEqual(border["metrics"]["reviewer_disagreement"], {"numerator": 1, "denominator": 4,
                                                                      "value": 0.25, "reason": None})

    def test_undefined_metrics_remain_distinct_from_zero(self):
        empty = summarize()["categories"]["border"]["metrics"]
        for metric, ratio in empty.items():
            with self.subTest(metric=metric):
                self.assertEqual(ratio["denominator"], 0)
                self.assertIsNone(ratio["value"])
                self.assertTrue(ratio["reason"])
        only_clean = summarize(sample(1, "pass", "same", "same"))["categories"]["border"]["metrics"]
        self.assertIsNone(only_clean["f1"]["value"])
        self.assertEqual(only_clean["warning_rate"]["value"], 0)
        all_missed = summarize(sample(1, "pass", "changed", "changed"))["categories"]["border"]["metrics"]
        self.assertIsNone(all_missed["precision"]["value"])
        self.assertEqual(all_missed["recall"]["value"], 0)
        self.assertEqual(all_missed["f1"]["value"], 0)

    def test_metrics_are_per_category_and_exclude_reviewer_identity(self):
        case = sample(1, "reject", "changed", "changed", tags={"border_style": "asymmetric"})
        case["assessments"]["colour"] = "pass"
        for review, reviewer in zip(case["reviews"], (712, 734)):
            review["reviewer"] = reviewer
            review["labels"]["colour"] = "same"
        report = summarize(case)
        result = report["cases"][0]
        self.assertEqual(result["tags"], {"border_style": "asymmetric"})
        self.assertEqual(result["categories"]["border"]["comparison"], "tp")
        self.assertEqual(result["categories"]["colour"]["comparison"], "tn")
        self.assertEqual(result["categories"]["colour"]["assessable_reviewers"], 2)
        self.assertNotIn("712", str(report))
        self.assertNotIn("734", str(report))

    def test_mixed_populations_and_duplicate_pair_identity_raise(self):
        for mixed in (sample(2) | {"kind": "real"}, sample(2) | {"split": "calibration"}, sample(1)):
            with self.subTest(mixed=mixed), self.assertRaises(ValueError):
                summarize(sample(1), mixed)

    def test_malformed_values_and_duplicate_reviewers_raise(self):
        value = sample(1, "pass", "same", "same")
        invalid = (
            value | {"pair_id": "human name"}, value | {"assessments": {"border": "ok"}},
            value | {"assessments": {"face": "pass"}}, value | {"reviews": [{"reviewer": True, "labels": {}}]},
            value | {"reviews": [{"reviewer": 1, "labels": {"border": "pass"}}]},
            value | {"reviews": [value["reviews"][0]] * 2}, value | {"tags": {"border_style": "private text"}},
        )
        for case in invalid:
            with self.subTest(case=case), self.assertRaises(ValueError):
                summarize(case)
