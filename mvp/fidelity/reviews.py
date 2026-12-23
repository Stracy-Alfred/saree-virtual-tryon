"""Persist one observer's labels independently of image data and evaluator results."""

import json
import os
from pathlib import Path
import re
import stat
from tempfile import NamedTemporaryFile

from .annotation import IndependentReview, PanelObservation, _index_side


_VERSION = 1
_MAX_BYTES = 32_768
_MAX_REVISION = 2_147_483_647
_DOCUMENT_KEYS = {"version", "pair_id", "reviewer", "revision", "regions"}
_REGION_KEYS = {"region", "reference", "generated", "confidence", "explanation"}
_SIDE_KEYS = {"visibility", "facts"}
_PAIR_ID = re.compile(r"[0-9a-f]{64}")
_INVALID_NOTES = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]")


def _check_identity(pair_id, reviewer):
    if (type(pair_id) is not str or _PAIR_ID.fullmatch(pair_id) is None
            or type(reviewer) is not int or not 1 <= reviewer <= 999):
        raise ValueError("Use a valid pair identifier and a reviewer number from 1 to 999.")


def _panels(regions):
    sides = [], []
    if type(regions) is not list or len(regions) > 5:
        raise ValueError("Supply a list of up to five physical review regions.")
    for region in regions:
        if type(region) is not dict or set(region) != _REGION_KEYS:
            raise ValueError("Each review region needs only its name, two observations, confidence and explanation.")
        explanation = region["explanation"]
        if (region["confidence"] not in ("low", "medium", "high") or type(explanation) is not str
                or len(explanation) > 800 or _INVALID_NOTES.search(explanation)):
            raise ValueError("Use low, medium or high confidence and at most 800 characters of textile notes.")
        for key, observations in zip(("reference", "generated"), sides):
            side = region[key]
            if type(side) is not dict or set(side) != _SIDE_KEYS or type(side["facts"]) is not dict:
                raise ValueError("Observations need only a visibility status and an object of textile facts.")
            if any(type(field) is not str for field in side["facts"]):
                raise ValueError("Textile fact names must be strings.")
            if side["visibility"] in ("occluded", "unavailable") and side["facts"]:
                raise ValueError("An occluded or unavailable observation cannot supply textile facts.")
            facts = []
            for field, value in side["facts"].items():
                if field == "motif_placement":
                    if type(value) is not list or len(value) > 9:
                        raise ValueError("Motif placement needs a list of at most nine grid cells.")
                    value = tuple(value)
                facts.append((field, value))
            observations.append(PanelObservation(region["region"], side["visibility"], tuple(facts)))
    reference, generated = map(tuple, sides)
    _index_side(reference)
    _index_side(generated)
    return reference, generated


def validate_regions(regions):
    """Return a validated JSON-compatible copy of the supplied human region records."""
    reference, generated = _panels(regions)
    cleaned = []
    for region, ref, gen in zip(regions, reference, generated):
        record = {"region": ref.region, "confidence": region["confidence"], "explanation": region["explanation"]}
        for key, panel in (("reference", ref), ("generated", gen)):
            record[key] = {"visibility": panel.visibility, "facts": {
                field: list(value) if field == "motif_placement" else value
                for field, value in panel.facts
            }}
        cleaned.append(record)
    return cleaned


def as_independent_review(document):
    """Convert a persisted reviewer record for human-to-human reconciliation."""
    if (type(document) is not dict or set(document) != _DOCUMENT_KEYS
            or type(document["version"]) is not int or document["version"] != _VERSION
            or type(document["revision"]) is not int or not 1 <= document["revision"] <= _MAX_REVISION):
        raise ValueError("Invalid review file schema or revision.")
    _check_identity(document["pair_id"], document["reviewer"])
    reference, generated = _panels(document["regions"])
    return IndependentReview(document["reviewer"], reference, generated)


def _unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate field in review file.")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("Non-finite number in review file.")


def read_review(path, pair_id, reviewer):
    """Read a matching human review. A missing file returns None."""
    _check_identity(pair_id, reviewer)
    path = Path(path)
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > _MAX_BYTES:
        raise ValueError("Use an ordinary local review file within the size limit.")
    with path.open("rb") as handle:
        raw = handle.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError("Review file exceeds the size limit.")
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise ValueError("Review file is not valid UTF-8 JSON with unique fields.") from None
    as_independent_review(document)
    if document["pair_id"] != pair_id or document["reviewer"] != reviewer:
        raise ValueError("Review file belongs to a different pair or reviewer.")
    return document


def save_review(path, pair_id, reviewer, regions, *, expected_revision=None):
    """Save a validated review atomically. Pass the opened revision to reject stale edits.

    Use expected_revision=0 for a new record. A sidecar lock prevents concurrent
    saves from racing the revision check. A crashed writer can leave its lock.
    """
    _check_identity(pair_id, reviewer)
    if expected_revision is not None and (type(expected_revision) is not int
                                          or not 0 <= expected_revision <= _MAX_REVISION):
        raise ValueError("Invalid expected review revision.")
    clean_regions = validate_regions(regions)
    path = Path(path)
    lock = path.with_name(path.name + ".lock")
    temporary = None
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError("Another save holds the review lock.") from None
    try:
        previous = read_review(path, pair_id, reviewer)
        revision = previous["revision"] if previous is not None else 0
        if expected_revision is not None and revision != expected_revision:
            raise ValueError("Review changed since opening. Reopen it before saving.")
        if revision >= _MAX_REVISION:
            raise ValueError("Review revision limit reached.")
        document = {"version": _VERSION, "pair_id": pair_id, "reviewer": reviewer,
                    "revision": revision + 1, "regions": clean_regions}
        raw = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8") + b"\n"
        if len(raw) > _MAX_BYTES:
            raise ValueError("Review file exceeds the size limit.")
        with NamedTemporaryFile(dir=path.parent, prefix=".review-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        return document
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.unlink()
