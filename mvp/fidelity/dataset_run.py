"""Orchestrate local dataset evaluation without feeding human labels to the evaluator."""

from hashlib import sha256
import json

from .dataset import _manifest_path, inspect_entry, load_entry, read_dataset
from .dataset_analysis import _safe_box, analyze_failures
from .dataset_metrics import CATEGORIES, _category_summary, summarize_metrics
from .dataset_reviews import load_reviews
from .evaluator import _MESSAGES
from .workflow import REGIONS, evaluate_pair, load_geometry, local_path, read_json, write_json


def review_directory(manifest_path):
    path = local_path(manifest_path)
    return path.with_name(path.name + ".reviews")


def _case_id(entry):
    return entry["pair_id"] or sha256(f"unregistered-entry-v1:{entry['id']}".encode("ascii")).hexdigest()


def _review_labels(archive, pair_id):
    return [{"reviewer": record["review"]["reviewer"],
             "labels": {name: "unassessable" if opinion["confidence"] == "low" else opinion["label"]
                        for name, opinion in record["opinions"].items()}}
            for record in load_reviews(archive, pair_id) if record["opinions"]]


def evaluate_dataset(manifest_path, split, *, expected_revision=None):
    for _completed, report in evaluation_steps(manifest_path, split, expected_revision=expected_revision):
        if report is not None:
            return report


def evaluation_steps(manifest_path, split, *, expected_revision=None):
    """Yield between cases so GUI callers can keep their Tk event loop responsive."""
    manifest = read_dataset(manifest_path)
    if split not in ("calibration", "holdout"):
        raise ValueError("Select the calibration or holdout split.")
    if expected_revision is not None and manifest["revision"] != expected_revision:
        raise ValueError("The dataset changed. Reopen it before evaluating.")

    kind = manifest["kind"]
    archive = review_directory(manifest_path)
    details = {}
    cases = []
    for entry in manifest["entries"]:
        if entry["split"] != split:
            continue
        case_id = _case_id(entry)
        status = inspect_entry(entry, kind)["status"]
        row = {"entry_id": entry["id"], "input_status": status, "evaluation_status": "unavailable",
               "review_status": "unavailable", "findings": []}
        case = {"pair_id": case_id, "kind": kind, "split": split, "tags": entry["tags"],
                "assessments": {}, "reviews": []}
        if status == "ready":
            _evaluate_ready(entry, kind, archive, case, row)
        details[case_id] = row
        cases.append(case)
        yield len(cases), None

    metrics = summarize_metrics(cases, kind=kind, split=split)
    published_cases = [{**case, **details[case["pair_id"]]} for case in metrics["cases"]]
    yield len(cases), {**metrics, "version": 1, "dataset_name": manifest["name"],
                       "manifest_revision": manifest["revision"], "cases": published_cases}


def _evaluate_ready(entry, kind, archive, case, row):
    try:
        pair = load_entry(entry, kind)
    except (OSError, ValueError):
        row["input_status"] = "recheck_required"
        return

    try:
        geometry_path = entry.get("geometry")
        geometry = load_geometry(geometry_path, pair.pair_id) if geometry_path else ()
        # Only verified image bytes and geometry reach the evaluator.
        result = evaluate_pair(pair, geometry)
        case["assessments"] = {category["name"]: category["assessment"] for category in result["categories"]}
        row["findings"] = [{"category": finding["category"], "code": finding["code"], "region": finding["region"],
                            "severity": finding["severity"], "reference_box": finding["reference_box"],
                            "generated_box": finding["generated_box"]} for finding in result["findings"]]
        row["evaluation_status"] = "evaluated" if geometry_path else "geometry_missing"
    except (OSError, ValueError):
        row["evaluation_status"] = "geometry_invalid"

    try:
        case["reviews"] = _review_labels(archive, pair.pair_id)
        row["review_status"] = "loaded" if case["reviews"] else "pending"
    except (OSError, ValueError):
        row["review_status"] = "invalid"


def open_dataset_report(path):
    report = read_json(path, limit=16 * 1024 * 1024)
    if (type(report) is not dict or type(report.get("version")) is not int or report["version"] != 1
            or report.get("kind") not in ("real", "synthetic") or report.get("split") not in ("calibration", "holdout")
            or type(report.get("dataset_name")) is not str or not 1 <= len(report["dataset_name"]) <= 100
            or type(report.get("manifest_revision")) is not int or report["manifest_revision"] < 1
            or type(report.get("pair_count")) is not int or type(report.get("categories")) is not dict
            or type(report.get("cases")) is not list or len(report["cases"]) != report["pair_count"]):
        raise ValueError("Select a valid version 1 dataset report.")
    if set(report) != {"version", "kind", "split", "pair_count", "dataset_name", "manifest_revision", "categories", "cases"}:
        raise ValueError("Unexpected fields in the dataset report.")
    analyze_failures(report)
    case_fields = {"pair_id", "entry_id", "tags", "categories", "input_status", "review_status", "evaluation_status", "findings"}
    evidence_fields = {"assessment", "human_label", "human_status", "submitted_reviewers", "assessable_reviewers", "comparison"}
    for case in report["cases"]:
        if (set(case) != case_fields or type(case["findings"]) is not list
                or case["input_status"] not in ("ready", "missing", "invalid", "changed", "consent_pending",
                                                "provenance_pending", "unregistered", "recheck_required")
                or case["evaluation_status"] not in ("unavailable", "evaluated", "geometry_missing", "geometry_invalid")
                or case["review_status"] not in ("unavailable", "loaded", "pending", "invalid")):
            raise ValueError("Unexpected fields in a dataset case.")
        for item in case["findings"]:
            if (type(item) is not dict
                    or set(item) != {"category", "code", "region", "severity", "reference_box", "generated_box"}
                    or item["category"] not in CATEGORIES or type(item["code"]) is not str or item["code"] not in _MESSAGES
                    or item["region"] not in REGIONS or item["severity"] not in ("warning", "reject")
                    or any(item[key] is not None and _safe_box(item[key]) is None for key in ("reference_box", "generated_box"))):
                raise ValueError("Invalid finding in the saved report.")
        for row in case["categories"].values():
            if set(row) != evidence_fields:
                raise ValueError("Invalid fields in the saved category evidence.")
            total, assessable = row["submitted_reviewers"], row["assessable_reviewers"]
            if (type(total) is not int or type(assessable) is not int or not 0 <= assessable <= total <= 12
                    or (row["human_label"] is not None and (assessable != total or assessable < 2))
                    or (row["human_status"] == "disagreement" and assessable < 2)):
                raise ValueError("The saved reviewer evidence is inconsistent.")
    expected = {category: _category_summary([case["categories"][category] for case in report["cases"]])
                for category in CATEGORIES}
    if json.dumps(report["categories"], sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Saved metrics do not match the case evidence.")
    return report


def export_dataset_report(path, report):
    write_json(_manifest_path(path), report)
