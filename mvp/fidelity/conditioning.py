"""Draft offline conditioning text from caller-reviewed reference observations."""

from collections.abc import Iterable
from dataclasses import dataclass
import re
from typing import Literal


_REGIONS = {
    "edge_a": ("reference edge A", {"border"}),
    "edge_b": ("reference edge B", {"border"}),
    "body": ("fabric body", {"color", "motifs", "texture"}),
    "pallu": ("pallu", {"color", "design", "motifs", "texture"}),
}
_MAX_OBSERVATIONS = sum(len(features) for _, features in _REGIONS.values())
_LABEL = re.compile(r"[a-zA-Z0-9]+(?:[ -][a-zA-Z0-9]+)*")
_MAX_LABEL_LENGTH = 40


@dataclass(frozen=True)
class ReferenceObservation:
    """An independently reviewed observation about a physical source region.

    Edges A and B are marked on the reference fabric. They do not imply a
    location in the draped result. A present value is a short descriptive label.
    Fully covered means the relevant source region was visible and readable.
    """

    region: Literal["edge_a", "edge_b", "body", "pallu"]
    feature: Literal["border", "color", "design", "motifs", "texture"]
    state: Literal["present", "absent", "unknown"]
    value: str | None = None
    fully_covered: bool = False


@dataclass(frozen=True)
class ConditioningBrief:
    description: str | None
    confirmed: tuple[ReferenceObservation, ...]
    unresolved: tuple[ReferenceObservation, ...]


def build_conditioning_brief(observations: Iterable[ReferenceObservation]) -> ConditioningBrief:
    """Return optional draft text and review evidence without generating an image."""
    evidence = {}
    for observation in observations:
        if len(evidence) >= _MAX_OBSERVATIONS:
            raise ValueError("Too many reference observations.")
        if not isinstance(observation, ReferenceObservation):
            raise ValueError("Expected a structured reference observation.")
        _validate(observation)
        key = (observation.region, observation.feature)
        if key in evidence:
            raise ValueError("A physical region and feature may only be observed once.")
        evidence[key] = observation

    ordered = [evidence[key] for key in sorted(evidence)]
    confirmed = tuple(item for item in ordered if item.state != "unknown")
    unresolved = tuple(item for item in ordered if item.state == "unknown")
    description = " ".join(_sentence(item) for item in confirmed) if confirmed else None
    return ConditioningBrief(description, confirmed, unresolved)


def _validate(item: ReferenceObservation) -> None:
    if not isinstance(item.region, str) or item.region not in _REGIONS:
        raise ValueError("Unsupported physical reference region.")
    if not isinstance(item.feature, str) or item.feature not in _REGIONS[item.region][1]:
        raise ValueError("The feature does not apply to this physical region.")
    if item.state not in ("present", "absent", "unknown") or type(item.fully_covered) is not bool:
        raise ValueError("Invalid observation state or coverage.")
    if item.state == "present":
        value = item.value
        if not isinstance(value, str) or len(value) > _MAX_LABEL_LENGTH or not _LABEL.fullmatch(value):
            raise ValueError("Present features need a short descriptive label.")
    elif item.value is not None:
        raise ValueError("Only present features may carry a value.")
    if item.state == "absent" and (item.feature not in ("border", "motifs") or not item.fully_covered):
        raise ValueError("Only confirmed border or motif absence on a fully visible region can be recorded.")


def _sentence(item: ReferenceObservation) -> str:
    region = _REGIONS[item.region][0]
    if item.state == "absent":
        return f"No {item.feature} on the fully visible {region}."
    return f"The {region} shows {item.value} ({item.feature})."
