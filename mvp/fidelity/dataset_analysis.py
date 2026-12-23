"""Descriptive subgroup results and a local failure-case index."""

from collections import Counter, defaultdict
from fractions import Fraction
import re

from .dataset import TAG_CHOICES
from .dataset_metrics import CATEGORIES
from .evaluator import _MESSAGES


_PAIR_ID = re.compile(r"[a-f0-9]{64}")
_ENTRY_ID = re.compile(r"[a-f0-9]{32}")
_ASSESSMENTS = {"pass", "reject", "warning", "abstain", "unavailable"}
_HUMAN_STATES = {"changed", "same", "disagreement", "insufficient_reviewers", "unassessable", "missing_labels"}
_COMPARISONS = {
    ("changed", "reject"): "tp",
    ("same", "reject"): "fp",
    ("changed", "pass"): "fn",
    ("same", "pass"): "tn",
}
_COUNTS = ("tp", "fp", "fn", "tn", "warning", "abstain", "blocked", "disagreement", "unlabelled")
_REGIONS = {"edge_a", "edge_b", "body", "pallu", "pleat"}
_BLOCKED_INPUT = {"missing", "invalid", "changed", "consent_pending", "provenance_pending",
                  "unregistered", "recheck_required"}


def _id_matches(value, pattern):
    return type(value) is str and pattern.fullmatch(value) is not None


def _validate_subgroup_case(case):
    if (type(case) is not dict or not _id_matches(case.get("pair_id"), _PAIR_ID)
            or not _id_matches(case.get("entry_id"), _ENTRY_ID)):
        raise ValueError("Each analysis case needs valid pair and local entry identifiers.")
    tags, categories = case.get("tags"), case.get("categories")
    if (type(tags) is not dict or any(key not in TAG_CHOICES or value not in TAG_CHOICES[key]
                                      for key, value in tags.items())):
        raise ValueError("Use only controlled subgroup tags in analysis cases.")
    if type(categories) is not dict or set(categories) != set(CATEGORIES):
        raise ValueError("Each case needs a result for every evaluation category.")
    for evidence in categories.values():
        if type(evidence) is not dict:
            raise ValueError("Supply category evidence before analyzing it.")
        assessment, state = evidence.get("assessment"), evidence.get("human_status")
        label, comparison = evidence.get("human_label"), evidence.get("comparison")
        if (type(assessment) is not str or assessment not in _ASSESSMENTS
                or type(state) is not str or state not in _HUMAN_STATES):
            raise ValueError("Use only supported evaluator outcomes and human-label states.")
        expected_label = state if state in ("changed", "same") else None
        expected_comparison = _COMPARISONS.get((expected_label, assessment), "not_compared")
        if label != expected_label or comparison != expected_comparison:
            raise ValueError("The analysis case has an inconsistent human label or comparison.")


def _group_keys(category, tags):
    yield ("category", category, category)
    for dimension in TAG_CHOICES:
        yield (dimension, tags.get(dimension, "unknown"), category)
    style = tags.get("border_style", "unknown")
    presence = "bordered" if style in ("single", "symmetric", "asymmetric") else style
    yield ("border_presence", presence, category)


def _decisions(row):
    assessment, state, comparison = row["assessment"], row["human_status"], row["comparison"]
    keys = []
    if comparison != "not_compared":
        keys.append(comparison)
    if assessment in ("warning", "abstain"):
        keys.append(assessment)
    if assessment == "unavailable":
        keys.append("blocked")
    if state == "disagreement":
        keys.append("disagreement")
    elif row["human_label"] is None:
        keys.append("unlabelled")
    return keys


def _safe_box(value):
    if value is None:
        return None
    if (type(value) not in (list, tuple) or len(value) != 4
            or any(type(item) is not int or not 0 <= item <= 4096 for item in value)
            or value[0] >= value[2] or value[1] >= value[3]):
        return None
    return list(value)


def _findings(case, category):
    findings = case.get("findings")
    if type(findings) is not list:
        return []
    selected = []
    for entry in findings:
        if type(entry) is not dict or entry.get("category") != category:
            continue
        code, region, severity = entry.get("code"), entry.get("region"), entry.get("severity")
        if (type(code) is not str or code not in _MESSAGES or type(region) is not str or region not in _REGIONS
                or severity not in ("warning", "reject")):
            continue
        selected.append({"code": code, "region": region, "severity": severity,
                         "reference_box": _safe_box(entry.get("reference_box")),
                         "generated_box": _safe_box(entry.get("generated_box"))})
    return selected


