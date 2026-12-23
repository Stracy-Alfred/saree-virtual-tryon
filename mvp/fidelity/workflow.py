"""File boundaries for the standalone fidelity workbench."""

from dataclasses import asdict, dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageOps

from .evaluator import Crop, RegionPair, evaluate


REGIONS = ("edge_a", "edge_b", "body", "pallu", "pleat")
VISIBILITY = ("visible", "partial", "occluded", "unavailable")
IMAGE_LIMIT = 20 * 1024 * 1024
JSON_LIMIT = 128 * 1024


@dataclass(frozen=True)
class ImagePair:
    pair_id: str
    reference: Image.Image
    generated: Image.Image


def local_path(value):
    path = Path(value)
    if str(path).startswith(("\\\\", "//")):
        raise ValueError("Use a local file outside network shares.")
    resolved = path.resolve()
    if str(resolved).startswith(("\\\\", "//")):
        raise ValueError("Use a local file outside network shares.")
    return resolved


def _read(path, limit):
    path = local_path(path)
    if not path.is_file():
        raise ValueError("Select an existing local file.")
    with path.open("rb") as stream:
        content = stream.read(limit + 1)
    if not content or len(content) > limit:
        raise ValueError("The file is empty or exceeds the allowed size.")
    return content


def decode_image(path):
    content = _read(path, IMAGE_LIMIT)
    try:
        with Image.open(BytesIO(content), formats=["JPEG", "PNG"]) as image:
            width, height = image.size
            if not (1 <= width <= 4096 and 1 <= height <= 4096 and width * height <= 12_000_000):
                raise ValueError("Images must be at most 4096 pixels per side and 12 megapixels.")
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Use a single-frame JPEG or PNG.")
            image.verify()
        with Image.open(BytesIO(content), formats=["JPEG", "PNG"]) as image:
            if "A" in image.getbands() or "transparency" in image.info:
                if image.convert("RGBA").getchannel("A").getextrema() != (255, 255):
                    raise ValueError("Use opaque images. Transparent pixels cannot establish visible textile detail.")
            oriented = ImageOps.exif_transpose(image).convert("RGB")
            oriented.info.clear()
    except (OSError, Image.DecompressionBombError, SyntaxError, OverflowError) as exc:
        raise ValueError("The image does not decode as a supported JPEG or PNG.") from exc
    return sha256(content).digest(), oriented


def ordered_pair_id(reference_digest: bytes, generated_digest: bytes) -> str:
    if len(reference_digest) != 32 or len(generated_digest) != 32:
        raise ValueError("Use original file SHA-256 digests for the image pair.")
    return sha256(b"saree-fidelity-pair-v1\x00" + reference_digest + generated_digest).hexdigest()


def load_pair(reference, generated):
    reference_id, reference_image = decode_image(reference)
    generated_id, generated_image = decode_image(generated)
    return ImagePair(ordered_pair_id(reference_id, generated_id), reference_image, generated_image)


def _unique_object(items):
    decoded = {}
    for key, value in items:
        if key in decoded:
            raise ValueError("The JSON contains a duplicated field.")
        decoded[key] = value
    return decoded


def read_json(path, *, limit=JSON_LIMIT):
    try:
        return json.loads(_read(path, limit).decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Use a valid UTF-8 JSON document.") from exc


def write_json(path, document):
    path = local_path(path)
    if path.suffix.lower() != ".json":
        raise ValueError("Choose a new .json output file.")
    payload = json.dumps(document, ensure_ascii=True, indent=2, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(payload)


def _crop(data):
    if (type(data) is not dict or not {"box"} <= data.keys() <= {"box", "quarter_turns"}
            or type(data["box"]) is not list or len(data["box"]) != 4
            or any(type(value) is not int for value in data["box"])
            or type(data.get("quarter_turns", 0)) is not int or not 0 <= data.get("quarter_turns", 0) <= 3):
        raise ValueError("A crop needs four integer coordinates and up to three quarter turns.")
    return Crop(tuple(data["box"]), data.get("quarter_turns", 0))


def load_geometry(path, pair_id):
    document = read_json(path)
    if (type(document) is not dict or document.keys() != {"version", "pair_id", "regions"}
            or type(document["version"]) is not int or document["version"] != 1
            or document["pair_id"] != pair_id or type(document["regions"]) is not list
            or len(document["regions"]) > len(REGIONS)):
        raise ValueError("Select a version 1 geometry file for this exact image pair.")
    required = {"region", "reference", "generated"}
    allowed = required | {"registered", "colour_calibrated", "visibility"}
    pairs = []
    seen = set()
    for row in document["regions"]:
        if (type(row) is not dict or not required <= row.keys() <= allowed
                or type(row["region"]) is not str or row["region"] not in REGIONS or row["region"] in seen
                or type(row.get("registered", False)) is not bool
                or type(row.get("colour_calibrated", False)) is not bool
                or row.get("visibility", "visible") not in VISIBILITY):
            raise ValueError("Geometry must contain distinct textile regions and valid evidence flags.")
        seen.add(row["region"])
        pairs.append(RegionPair(row["region"], _crop(row["reference"]), _crop(row["generated"]),
                                row.get("registered", False), row.get("colour_calibrated", False),
                                row.get("visibility", "visible")))
    return pairs


def geometry_document(pair_id, pairs):
    return {"version": 1, "pair_id": pair_id, "regions": [asdict(pair) for pair in pairs]}


def review_status(review):
    if review is None:
        return "pending"
    for row in review["regions"]:
        if row["explanation"] or any(row[side]["visibility"] != "unavailable" or row[side]["facts"]
                                    for side in ("reference", "generated")):
            return "submitted"
    return "draft"


def evaluate_pair(pair, pairs=()):
    report = evaluate(pair.reference, pair.generated, pairs)
    return {"version": 1, "pair_id": pair.pair_id, "review_status": "pending", **asdict(report)}
