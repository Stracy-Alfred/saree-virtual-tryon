"""Optional size evidence for repeated chromatic motifs in registered body patches."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True)
class MotifSizeEvidence:
    matched_count: int
    resized_count: int
    reference_coverage: float
    generated_coverage: float
    max_area_ratio: float


@dataclass(frozen=True)
class _Component:
    area: int
    width: int
    height: int
    center_x: float
    center_y: float
    colour: tuple[float, float, float]


def _colour_distance(first, second):
    return max(abs(a - b) for a, b in zip(first, second))


def _median_chroma(colours):
    return tuple(median(channel) for channel in zip(*colours))


def _neighbors(index, side):
    x = index % side
    if x:
        yield index - 1
    if x < side - 1:
        yield index + 1
    if index >= side:
        yield index - side
    if index < side * (side - 1):
        yield index + side


def _components(pixels, side):
    chroma = []
    for pixel in pixels:
        total = sum(pixel)
        # Exclude clipped or very dark samples before selecting a body colour.
        chroma.append(tuple(255 * channel / total for channel in pixel) if 90 <= total <= 735 else None)
    usable = [colour for colour in chroma if colour is not None]
    area = side * side
    if len(usable) < 0.9 * area:
        return None
    base = _median_chroma(usable)
    if sum(_colour_distance(colour, base) <= 14 for colour in usable) < 0.58 * area:
        return None

    remaining = {index for index, colour in enumerate(chroma)
                 if colour is not None and _colour_distance(colour, base) >= 24}
    unreadable = {index for index, colour in enumerate(chroma) if colour is None}
    components = []
    while remaining:
        queue = [remaining.pop()]
        points = []
        touches_unreadable = False
        while queue:
            index = queue.pop()
            points.append(index)
            for neighbor in _neighbors(index, side):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    queue.append(neighbor)
                elif neighbor in unreadable:
                    touches_unreadable = True
        count = len(points)
        if count < max(9, area * 0.002):
            continue
        rows, columns = zip(*(divmod(index, side) for index in points))
        # Cropping, clipping and large colour panels do not establish complete motifs.
        if (touches_unreadable or min(rows) == 0 or max(rows) == side - 1
                or min(columns) == 0 or max(columns) == side - 1 or count > area * 0.20
                or len(components) == 24):
            return None
        colour = _median_chroma(chroma[index] for index in points)
        components.append(_Component(count, max(columns) - min(columns) + 1,
                                     max(rows) - min(rows) + 1, sum(columns) / count,
                                     sum(rows) / count, colour))
    return base, components


def compare_motif_sizes(
    reference: Sequence[tuple[int, int, int]],
    generated: Sequence[tuple[int, int, int]],
    *,
    side: int,
) -> MotifSizeEvidence | None:
    """Compare isolated motif areas only in a physically registered, calibrated patch.

    Inputs are flattened RGB patches of equal square size. The comparison requires
    at least two uniquely paired complete chromatic components. Return ``None``
    when scale evidence is ambiguous, including relocation, selective occlusion,
    conflicting motif colours, contact with the crop boundary, and anisotropic
    deformation. Their existing artwork and coverage checks remain separate.
    """
    if (type(side) is not int or not 16 <= side <= 128
            or len(reference) != side * side or len(generated) != side * side):
        raise ValueError("Motif evidence needs two bounded, equally sized square RGB patches.")
    before = _components(reference, side)
    after = _components(generated, side)
    if before is None or after is None:
        return None
    base_before, components_before = before
    base_after, components_after = after
    count = len(components_before)
    if _colour_distance(base_before, base_after) > 14 or count < 2 or count != len(components_after):
        return None

    tolerance_squared = (side / 26) ** 2
    used = set()
    ratios = []
    resized = 0
    for original in components_before:
        options = [index for index, candidate in enumerate(components_after)
                   if ((candidate.center_x - original.center_x) ** 2
                       + (candidate.center_y - original.center_y) ** 2 <= tolerance_squared
                       and _colour_distance(original.colour, candidate.colour) <= 14)]
        if len(options) != 1 or options[0] in used:
            return None
        index = options[0]
        used.add(index)
        candidate = components_after[index]
        width_ratio = candidate.width / original.width
        height_ratio = candidate.height / original.height
        fill_before = original.area / (original.width * original.height)
        fill_after = candidate.area / (candidate.width * candidate.height)
        aspect_change = max(width_ratio, height_ratio) / min(width_ratio, height_ratio)
        if aspect_change > 1.25 or abs(fill_after - fill_before) > 0.18:
            return None
        ratio = max(candidate.area, original.area) / min(candidate.area, original.area)
        ratios.append(ratio)
        if ratio >= 1.45 and (min(width_ratio, height_ratio) >= 1.15
                              or max(width_ratio, height_ratio) <= 1 / 1.15):
            resized += 1

    area = side * side
    return MotifSizeEvidence(count, resized, sum(item.area for item in components_before) / area,
                             sum(item.area for item in components_after) / area, max(ratios))