def _gallery_row(case, category, evidence, decisions):
    display = {"fp": "false_positive", "fn": "false_negative"}
    reasons = [display.get(item, item) for item in decisions if item not in ("tp", "tn")]
    if not reasons:
        return None
    primary = reasons[0]
    if "blocked" in reasons:
        status = case.get("input_status")
        if type(status) is str and status in _BLOCKED_INPUT:
            reasons.append(status)
        if case.get("evaluation_status") == "geometry_invalid":
            reasons.append("geometry_invalid")
    if "unlabelled" in reasons:
        reasons.append(evidence["human_status"])
    if case.get("review_status") == "invalid":
        reasons.append("review_invalid")
    findings = _findings(case, category)
    reasons.extend(finding["code"] for finding in findings)
    return {"entry_id": case["entry_id"], "pair_id": case["pair_id"], "category": category,
            "decision": primary, "reasons": list(dict.fromkeys(reasons)), "findings": findings}


def _group_row(key, total, observed, min_pairs):
    dimension, value, category = key
    compared = sum(observed[name] for name in ("tp", "fp", "fn", "tn"))
    errors = observed["fp"] + observed["fn"]
    eligible = compared >= min_pairs
    return {
        "dimension": dimension, "value": value, "category": category,
        "pair_count": total, "compared_pairs": compared,
        "counts": {name: observed[name] for name in _COUNTS},
        "error_rate": {
            "numerator": errors, "denominator": compared,
            "value": errors / compared if eligible else None,
            "reason": None if eligible else "insufficient_firm_pairs",
        },
        "rank": None,
    }


def _rank_groups(groups):
    comparable_sets = defaultdict(list)
    for group in groups:
        dimension = group["dimension"]
        if group["value"] != "unknown" and group["error_rate"]["value"] is not None:
            scope = (dimension, None if dimension == "category" else group["category"])
            comparable_sets[scope].append(group)
    for comparable in comparable_sets.values():
        if len(comparable) < 2:
            continue
        by_rate = defaultdict(list)
        for group in comparable:
            rate = group["error_rate"]
            by_rate[Fraction(rate["numerator"], rate["denominator"])].append(group)
        for rank, rate in enumerate(sorted(by_rate, reverse=True), 1):
            for group in by_rate[rate]:
                group["rank"] = rank


def analyze_failures(report, *, min_pairs=5):
    """Describe a single dataset split and return a path-free gallery.

    Ranks use error rates among distinct, firm evaluator/human comparisons.
    Coverage counts include the full group. Uncertainty and label counts can
    overlap. Unknown subgroups and small groups never receive ranks.
    """
    if type(min_pairs) is not int or min_pairs < 2:
        raise ValueError("Set the minimum number of distinct pairs to at least two.")
    if (type(report) is not dict or report.get("kind") not in ("synthetic", "real")
            or report.get("split") not in ("calibration", "holdout")
            or type(report.get("cases")) is not list or type(report.get("pair_count")) is not int
            or report["pair_count"] != len(report["cases"])):
        raise ValueError("Analyze a single valid dataset kind and split.")

    # Give empty categories a denominator of zero, so absence is explicit.
    totals = Counter({("category", name, name): 0 for name in CATEGORIES})
    observations = defaultdict(Counter)
    gallery = []
    pair_ids, entry_ids = set(), set()
    for case in report["cases"]:
        _validate_subgroup_case(case)
        pair_id, entry_id = case["pair_id"], case["entry_id"]
        if pair_id in pair_ids or entry_id in entry_ids:
            raise ValueError("Each distinct dataset pair and entry can contribute only once.")
        pair_ids.add(pair_id)
        entry_ids.add(entry_id)
        for category, evidence in case["categories"].items():
            decisions = _decisions(evidence)
            for key in _group_keys(category, case["tags"]):
                totals[key] += 1
                observations[key].update(decisions)
            item = _gallery_row(case, category, evidence, decisions)
            if item:
                gallery.append(item)

    groups = [_group_row(key, count, observations[key], min_pairs) for key, count in totals.items()]
    _rank_groups(groups)
    return {"kind": report["kind"], "split": report["split"], "min_pairs": min_pairs,
            "groups": groups, "gallery": gallery}
