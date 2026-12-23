"""Validate physical correspondence before comparing the content of fabric crops."""

from collections import Counter
from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .evaluator import RegionPair


_REGIONS = ("edge_a", "edge_b", "body", "pallu", "pleat")
_EDGES = ("edge_a", "edge_b")
_DRAPE_ARTWORK = ("pallu", "pleat")

Dimensions = tuple[int, int]
PairedDimensions = tuple[Dimensions, Dimensions]


def _overlap(first, second):
    left, top, right, bottom = first
    a, b, c, d = second
    return max(0, min(right, c) - max(left, a)) * max(0, min(bottom, d) - max(top, b))


def _area(box):
    left, top, right, bottom = box
    return (right - left) * (bottom - top)


def _supported_geometry(sizes: PairedDimensions) -> bool:
    (width_before, height_before), (width_after, height_after) = sizes
    if min(width_before, height_before, width_after, height_after) < 24:
        return False
    aspect_change = width_before * height_after / (width_after * height_before)
    return 0.8 <= aspect_change <= 1.25


def assess_correspondence(
    pairs: Mapping[str, "RegionPair"],
    sizes: Mapping[str, PairedDimensions],
) -> dict[str, str | None]:
    """Return an abstention reason per physical region, or None for an eligible pair.

    Input consists of bounds-checked crop pairs and dimensions after the declared
    rotations. Registration is an independent attestation of physical identity,
    orientation, capture quality and comparable local scale. Crop dimensions
    check sampling support and shape agreement only. This function never infers
    identity from appearance, shifts a crop, or interprets a missing edge as a
    borderless edge.
    """
    if set(pairs) != set(sizes) or set(pairs).difference(_REGIONS):
        raise ValueError("Supply dimensions for each known physical region.")

    reasons = {}
    usable = {}
    for region in _REGIONS:
        pair = pairs.get(region)
        if pair is None:
            reasons[region] = "region_unavailable"
        elif pair.visibility != "visible":
            reasons[region] = "region_visibility_uncertain"
        elif not pair.registered or not _supported_geometry(sizes[region]):
            reasons[region] = "region_unregistered"
        else:
            reasons[region] = None
            usable[region] = pair

    source_boxes = Counter(pair.reference.box for pair in usable.values())
    result_boxes = Counter(pair.generated.box for pair in usable.values())
    for region, pair in usable.items():
        if source_boxes[pair.reference.box] > 1 or result_boxes[pair.generated.box] > 1:
            reasons[region] = "region_mapping_ambiguous"

    # Distinct physical edges cannot occupy shared pixels. A partly reused
    # pallu/pleat crop can be real, but near-containment cannot establish two
    # independent artwork observations.
    for labels, threshold, reason in (
        (_EDGES, 0.0, "edge_mapping_ambiguous"),
        (_DRAPE_ARTWORK, 0.85, "region_mapping_ambiguous"),
    ):
        if not all(label in usable for label in labels):
            continue
        first, second = (usable[label] for label in labels)
        for channel in ("reference", "generated"):
            a, b = getattr(first, channel).box, getattr(second, channel).box
            overlap = _overlap(a, b)
            if overlap and overlap >= threshold * min(_area(a), _area(b)):
                reasons.update(dict.fromkeys(labels, reason))
                break
    return reasons
