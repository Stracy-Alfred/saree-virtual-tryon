"""Measure the contrast band on a matched, oriented physical edge strip."""

from dataclasses import dataclass
from statistics import median


_LANES = 8
_STRONG = 0.20
_WEAK = 0.105


@dataclass(frozen=True)
class BorderEvidence:
    """Measured strip geometry. A zero width without uncertainty indicates absence."""

    width: int
    start: int
    continuity: float
    uncertainty: str | None = None


def _chroma(pixel):
    return tuple(value / max(1, sum(pixel)) for value in pixel)


def _edge_runs(values, side, threshold, *, start_rows=None):
    if start_rows is None:
        start_rows = range(side // 4)
    runs = []
    for lane in range(_LANES):
        left = lane * side // _LANES
        right = (lane + 1) * side // _LANES
        supported = [
            sum(value >= threshold for value in values[row * side + left:row * side + right])
            * 5 >= (right - left) * 3
            for row in range(side)
        ]
        for start in start_rows:
            if not supported[start]:
                continue
            end = start + 1
            while end < side and supported[end]:
                end += 1
            if start <= 2 or end - start >= 2:
                runs.append((start, end))
                break
    return runs


def _summary(runs, uncertainty=None):
    if not runs:
        return BorderEvidence(0, 0, 0)
    return BorderEvidence(
        round(median(end - start for start, end in runs)),
        round(median(start for start, _ in runs)),
        len(runs) / _LANES,
        uncertainty,
    )


def measure_border(pixels, interior, *, side=64):
    """Measure candidate band depth, offset and lane coverage in a square RGB strip.

    The physical edge is at row zero. ``interior`` is a corroborated median RGB
    body sample from the inner strip. Geometry requires matched local scale.
    ``uncertainty`` distinguishes weak/discontinuous evidence and lighting-like
    contrast from both confirmed absence and a clean chromatic border.
    """
    if type(side) is not int or not _LANES <= side <= 128 or len(pixels) != side * side:
        raise ValueError("Use a square edge strip with eight to 128 pixels per side.")

    inside_chroma = _chroma(interior)
    inside_light = sum(interior)
    colour = [max(abs(a - b) for a, b in zip(_chroma(pixel), inside_chroma)) * (255 / 110)
              for pixel in pixels]
    contrast = [max(chroma, abs(sum(pixel) - inside_light) / max(132, inside_light))
                for pixel, chroma in zip(pixels, colour)]
    visible = _edge_runs(contrast, side, _STRONG)
    if not visible:
        weak = _edge_runs(contrast, side, _WEAK)
        if weak:
            return _summary(weak, "weak_edge_contrast")
        # A broad inset stripe could be a misplaced border or legitimate body
        # artwork. Neither interpretation establishes an absent physical edge.
        inner_rows = range(side // 4, side * 3 // 4)
        detached = _edge_runs(colour, side, _STRONG, start_rows=inner_rows)
        if len(detached) >= _LANES - 1:
            starts = [start for start, _ in detached]
            if max(starts) - min(starts) <= max(2, side // 16):
                return _summary(detached, "interrupted_or_detached_band")
        return _summary(())

    # A detached transverse stripe may be a genuine interior feature or degraded
    # correspondence. Its depth cannot be used as the physical border width.
    attached = [(start, end) for start, end in visible if start <= 2]
    if len(attached) < len(visible) or len(visible) < _LANES - 1:
        return _summary(visible, "interrupted_or_detached_band")

    widths = [end - start for start, end in attached]
    if min(widths) < 3 or max(widths) > side * 5 // 8 or max(widths) - min(widths) >= 5:
        return _summary(visible, "uncertain_band_width")

    chromatic = _edge_runs(colour, side, _WEAK)
    min_chromatic_width = max(3, median(widths) / 2)
    corroborated = [(start, end) for start, end in chromatic
                    if start <= 2 and end - start >= min_chromatic_width]
    if len(corroborated) < _LANES - 1:
        return _summary(visible, "lighting_like_band")
    # A dark, modestly tinted cast shadow can also satisfy chromatic continuity.
    sample_depth = max(1, round(median(widths)) // 2)
    edge_sample = slice(0, side * sample_depth)
    band_light = median(sum(pixel) for pixel in pixels[edge_sample])
    if band_light < 0.72 * inside_light and median(colour[edge_sample]) < 0.35:
        return _summary(visible, "lighting_like_band")
    return _summary(visible)
