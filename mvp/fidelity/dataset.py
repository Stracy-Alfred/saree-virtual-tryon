"""Local manifest management for consented, content-bound fidelity pairs."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import uuid4

from .workflow import ImagePair, _unique_object, decode_image, local_path, ordered_pair_id


KINDS = ("real", "synthetic")
SPLITS = ("calibration", "holdout")
CONSENTS = ("pending", "approved", "withdrawn")
PROVENANCES = ("pending", "verified", "unverified")
TAG_CHOICES = {
    "border_style": ("unknown", "borderless", "single", "symmetric", "asymmetric"),
    "motif_complexity": ("unknown", "plain", "simple", "intricate"),
    "pallu_visibility": ("unknown", "visible", "partial", "occluded"),
    "pleat_visibility": ("unknown", "visible", "partial", "occluded"),
    "lighting": ("unknown", "even", "shadow", "mixed"),
    "alignment": ("unknown", "registered", "ambiguous"),
}

_MAX_BYTES = 1_048_576
_MAX_ENTRIES = 500
_MAX_REVISION = 2_147_483_647
_KEEP = object()
_MANIFEST_KEYS = {"version", "name", "kind", "revision", "entries"}
_ENTRY_KEYS = {
    "id", "pair_id", "reference", "generated", "reference_sha256", "generated_sha256",
    "geometry", "split", "consent", "provenance", "tags",
}
_IMAGE_ROLES = ("reference", "generated")
_DIGESTS = ("reference_sha256", "generated_sha256")
_REASONS = {
    "ready": "The registered local pair still matches both approved files.",
    "missing": "A source or generated image file is missing.",
    "invalid": "A source or generated image is not a supported local image.",
    "changed": "An original has changed since registration. Register the new pair separately.",
    "consent_pending": "Consent for this real pair is pending or withdrawn.",
    "provenance_pending": "Verify the provenance of both image files first.",
    "unregistered": "Register the available image bytes by saving the entry again.",
}


def _manifest_path(value):
    path = local_path(value)
    if path.suffix.lower() != ".json" or any((folder / ".git").exists() for folder in path.parents):
        raise ValueError("Choose a local dataset JSON file outside Git workspaces.")
    return path


def _check_file_field(value):
    return value is None or (type(value) is str and 0 < len(value) <= 4096 and "\x00" not in value
                             and not value.startswith(("\\\\", "//")) and Path(value).is_absolute())


def _check_hex(value, length):
    return type(value) is str and len(value) == length and re.fullmatch(r"[0-9a-f]+", value) is not None


def _check_entry(entry):
    if (type(entry) is not dict or entry.keys() != _ENTRY_KEYS or not _check_hex(entry["id"], 32)
            or entry["split"] not in SPLITS or entry["consent"] not in CONSENTS
            or entry["provenance"] not in PROVENANCES or type(entry["tags"]) is not dict
            or not all(_check_file_field(entry[key]) for key in (*_IMAGE_ROLES, "geometry"))):
        raise ValueError("Dataset entry contains invalid local metadata.")
    if any(key not in TAG_CHOICES or value not in TAG_CHOICES[key] for key, value in entry["tags"].items()):
        raise ValueError("Use the supported dataset tag values.")
    pair_id = entry["pair_id"]
    reference_id, generated_id = (entry[key] for key in _DIGESTS)
    if pair_id is None and reference_id is None and generated_id is None:
        return
    if (not all(_check_hex(value, 64) for value in (pair_id, reference_id, generated_id))
            or reference_id == generated_id or not all(entry[key] for key in _IMAGE_ROLES)
            or pair_id != ordered_pair_id(bytes.fromhex(reference_id), bytes.fromhex(generated_id))):
        raise ValueError("Dataset entry contains an invalid pair identity.")


def _check_document(doc):
    if (type(doc) is not dict or doc.keys() != _MANIFEST_KEYS or type(doc["version"]) is not int
            or doc["version"] != 1 or type(doc["name"]) is not str or not 0 < len(doc["name"].strip()) <= 80
            or any(ord(char) < 32 for char in doc["name"]) or doc["kind"] not in KINDS
            or type(doc["revision"]) is not int or not 1 <= doc["revision"] <= _MAX_REVISION
            or type(doc["entries"]) is not list or len(doc["entries"]) > _MAX_ENTRIES):
        raise ValueError("Dataset manifest has an invalid version, name, kind, revision or entries.")
    identifiers = set()
    digests = set()
    for entry in doc["entries"]:
        _check_entry(entry)
        if entry["id"] in identifiers:
            raise ValueError("Dataset manifest repeats an entry identifier.")
        identifiers.add(entry["id"])
        for key in _DIGESTS:
            digest = entry[key]
            if digest is not None:
                if digest in digests:
                    raise ValueError("An image file is repeated across dataset entries or roles.")
                digests.add(digest)


def read_dataset(path):
    """Validate and return a manifest without accessing its referenced images."""
    path = _manifest_path(path)
    if not path.is_file():
        raise ValueError("Choose an existing dataset manifest.")
    with path.open("rb") as stream:
        raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError("The dataset manifest exceeds its storage limit.")
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Use an intact UTF-8 dataset manifest.") from exc
    _check_document(doc)
    return doc


@contextmanager
def _write_lock(path):
    lock = path.with_name(path.name + ".lock")
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError("Another save holds the dataset lock.") from None
    try:
        yield
    finally:
        lock.unlink()


def _write(path, doc):
    _check_document(doc)
    raw = (json.dumps(doc, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    if len(raw) > _MAX_BYTES:
        raise ValueError("The dataset manifest exceeds its storage limit.")
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".dataset-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return doc


def create_dataset(path, name, kind):
    """Create an empty manifest with one evidence kind for all entries."""
    path = _manifest_path(path)
    with _write_lock(path):
        if path.exists():
            raise ValueError("Choose a new dataset manifest to create.")
        return _write(path, {"version": 1, "name": name, "kind": kind, "revision": 1, "entries": []})


@contextmanager
def _edit_manifest(path, expected_revision):
    if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 1):
        raise ValueError("Use a valid open dataset revision.")
    path = _manifest_path(path)
    with _write_lock(path):
        doc = read_dataset(path)
        if expected_revision is not None and doc["revision"] != expected_revision:
            raise ValueError("The dataset changed. Reopen it before saving.")
        doc["revision"] += 1
        yield doc
        _write(path, doc)


def _read_pair(entry, kind):
    if kind not in KINDS:
        raise ValueError("Use a known dataset evidence kind.")
    try:
        paths = [local_path(entry[key]) if entry[key] is not None else None for key in _IMAGE_ROLES]
        if any(path is None or not path.exists() for path in paths):
            return "missing", None, None
        if any(not path.is_file() for path in paths):
            return "invalid", None, None
    except (OSError, ValueError, RuntimeError):
        return "invalid", None, None
    if entry["consent"] == "withdrawn" or (kind == "real" and entry["consent"] != "approved"):
        return "consent_pending", None, None
    if entry["provenance"] != "verified":
        return "provenance_pending", None, None
    try:
        (reference_id, reference), (generated_id, generated) = (decode_image(path) for path in paths)
    except (OSError, ValueError, RuntimeError):
        return "invalid", None, None
    if reference_id == generated_id:
        return "duplicate", None, None
    actual = (reference_id.hex(), generated_id.hex())
    if entry["pair_id"] is not None and actual != tuple(entry[key] for key in _DIGESTS):
        return "changed", None, None
    pair = ImagePair(ordered_pair_id(reference_id, generated_id), reference, generated)
    return ("ready" if entry["pair_id"] else "unregistered"), pair, actual


def _enrol(entry, kind):
    _check_entry(entry)
    status, pair, actual = _read_pair(entry, kind)
    if status == "duplicate":
        raise ValueError("The reference and generated roles contain the same image file.")
    if status == "unregistered":
        entry["pair_id"] = pair.pair_id
        entry.update(zip(_DIGESTS, actual))


def _path_text(path):
    return str(local_path(path)) if path is not None else None


def add_entry(path, reference, generated, *, geometry=None, split="holdout", consent="pending",
              provenance="pending", tags=None, expected_revision=None):
    """Register original file paths, or preserve an incomplete entry for repair."""
    entry = {"id": uuid4().hex, "reference": _path_text(reference), "generated": _path_text(generated),
             "geometry": _path_text(geometry), "split": split, "consent": consent, "provenance": provenance,
             "tags": {} if tags is None else tags, "pair_id": None, **dict.fromkeys(_DIGESTS)}
    with _edit_manifest(path, expected_revision) as doc:
        _enrol(entry, doc["kind"])
        doc["entries"].append(entry)
    return doc


def _find_entry(doc, entry_id):
    for entry in doc["entries"]:
        if entry["id"] == entry_id:
            return entry
    raise ValueError("Select an existing dataset entry.")


def edit_entry(path, entry_id, *, reference=_KEEP, generated=_KEEP, geometry=_KEEP, split=None, consent=None,
               provenance=None, tags=None, expected_revision=None):
    """Apply local metadata edits. Changing source paths requires renewed attestation."""
    with _edit_manifest(path, expected_revision) as doc:
        entry = _find_entry(doc, entry_id)
        updates = {key: _path_text(value) for key, value in zip(_IMAGE_ROLES, (reference, generated))
                   if value is not _KEEP}
        if any(entry[key] != value for key, value in updates.items()):
            entry.update(updates, pair_id=None, geometry=None, consent="pending", provenance="pending")
            entry.update(dict.fromkeys(_DIGESTS))
        if geometry is not _KEEP:
            entry["geometry"] = _path_text(geometry)
        for key, value in (("split", split), ("consent", consent), ("provenance", provenance), ("tags", tags)):
            if value is not None:
                entry[key] = value
        _enrol(entry, doc["kind"])
    return doc


def remove_entry(path, entry_id, *, expected_revision=None):
    """Remove a manifest row, leaving source images untouched."""
    with _edit_manifest(path, expected_revision) as doc:
        doc["entries"].remove(_find_entry(doc, entry_id))
    return doc


def inspect_entry(entry, kind):
    """Return availability and a path-free reason without returning image pixels."""
    _check_entry(entry)
    status, _, _ = _read_pair(entry, kind)
    if status == "duplicate":
        return {"status": "invalid", "reason": "Both image roles contain the same file bytes."}
    return {"status": status, "reason": _REASONS[status]}


def load_entry(entry, kind):
    """Load a pair only after verifying provenance, consent and registered bytes."""
    _check_entry(entry)
    status, pair, _ = _read_pair(entry, kind)
    if status != "ready":
        raise ValueError(_REASONS.get(status, _REASONS["invalid"]))
    return pair
