"""Regression cases for privacy-safe, uncertainty-aware subgroup analysis."""

import json
import unittest

from mvp.fidelity.dataset_analysis import analyze_failures
from mvp.fidelity.dataset_metrics import CATEGORIES, summarize_metrics


def _case(index, *, assessment="reject", labels=("same", "same"), **tags):
    return {
        "pair_id": f"{index:064x}", "kind": "synthetic", "split": "holdout",
        "assessments": {name: assessment for name in CATEGORIES} if assessment else {},
        "reviews": [{"reviewer": reviewer,
                     "labels": {name: label for name in CATEGORIES} if label else {}}
                    for reviewer, label in enumerate(labels, 1)],
        "tags": tags,
    }


def _report(cases):
    report = summarize_metrics(cases, kind="synthetic", split="holdout")
    for index, case in enumerate(report["cases"], 1):
        case.update(entry_id=f"{index:032x}", findings=[])
    return report


def _group(result, dimension, value, category):
    return next(item for item in result["groups"]
                if (item["dimension"], item["value"], item["category"]) == (dimension, value, category))


class DatasetAnalysisTests(unittest.TestCase):
    def test_unlabelled_and_uncertain_pairs_are_kept_out_of_error_denominator(self):
        report = _report([
            _case(1, assessment="reject", labels=("same", "same"), lighting="shadow"),
            _case(2, assessment="pass", labels=("changed", "changed"), lighting="shadow"),
            _case(3, assessment="abstain", labels=("changed", "changed"), lighting="shadow"),
            _case(4, assessment="warning", labels=(), lighting="shadow"),
            _case(5, assessment=None, labels=(), lighting="shadow"),
            _case(6, assessment="pass", labels=("same", "changed"), lighting="shadow"),
        ])
        report["cases"][4].update(input_status="missing", evaluation_status="unavailable")
        result = analyze_failures(report)
        border = _group(result, "lighting", "shadow", "border")
        self.assertEqual((border["pair_count"], border["compared_pairs"]), (6, 2))
        self.assertEqual(border["error_rate"], {
            "numerator": 2, "denominator": 2, "value": None, "reason": "insufficient_firm_pairs",
        })
        self.assertIsNone(border["rank"])
        self.assertEqual(border["counts"], {
            "tp": 0, "fp": 1, "fn": 1, "tn": 0, "warning": 1, "abstain": 1, "blocked": 1,
            "disagreement": 1, "unlabelled": 2,
        })
        gallery = [item for item in result["gallery"] if item["category"] == "border"]
        self.assertEqual([item["decision"] for item in gallery], [
            "false_positive", "false_negative", "abstain", "warning", "blocked", "disagreement",
        ])
        self.assertIn("missing", gallery[4]["reasons"])

    def test_ranking_compares_only_eligible_groups_in_the_same_scope(self):
        cases = [_case(index, border_style="borderless") for index in range(1, 6)]
        cases += [_case(index, assessment="pass", border_style="asymmetric") for index in range(6, 11)]
        cases += [_case(11, border_style="single")]
        cases += [_case(index) for index in range(12, 17)]
        result = analyze_failures(_report(cases))
        borderless = _group(result, "border_style", "borderless", "border")
        asymmetric = _group(result, "border_style", "asymmetric", "border")
        single = _group(result, "border_style", "single", "border")
        unknown = _group(result, "border_style", "unknown", "border")
        bordered = _group(result, "border_presence", "bordered", "border")
        self.assertEqual((borderless["rank"], borderless["error_rate"]["value"]), (1, 1.0))
        self.assertEqual((asymmetric["rank"], asymmetric["error_rate"]["value"]), (2, 0.0))
        self.assertIsNone(single["rank"])
        self.assertIsNone(unknown["rank"])
        self.assertIsNone(_group(result, "lighting", "unknown", "border")["rank"])
        self.assertEqual((bordered["error_rate"]["numerator"], bordered["error_rate"]["denominator"]), (1, 6))

    def test_gallery_exports_only_allowlisted_finding_evidence(self):
        report = _report([_case(1)])
        report["cases"][0]["findings"] = [
            {"category": "border", "code": "border_added", "region": "edge_a", "severity": "reject",
             "reference_box": [0, 1, 25, 26], "generated_box": [0, 1, 25, 8193],
             "path": "private-record", "reviewer": "restricted-person"},
            {"category": "border", "code": "private-record", "region": "edge_a", "severity": "reject"},
        ]
        result = analyze_failures(report)
        border = next(item for item in result["gallery"] if item["category"] == "border")
        self.assertEqual(border["findings"], [{
            "code": "border_added", "region": "edge_a", "severity": "reject",
            "reference_box": [0, 1, 25, 26], "generated_box": None,
        }])
        self.assertIn("border_added", border["reasons"])
        serialized = json.dumps(result)
        self.assertNotIn("private-record", serialized)
        self.assertNotIn("restricted-person", serialized)
        self.assertNotIn("reviewer", serialized)

    def test_duplicate_pair_or_relabelled_comparison_fails(self):
        report = _report([_case(1), _case(2)])
        report["cases"][1]["pair_id"] = report["cases"][0]["pair_id"]
        with self.assertRaisesRegex(ValueError, "contribute only once"):
            analyze_failures(report)
        report = _report([_case(1)])
        report["cases"][0]["categories"]["border"]["comparison"] = "tp"
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            analyze_failures(report)

    def test_empty_category_denominators_and_invalid_minimum(self):
        result = analyze_failures(_report([]))
        self.assertEqual(len(result["groups"]), len(CATEGORIES))
        self.assertEqual(result["gallery"], [])
        border = _group(result, "category", "border", "border")
        self.assertEqual(border["error_rate"]["denominator"], 0)
        self.assertIsNone(border["error_rate"]["value"])
        with self.assertRaisesRegex(ValueError, "at least two"):
            analyze_failures(_report([]), min_pairs=True)
