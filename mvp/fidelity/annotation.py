"""Reconcile blinded human labels independently of the image evaluator.

Give each reviewer the same physical region identifiers and design vocabulary.
They record both images separately without model verdicts or peer annotations.
All reviewers must agree for a field to become usable. Distinct reviewer numbers
prevent accidental duplicate records but cannot establish human independence.
"""

from collections.abc import Sequence
from dataclasses import dataclass
import re


_COLOURS = frozenset((
    "black", "white", "grey", "cream", "beige", "brown", "red", "maroon", "pink", "magenta", "orange",
    "yellow", "gold", "green", "teal", "blue", "indigo", "purple", "silver", "multicolour",
))
_BORDER_FIELDS = ("border_presence", "border_position", "border_colour", "border_width", "border_continuity")
_COLOUR_FIELDS = ("main_colour", "contrast_colour")
_ARTWORK_FIELDS = ("artwork", "motif_density", "motif_placement", "motif_span", "texture")
_EDGE_FIELDS = _BORDER_FIELDS + _COLOUR_FIELDS
_PANEL_FIELDS = _COLOUR_FIELDS + _ARTWORK_FIELDS
_FIELDS = {
    "edge_a": _EDGE_FIELDS,
    "edge_b": _EDGE_FIELDS,
    "body": _PANEL_FIELDS,
    "pallu": _PANEL_FIELDS,
    "pleat": _PANEL_FIELDS,
}
_CHOICES = {
    "border_presence": ("present", "absent"),
    "border_position": ("attached", "offset"),
    "border_continuity": ("continuous", "interrupted"),
    "border_colour": _COLOURS,
    "main_colour": _COLOURS,
    "contrast_colour": _COLOURS | {"none"},
    "motif_density": ("none", "sparse", "moderate", "dense"),
    "texture": ("matte", "sheen", "fine_detail", "coarse_detail", "mixed"),
}
_RATIOS = ("border_width", "motif_span")
_RATIO_TOLERANCE = 0.05
_MAX_REVIEWERS = 12

FactValue = str | float | tuple[int, ...]


@dataclass(frozen=True)
class PanelObservation:
    """One physical region in one image, with controlled observable facts.

    Use a canonical edge-relative 3×3 grid, row-major indices 0–8, for motif
    placement. Use a fraction of matched physical depth or span for width and
    motif size, only if scale is supported. Use a predeclared source-artwork
    design code (design-1 through design-99), none, or other. Empty facts mean
    unknown. Record colour or texture only when lighting supports that judgement.
    """

    region: str
    visibility: str
    facts: tuple[tuple[str, FactValue], ...] = ()


@dataclass(frozen=True)
class IndependentReview:
    """Two panel inventories from one pseudonymous reviewer for a single pair."""

    reviewer: int
    reference: tuple[PanelObservation, ...]
    generated: tuple[PanelObservation, ...]


@dataclass(frozen=True)
class HumanFinding:
    region: str
    field: str
    status: str
    reason: str
    reviewer_count: int


def _valid_fact(field: str, value: FactValue) -> bool:
    if field in _RATIOS:
        return type(value) in (int, float) and 0 < value <= 1
    if field == "motif_placement":
        return (type(value) is tuple and len(value) <= 9
                and all(type(cell) is int and 0 <= cell <= 8 for cell in value)
                and tuple(sorted(set(value))) == value)
    if not isinstance(value, str):
        return False
    if field == "artwork":
        return value in ("none", "other") or re.fullmatch(r"design-[1-9][0-9]?", value) is not None
    return value in _CHOICES[field]


