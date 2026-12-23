"""Archive blinded observations independently of machine assessments."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import stat
from tempfile import NamedTemporaryFile

from .reviews import as_independent_review, validate_regions
from .workflow import local_path, read_json


CATEGORIES = ("border", "motif", "colour", "texture", "pallu_pleat")
LABELS = ("changed", "same", "unassessable")
CONFIDENCES = ("low", "medium", "high")
_PAIR_ID = re.compile(r"[0-9a-f]{64}")
_ARCHIVE_NAME = re.compile(r"([0-9]{3})-([0-9]{10})\.json")
_BAD_NOTES = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]")
_MAX_BYTES = 64 * 1024
_MAX_REVISION = 2_147_483_647
_REPOSITORY = Path(__file__).resolve().parents[2]


def _check_pair_id(pair_id):
    if type(pair_id) is not str or _PAIR_ID.fullmatch(pair_id) is None:
        raise ValueError("A review needs a valid image-pair identifier.")


def _check_reviewer(reviewer):
    if type(reviewer) is not int or not 1 <= reviewer <= 999:
        raise ValueError("Use a pseudonymous reviewer number from 1 to 999.")


def _private_output(path):
    path = local_path(path)
    if path.is_relative_to(_REPOSITORY):
        raise ValueError("Keep review archives and exports outside the project checkout.")
    if any((folder / ".git").exists() for folder in (path, *path.parents)):
        raise ValueError("Keep review archives and exports outside Git workspaces.")
    return path


def _pair_directory(directory, pair_id):
    _check_pair_id(pair_id)
    path = _private_output(directory) / pair_id
    if local_path(path) != path:
        raise ValueError("The review directory cannot redirect a pair archive.")
    if path.exists() and not path.is_dir():
        raise ValueError("The image-pair review archive is not a directory.")
    return path


def _opinions(records):
    if type(records) is not dict or not all(key in CATEGORIES for key in records):
        raise ValueError("Use only known fidelity categories for blinded opinions.")
    cleaned = {}
    for category, record in records.items():
        if type(record) is not dict or set(record) != {"label", "confidence", "explanation"}:
            raise ValueError("Each opinion needs only a label, confidence and explanation.")
        explanation = record["explanation"]
        if (record["label"] not in LABELS or record["confidence"] not in CONFIDENCES
                or type(explanation) is not str or len(explanation) > 800 or _BAD_NOTES.search(explanation)):
            raise ValueError("Each opinion requires a valid label, confidence and up to 800 characters of notes.")
        cleaned[category] = {"label": record["label"], "confidence": record["confidence"],
                             "explanation": explanation}
    return cleaned


def _entry(document, opinions):
    as_independent_review(document)
    review = dict(document, regions=validate_regions(document["regions"]))
    return {"version": 1, "review": review, "opinions": _opinions(opinions)}


def _validate_entry(entry):
    if (type(entry) is not dict or set(entry) != {"version", "review", "opinions"}
            or type(entry["version"]) is not int or entry["version"] != 1):
        raise ValueError("Invalid blinded review archive schema.")
    return _entry(entry["review"], entry["opinions"])


def _records(pair_directory, pair_id, reviewer=None):
    entries = []
    for path in pair_directory.glob("*.json"):
        match = _ARCHIVE_NAME.fullmatch(path.name)
        if match is None:
            raise ValueError("An archive filename has an invalid reviewer or revision.")
        number, revision = map(int, match.groups())
        if reviewer is not None and number != reviewer:
            continue
        metadata = path.lstat()
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > _MAX_BYTES:
            raise ValueError("Use a regular local review archive file within the size limit.")
        entry = _validate_entry(read_json(path))
        identity = entry["review"]
        if (identity["pair_id"], identity["reviewer"], identity["revision"]) != (pair_id, number, revision):
            raise ValueError("A review file does not match its archive identity.")
        entries.append(entry)
    return sorted(entries, key=lambda row: (row["review"]["reviewer"], row["review"]["revision"]))


def review_history(directory, pair_id, reviewer):
    """Read the saved revisions of one blinded review in ascending order."""
    _check_reviewer(reviewer)
    return _records(_pair_directory(directory, pair_id), pair_id, reviewer)


def load_reviews(directory, pair_id):
    """Read one latest review per distinct reviewer with no evaluator data."""
    latest = {}
    for row in _records(_pair_directory(directory, pair_id), pair_id):
        latest[row["review"]["reviewer"]] = row
    return list(latest.values())


@contextmanager
def _writer(pair_directory, reviewer):
    pair_directory.mkdir(parents=True, exist_ok=True)
    lock = pair_directory / f"{reviewer:03}.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError("Another operation holds this review archive lock.") from None
    try:
        yield
    finally:
        lock.unlink()


def _install_new(temporary, destination):
    # Windows rename is exclusive. On POSIX rename can replace an existing revision.
    if os.name == "nt":
        os.rename(temporary, destination)
    else:
        os.link(temporary, destination)


def _publish(destination, document):
    encoded = (json.dumps(document, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")
    if len(encoded) > _MAX_BYTES:
        raise ValueError("Review archive record exceeds the size limit.")
    temporary = None
    try:
        with NamedTemporaryFile(dir=destination.parent, prefix=".review-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        _install_new(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _append(directory, entry, *, expected_revision=None):
    review = entry["review"]
    pair_id, reviewer, revision = review["pair_id"], review["reviewer"], review["revision"]
    pair_directory = _pair_directory(directory, pair_id)
    with _writer(pair_directory, reviewer):
        history = _records(pair_directory, pair_id, reviewer)
        latest = history[-1]["review"]["revision"] if history else 0
        if expected_revision is not None and latest != expected_revision:
            raise ValueError("This review changed after opening. Reload the latest revision before saving.")
        for previous in history:
            if previous["review"]["revision"] != revision:
                continue
            if previous == entry:
                return previous
            raise ValueError("That review revision already exists with different content.")
        destination = pair_directory / f"{reviewer:03}-{revision:010}.json"
        _publish(destination, entry)
    return entry


def archive_review(directory, document, *, opinions=None):
    """Archive an existing workbench revision and optional category opinions."""
    return _append(directory, _entry(document, {} if opinions is None else opinions))


def save_dataset_review(directory, pair_id, reviewer, regions, *, opinions, expected_revision):
    """Append a revised decision only if its source revision remains current."""
    if type(expected_revision) is not int or not 0 <= expected_revision < _MAX_REVISION:
        raise ValueError("A valid current review revision is required to save changes.")
    document = {"version": 1, "pair_id": pair_id, "reviewer": reviewer,
                "revision": expected_revision + 1, "regions": regions}
    return _append(directory, _entry(document, opinions), expected_revision=expected_revision)


def import_review(directory, path, *, pair_id):
    """Import a blind archive export or a legacy workbench region review."""
    _check_pair_id(pair_id)
    path = local_path(path)
    if not path.is_file() or path.stat().st_size > _MAX_BYTES:
        raise ValueError("Select an existing local review file within the size limit.")
    document = read_json(path)
    if type(document) is dict and "review" in document:
        entry = _validate_entry(document)
    else:
        entry = _entry(document, {})
    if entry["review"]["pair_id"] != pair_id:
        raise ValueError("The imported review belongs to a different image pair.")
    return _append(directory, entry)


def export_review(path, entry):
    """Write a validated review with no image paths or evaluator predictions."""
    destination = _private_output(path)
    if destination.suffix.lower() != ".json":
        raise ValueError("Choose a new JSON file for the blind review export.")
    _publish(destination, _validate_entry(entry))
