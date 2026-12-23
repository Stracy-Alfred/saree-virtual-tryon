"""Exploratory fidelity metrics from independent category opinions and evaluator outputs."""

from collections import Counter
from collections.abc import Sequence
import re


CATEGORIES = ("border", "motif", "colour", "texture", "pallu_pleat")
_ASSESSMENTS = ("pass", "reject", "warning", "abstain")
_OPINIONS = ("changed", "same", "unassessable")
_FIRM_LABELS = _OPINIONS[:2]
_HUMAN_STATES = (*_FIRM_LABELS, "disagreement", "insufficient_reviewers", "unassessable", "missing_labels")
_CONFUSION = {(label, assessment): cell for label, assessment, cell in (
    ("changed", "reject", "tp"), ("same", "reject", "fp"),
    ("changed", "pass", "fn"), ("same", "pass", "tn"),
)}
_CASE_FIELDS = {"pair_id", "kind", "split", "assessments", "reviews"}
_PAIR_ID = re.compile(r"[a-f0-9]{64}")
_TAG_CHOICES = {
    "border_style": ("unknown", "borderless", "single", "symmetric", "asymmetric"),
    "motif_complexity": ("unknown", "plain", "simple", "intricate"),
    "pallu_visibility": ("unknown", "visible", "partial", "occluded"),
    "pleat_visibility": ("unknown", "visible", "partial", "occluded"),
    "lighting": ("unknown", "even", "shadow", "mixed"),
    "alignment": ("unknown", "registered", "ambiguous"),
}


def _validate_vocab(values, vocabulary):
    if (type(values) is not dict or any(key not in vocabulary or type(value) is not str or value not in vocabulary[key]
                                       for key, value in values.items())):
        raise ValueError("Supply only known categories or tags and supported values.")


def _case_summary(case, *, kind, split):
    if type(case) is not dict or not _CASE_FIELDS <= case.keys() <= _CASE_FIELDS | {"tags"}:
        raise ValueError("Each case requires a pair identifier, population, assessments and independent reviews.")
    if type(case["pair_id"]) is not str or _PAIR_ID.fullmatch(case["pair_id"]) is None:
        raise ValueError("Use a valid content pair identifier.")
    if case["kind"] != kind or case["split"] != split:
        raise ValueError("Compute a report for one dataset kind and one split at a time.")
    assessments, reviews, tags = case["assessments"], case["reviews"], case.get("tags", {})
    _validate_vocab(assessments, dict.fromkeys(CATEGORIES, _ASSESSMENTS))
    _validate_vocab(tags, _TAG_CHOICES)
    if type(reviews) not in (tuple, list) or len(reviews) > 12:
        raise ValueError("Supply a bounded list of independent reviewer records.")
    reviewers = {}
    for review in reviews:
        if type(review) is not dict or review.keys() != {"reviewer", "labels"}:
            raise ValueError("Each review needs only a pseudonymous reviewer and category opinions.")
        reviewer = review["reviewer"]
        if type(reviewer) is not int or not 1 <= reviewer <= 999 or reviewer in reviewers:
            raise ValueError("Use distinct pseudonymous reviewer numbers from 1 to 999.")
        _validate_vocab(review["labels"], dict.fromkeys(CATEGORIES, _OPINIONS))
        reviewers[reviewer] = review["labels"]

    rows = {}
    for category in CATEGORIES:
        assessment = assessments.get(category, "unavailable")
        opinions = [review.get(category) for review in reviewers.values()]
        firm = [opinion for opinion in opinions if opinion in _FIRM_LABELS]
        # Disagreement is observable even if another reviewer could not judge the case.
        if len(set(firm)) > 1:
            human_state = "disagreement"
        elif len(opinions) < 2:
            human_state = "insufficient_reviewers"
        elif "unassessable" in opinions:
            human_state = "unassessable"
        elif None in opinions:
            human_state = "missing_labels"
        else:
            human_state = firm[0]
        human_label = human_state if human_state in _FIRM_LABELS else None
        rows[category] = {
            "assessment": assessment, "human_label": human_label, "human_status": human_state,
            "submitted_reviewers": len(opinions), "assessable_reviewers": len(firm),
            "comparison": _CONFUSION.get((human_label, assessment), "not_compared"),
        }
    return {"pair_id": case["pair_id"], "tags": dict(tags), "categories": rows}


def _ratio(numerator, denominator, unavailable):
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None,
            "reason": None if denominator else unavailable}


def _category_summary(rows):
    total = len(rows)
    predictions = Counter(row["assessment"] for row in rows)
    humans = Counter(row["human_status"] for row in rows)
    comparisons = Counter(row["comparison"] for row in rows)
    tp, fp, fn, tn = (comparisons[cell] for cell in ("tp", "fp", "fn", "tn"))
    compared = tp + fp + fn + tn
    labelled = humans["changed"] + humans["same"]
    multiple_opinions = sum(row["assessable_reviewers"] >= 2 for row in rows)
    no_pairs = "No cases in this dataset split."
    ratios = {
        "precision": _ratio(tp, tp + fp, "No firm reject with a consensus human label."),
        "recall": _ratio(tp, tp + fn, "No human-confirmed change has a firm evaluator assessment."),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn, "No positive human labels or predictions among firm comparisons."),
        "warning_rate": _ratio(predictions["warning"], total, no_pairs),
        "abstention_rate": _ratio(predictions["abstain"], total, no_pairs),
        "prediction_coverage": _ratio(total - predictions["unavailable"], total, no_pairs),
        "firm_coverage": _ratio(predictions["pass"] + predictions["reject"], total, no_pairs),
        "human_coverage": _ratio(labelled, total, no_pairs),
        "comparison_coverage": _ratio(compared, total, no_pairs),
        "labelled_firm_coverage": _ratio(compared, labelled, "No cases with a consensus human label."),
        "positive_detection_rate": _ratio(tp, humans["changed"], "No changes with a consensus human label."),
        "reviewer_disagreement": _ratio(humans["disagreement"], multiple_opinions,
                                       "No cases with two or more assessable human opinions."),
    }
    return {
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "total": compared},
        "predictions": {value: predictions[value] for value in (*_ASSESSMENTS, "unavailable")},
        "human": {value: humans[value] for value in _HUMAN_STATES},
        "metrics": ratios,
    }


def summarize_metrics(cases: Sequence[dict], *, kind: str, split: str) -> dict:
    """Summarize a single kind and split without counting uncertainty as agreement.

    Confusion counts and precision, recall and F1 use consensus labels with firm
    evaluator decisions only. Positive detection rate includes all agreed changes
    in its denominator, including warnings, abstentions and missing predictions.
    The disagreement denominator includes cases with at least two assessable
    opinions, even if other reviewers could not rate the category. No reviewer
    IDs, notes, image paths or metadata beyond the controlled tags are exported.
    """
    if (kind not in ("synthetic", "real") or split not in ("calibration", "holdout")
            or type(cases) not in (list, tuple)):
        raise ValueError("Supply a sequence of cases for a known dataset kind and split.")
    evidence = []
    seen = set()
    for case in cases:
        item = _case_summary(case, kind=kind, split=split)
        if item["pair_id"] in seen:
            raise ValueError("A pair can appear only once in a metrics report.")
        seen.add(item["pair_id"])
        evidence.append(item)
    categories = {name: _category_summary([case["categories"][name] for case in evidence]) for name in CATEGORIES}
    return {"version": 1, "kind": kind, "split": split, "pair_count": len(evidence),
            "categories": categories, "cases": evidence}