def _index_side(panels: tuple[PanelObservation, ...]) -> dict:
    if type(panels) is not tuple or len(panels) > len(_FIELDS):
        raise ValueError("Provide one bounded inventory of physical panels per image.")
    index = {}
    for panel in panels:
        if (not isinstance(panel, PanelObservation) or not isinstance(panel.region, str)
                or panel.region not in _FIELDS or panel.region in index
                or panel.visibility not in ("visible", "partial", "occluded", "unavailable")):
            raise ValueError("Each image needs distinct known panel IDs and explicit visibility.")
        allowed = _FIELDS[panel.region]
        facts = {}
        if type(panel.facts) is not tuple or len(panel.facts) > len(allowed):
            raise ValueError("Provide a bounded tuple of controlled annotation facts.")
        for fact in panel.facts:
            if type(fact) is not tuple or len(fact) != 2:
                raise ValueError("Provide annotation facts as field and value pairs.")
            field, value = fact
            if field not in allowed or field in facts or not _valid_fact(field, value):
                raise ValueError("Invalid, inconsistent, or duplicated annotation field.")
            facts[field] = value
        if any(field in facts for field in _BORDER_FIELDS[1:]) and facts.get("border_presence") != "present":
            raise ValueError("Border details require a visibly present border.")
        if (facts.get("motif_density") == "none" and (facts.get("motif_placement") or "motif_span" in facts)):
            raise ValueError("A region without motifs cannot contain motif placements or measured spans.")
        index[panel.region] = (panel.visibility, facts)
    return index


def _within_tolerance(first: float, second: float) -> bool:
    return round(abs(first - second), 10) <= _RATIO_TOLERANCE


def _compare_field(matched: list, field: str) -> tuple[str, str]:
    if len(matched) < 2:
        return "abstain", "insufficient_reviewers"
    if any(side is None for pair in matched for side in pair):
        return "abstain", "missing_region"
    if any(side[0] != "visible" for pair in matched for side in pair):
        return "abstain", "not_fully_visible"

    sides = [[pair[index][1] for pair in matched] for index in (0, 1)]
    if field in _BORDER_FIELDS[1:] and any(all(facts.get("border_presence") == "absent" for facts in side)
                                          for side in sides):
        return "abstain", "not_applicable"
    values = [[facts.get(field) for facts in side] for side in sides]
    if any(value is None for side in values for value in side):
        return "abstain", "unrated"
    if field == "artwork" and all("other" in side for side in values):
        return "abstain", "unresolved_artwork"

    # Require agreement about each image, even when all raters suspect a change.
    if field in _RATIOS:
        agrees = all(_within_tolerance(min(side), max(side)) for side in values)
        matches = [_within_tolerance(first, second) for first, second in zip(*values)]
    else:
        agrees = all(len(set(side)) == 1 for side in values)
        matches = [values[0][0] == values[1][0]]
    if not agrees or len(set(matches)) != 1:
        return "abstain", "reviewer_disagreement"
    return ("match" if matches[0] else "change"), "agreed_observation"


def reconcile_reviews(reviews: Sequence[IndependentReview]) -> tuple[HumanFinding, ...]:
    """Return field-level agreement or abstention. This is an exploratory oracle.

    Two distinct human reviews are the minimum here. The frozen study retains
    its own stricter review and adjudication criteria. Width and motif spans
    use a five-percentage-point exploratory tolerance in matched fabric units.
    """
    if not isinstance(reviews, Sequence) or len(reviews) > _MAX_REVIEWERS:
        raise ValueError("Provide a bounded sequence of independent reviewer records.")
    reviewers = set()
    inventories = []
    for review in reviews:
        if (not isinstance(review, IndependentReview) or type(review.reviewer) is not int
                or not 1 <= review.reviewer <= 999 or review.reviewer in reviewers):
            raise ValueError("Every review requires a unique pseudonymous reviewer number.")
        reviewers.add(review.reviewer)
        inventories.append((_index_side(review.reference), _index_side(review.generated)))

    outcomes = []
    for region, fields in _FIELDS.items():
        paired = [(reference.get(region), generated.get(region)) for reference, generated in inventories]
        for field in fields:
            status, reason = _compare_field(paired, field)
            outcomes.append(HumanFinding(region, field, status, reason, len(reviewers)))
    return tuple(outcomes)
