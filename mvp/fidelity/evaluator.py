"""Compare manually registered textile patches, using bounded local image statistics."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from PIL import Image, ImageFilter

from .borders import measure_border
from .correspondence import assess_correspondence
from .motifs import compare_motif_sizes


_REGIONS = ("edge_a", "edge_b", "body", "pallu", "pleat")
_EDGES = _REGIONS[:2]
_COVERAGE = {
    "border": _EDGES,
    "motif": ("body",),
    "colour": _REGIONS,
    "texture": ("body", "pallu", "pleat"),
    "pallu_pleat": ("pallu", "pleat"),
}
_SIDE = 64
_AREA = _SIDE * _SIDE
_MIN_COLOUR_SAMPLES = 0.75 * _AREA
_ROTATIONS = (None, Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180,
              Image.Transpose.ROTATE_270)
_MESSAGES = {
    "region_unavailable": "No paired visible fabric was supplied for this region.",
    "region_unregistered": "Physical correspondence, local scale or capture quality is insufficient.",
    "region_mapping_ambiguous": "A different physical region reuses this same image area.",
    "region_visibility_uncertain": "The same textile region is not fully visible in both images.",
    "edge_mapping_ambiguous": "The two physical edges share image area and cannot be verified separately.",
    "colour_unverified": "Confirm comparable lighting and colour calibration before judging palette fidelity.",
    "colour_signal_unreliable": "The region is too dark or clipped for a reliable colour comparison.",
    "border_uncertain": "Band position, local width, continuity, lighting or textile interior is uncertain.",
    "border_continuity_changed": "A contrast band changed along the visible edge; check for folds or occlusion.",
    "border_position_changed": "The apparent band starts at a different offset; verify the physical edge mapping.",
    "border_added": "A continuous contrast band appeared on this physical edge.",
    "border_removed": "The reference edge band is missing from the matched region.",
    "border_width_changed": "The edge band changed substantially in width at the same local scale.",
    "border_design_changed": "The edge band differs in colour or visible design.",
    "motif_added": "Localized design detail appeared in previously quieter cloth.",
    "motif_removed": "Localized reference design detail disappeared from the matched cloth.",
    "motif_distribution_changed": "Visible detail changed position or local density in the matched cloth.",
    "motif_resized": "Matched motif areas changed; check the local scale and physical deformation.",
    "pattern_added": "The previously plain-looking region gained repeated or extensive detail.",
    "pattern_lost": "Extensive reference detail disappeared from the matched region.",
    "texture_changed": "Visible fine-scale contrast changed; inspect the fabric detail and lighting.",
    "colour_shift": "The dominant region colour shifted under comparable capture conditions.",
    "contrast_colour_added": "A contrast colour occupies a measurable area outside the reference palette.",
    "pallu_design_changed": "The pallu artwork changed within the registered area.",
    "pleat_artwork_changed": "Visible artwork changed within the matched pleat patch.",
}
_ABSTENTION_CODES = frozenset({
    "region_unavailable", "region_unregistered", "region_mapping_ambiguous",
    "region_visibility_uncertain", "edge_mapping_ambiguous", "colour_unverified",
    "colour_signal_unreliable", "border_uncertain",
})


@dataclass(frozen=True)
class Crop:
    """Half-open pixel box. Rotate counterclockwise into the common fabric orientation."""

    box: tuple[int, int, int, int]
    quarter_turns: int = 0


@dataclass(frozen=True)
class RegionPair:
    """Same visible fabric in both images, annotated independently of the scores."""

    region: str
    reference: Crop
    generated: Crop
    registered: bool = False
    colour_calibrated: bool = False
    visibility: str = "visible"


@dataclass(frozen=True)
class Finding:
    category: str
    code: str
    region: str
    severity: str
    reason: str
    reference_box: tuple[int, int, int, int] | None
    generated_box: tuple[int, int, int, int] | None
    abstained: bool = False


@dataclass(frozen=True)
class Comparison:
    region: str
    measure: str
    reference: float
    generated: float


@dataclass(frozen=True)
class Category:
    """An ordinal screening score and coverage-based confidence, never a probability."""

    name: str
    outcome: str
    score: float | None
    assessment: str
    confidence: str
    assessed_regions: tuple[str, ...]
    unassessed_regions: tuple[str, ...]


@dataclass(frozen=True)
class Report:
    outcome: str
    categories: tuple[Category, ...]
    findings: tuple[Finding, ...]
    comparisons: tuple[Comparison, ...]
    assessment: str
    review_required: bool


def _validate_image(image):
    # Image.open() returns a lazy decoder subclass. The caller must provide a detached copy.
    if type(image) is not Image.Image or image.mode != "RGB":
        raise ValueError("Provide a detached RGB Pillow image for evaluation.")
    if not (1 <= image.width <= 4096 and 1 <= image.height <= 4096
            and image.width * image.height <= 12_000_000):
        raise ValueError("The image exceeds the evaluator dimensions.")


def _validate_crop(crop, image):
    if (not isinstance(crop, Crop) or not isinstance(crop.box, tuple) or len(crop.box) != 4
            or any(type(value) is not int for value in crop.box)
            or type(crop.quarter_turns) is not int or not 0 <= crop.quarter_turns <= 3):
        raise ValueError("Use an integer crop box and a quarter-turn count from zero to three.")
    left, top, right, bottom = crop.box
    if not (0 <= left < right <= image.width and 0 <= top < bottom <= image.height):
        raise ValueError("The region box must be nonempty and inside the image.")
    width, height = right - left, bottom - top
    return (height, width) if crop.quarter_turns % 2 else (width, height)


def _patch(image, crop):
    left, top, right, bottom = crop.box
    # Bound temporary allocations by resizing directly from the source window.
    patch = image.resize((_SIDE, _SIDE), Image.Resampling.BOX, box=(left, top, right, bottom))
    rotation = _ROTATIONS[crop.quarter_turns]
    return patch if rotation is None else patch.transpose(rotation)


def _chroma(pixel):
    total = sum(pixel)
    return tuple(255 * value / max(1, total) for value in pixel)


def _distance(first, second):
    return max(abs(a - b) for a, b in zip(first, second))


def _median_pixel(pixels):
    return tuple(median(channel) for channel in zip(*pixels))


def _readable_colour(pixel):
    return 90 <= sum(pixel) <= 735


def _contrast(image):
    blurred = image.filter(ImageFilter.BoxBlur(2))
    return [tuple((value - base) / max(48, sum(local) / 3) for value, base in zip(pixel, local))
            for pixel, local in zip(image.getdata(), blurred.getdata())]


def _colour(before, after, emit, compare):
    medians = [_median_pixel(pixels) for pixels in (before, after)]
    if not all(map(_readable_colour, medians)):
        emit("colour", "colour_signal_unreliable", "warning")
        return False
    # A coarse palette match compares hue distribution separately from spatial artwork.
    def palette(pixels):
        return Counter(tuple(int(value // 12) for value in _chroma(pixel))
                       for pixel in pixels if _readable_colour(pixel))

    reference_palette = palette(before)
    generated_palette = palette(after)
    observed = [key for key, count in reference_palette.items() if count >= 8]
    # A median can look healthy when most pixels are split between clipping and darkness.
    if not observed or min(sum(reference_palette.values()), sum(generated_palette.values())) < _MIN_COLOUR_SAMPLES:
        emit("colour", "colour_signal_unreliable", "warning")
        return False
    chroma_shift = _distance(*map(_chroma, medians))
    level_before, level_after = (sum(pixel) / 3 for pixel in medians)
    tonal_shift = abs(level_before - level_after) >= max(32, 0.30 * level_before)
    major_shift = chroma_shift >= 23 or tonal_shift
    compare("dominant_chroma_delta", 0, chroma_shift)
    compare("dominant_rgb_level", level_before, level_after)
    if major_shift:
        emit("colour", "colour_shift")
    novel = sum(count for key, count in generated_palette.items()
                if all(_distance(key, previous) >= 3 for previous in observed)) / _AREA
    compare("novel_colour_fraction", 0, novel)
    if not major_shift and novel >= 0.035:
        emit("colour", "contrast_colour_added")
    return True


def _check_border(before, after, detail_before, detail_after, anchors, emit, compare):
    interiors = [_median_pixel(pixels[48 * _SIDE:]) for pixels in (before, after)]
    if not all(map(_readable_colour, interiors)):
        emit("border", "border_uncertain", "warning")
        return
    # An all-band crop can look uniform. Corroborate that its inner part is body fabric.
    if any(_distance(_chroma(anchor), _chroma(interior)) >= 27
           or abs(sum(anchor) - sum(interior)) > 0.45 * sum(anchor)
           for anchor, interior in zip(anchors, interiors)):
        emit("border", "border_uncertain", "warning")
        return
    ref = measure_border(before, interiors[0], side=_SIDE)
    gen = measure_border(after, interiors[1], side=_SIDE)
    width_before, width_after = ref.width, gen.width
    compare("edge_band_width_fraction", width_before / _SIDE, width_after / _SIDE)
    compare("edge_band_start_fraction", ref.start / _SIDE, gen.start / _SIDE)
    compare("edge_band_continuity", ref.continuity, gen.continuity)
    if ref.uncertainty or gen.uncertainty:
        emit("border", "border_uncertain", "warning")
        return
    if width_before < 3 <= width_after:
        emit("border", "border_added")
    elif width_after < 3 <= width_before:
        emit("border", "border_removed")
    elif min(width_before, width_after) >= 3:
        if abs(ref.continuity - gen.continuity) >= 0.125:
            emit("border", "border_continuity_changed", "warning")
        if abs(ref.start - gen.start) >= 2:
            emit("border", "border_position_changed", "warning")
        if abs(width_after - width_before) >= 5:
            emit("border", "border_width_changed")
        band_rows = min(width_before, width_after)
        overlap = band_rows * _SIDE
        ref_start, gen_start = ref.start * _SIDE, gen.start * _SIDE
        ref_band = slice(ref_start, ref_start + overlap)
        gen_band = slice(gen_start, gen_start + overlap)
        chroma_change = _distance(_chroma(_median_pixel(before[ref_band])),
                                  _chroma(_median_pixel(after[gen_band])))
        # Ignore the blur halo where either band touches the body or the crop boundary.
        structure_change = 0
        if band_rows >= 7:
            margin = 2 * _SIDE
            ref_core = detail_before[ref_band.start + margin:ref_band.stop - margin]
            gen_core = detail_after[gen_band.start + margin:gen_band.stop - margin]
            structure_change = sum(_distance(a, b) >= 0.24 for a, b in zip(ref_core, gen_core)) / len(ref_core)
        if chroma_change >= 24 or structure_change >= 0.18:
            emit("border", "border_design_changed")


def _check_artwork(region, before, after, colours, emit, compare):
    # Count newly occupied and lost detail independently. Equal total density cannot cancel them.
    level_before = [max(map(abs, pixel)) for pixel in before]
    level_after = [max(map(abs, pixel)) for pixel in after]
    visible = [sum(value >= 0.145 for value in level) / _AREA for level in (level_before, level_after)]
    compare("design_detail_fraction", *visible)
    added = sum(old < 0.12 and new >= 0.20 for old, new in zip(level_before, level_after)) / _AREA
    lost = sum(new < 0.12 and old >= 0.20 for old, new in zip(level_before, level_after)) / _AREA
    changed = sum(_distance(a, b) >= 0.22 for a, b in zip(before, after)) / _AREA
    compare("added_detail_fraction", 0, added)
    compare("lost_detail_fraction", lost, 0)
    compare("changed_detail_fraction", 0, changed)
    severity = "reject" if colours is not None else "warning"
    if region == "body":
        sizes = compare_motif_sizes(*colours, side=_SIDE) if colours is not None else None
        detail_severity = severity
        if sizes is not None:
            compare("matched_motif_coverage", sizes.reference_coverage, sizes.generated_coverage)
            compare("matched_motif_max_area_ratio", 1, sizes.max_area_ratio)
            if sizes.resized_count:
                emit("motif", "motif_resized", "warning")
                # Changed pixels around resized instances cannot establish an added or missing instance.
                detail_severity = "warning"
        if visible[0] < 0.012 and visible[1] >= 0.06 and added >= 0.025:
            emit("motif", "pattern_added", severity)
        elif visible[1] < 0.012 and visible[0] >= 0.06 and lost >= 0.025:
            emit("motif", "pattern_lost", severity)
        if added >= 0.006:
            emit("motif", "motif_added", detail_severity)
        if lost >= 0.006:
            emit("motif", "motif_removed", detail_severity)
        if (added >= 0.006 and lost >= 0.006) or changed >= 0.045:
            emit("motif", "motif_distribution_changed", detail_severity)

    fine_contrast = [sum(min(value, 0.25) for value in level) / _AREA
                     for level in (level_before, level_after)]
    compare("fine_contrast", *fine_contrast)
    if abs(fine_contrast[1] - fine_contrast[0]) >= 0.022:
        emit("texture", "texture_changed", "warning")
    if region in ("pallu", "pleat"):
        colour_layout = 0
        if colours is not None:
            colour_layout = sum(_readable_colour(a) and _readable_colour(b)
                                and _distance(_chroma(a), _chroma(b)) >= 24
                                for a, b in zip(*colours)) / _AREA
            compare("changed_chroma_layout_fraction", 0, colour_layout)
        if changed >= 0.045 or colour_layout >= 0.08:
            code = "pallu_design_changed" if region == "pallu" else "pleat_artwork_changed"
            emit("pallu_pleat", code, severity)


def _outcome(states):
    if "reject" in states:
        return "reject"
    return "warning" if "warning" in states else "pass"


def evaluate(reference, generated, pairs: Sequence[RegionPair]) -> Report:
    """Score the supplied paired evidence. Omitted regions and uncertain matches warn."""
    _validate_image(reference)
    _validate_image(generated)
    if (not isinstance(pairs, Sequence) or isinstance(pairs, (str, bytes, bytearray, memoryview))
            or len(pairs) > len(_REGIONS)):
        raise ValueError("Supply a sequence of up to five distinct region pairs.")
    by_region = {}
    sizes = {}
    for pair in pairs:
        if (not isinstance(pair, RegionPair) or not isinstance(pair.region, str)
                or pair.region not in _REGIONS or pair.region in by_region
                or type(pair.registered) is not bool or type(pair.colour_calibrated) is not bool
                or not isinstance(pair.visibility, str)
                or pair.visibility not in ("visible", "partial", "occluded", "unavailable")):
            raise ValueError("Supply each region at most once with boolean evidence flags and valid visibility.")
        sizes[pair.region] = (_validate_crop(pair.reference, reference), _validate_crop(pair.generated, generated))
        by_region[pair.region] = pair

    reasons = assess_correspondence(by_region, sizes)
    anchors = None
    body = by_region.get("body")
    if body is not None and body.colour_calibrated and reasons["body"] is None:
        body_patches = (_patch(reference, body.reference), _patch(generated, body.generated))
        body_pixels = [list(patch.getdata()) for patch in body_patches]
        if all(sum(map(_readable_colour, pixels)) >= _MIN_COLOUR_SAMPLES for pixels in body_pixels):
            medians = tuple(map(_median_pixel, body_pixels))
            if all(map(_readable_colour, medians)):
                anchors = medians

    findings = []
    comparisons = []
    assessed = set()
    for region in _REGIONS:
        pair = by_region.get(region)
        categories = [category for category, required in _COVERAGE.items() if region in required]

        def emit(category, code, severity="reject"):
            abstained = code in _ABSTENTION_CODES
            if abstained:
                assessed.discard((category, region))
            findings.append(Finding(category, code, region, severity, _MESSAGES[code],
                                    pair.reference.box if pair else None, pair.generated.box if pair else None,
                                    abstained))

        def compare(measure, before, after):
            comparisons.append(Comparison(region, measure, round(before, 5), round(after, 5)))

        if reasons[region] is not None:
            for category in categories:
                emit(category, reasons[region], "warning")
            continue

        first_patch = _patch(reference, pair.reference)
        second_patch = _patch(generated, pair.generated)
        first_pixels, second_pixels = list(first_patch.getdata()), list(second_patch.getdata())
        colour_usable = False
        if pair.colour_calibrated:
            colour_usable = _colour(first_pixels, second_pixels, emit, compare)
            if colour_usable:
                assessed.add(("colour", region))
        else:
            emit("colour", "colour_unverified", "warning")
        first_detail, second_detail = _contrast(first_patch), _contrast(second_patch)
        if region in _EDGES:
            if colour_usable and anchors is not None:
                assessed.add(("border", region))
                _check_border(first_pixels, second_pixels, first_detail, second_detail, anchors, emit, compare)
            elif colour_usable:
                emit("border", "border_uncertain", "warning")
            else:
                code = "colour_signal_unreliable" if pair.colour_calibrated else "colour_unverified"
                emit("border", code, "warning")
        else:
            if colour_usable:
                assessed.update((category, region) for category in categories if category != "colour")
            else:
                code = "colour_signal_unreliable" if pair.colour_calibrated else "colour_unverified"
                for category in categories:
                    if category != "colour":
                        emit(category, code, "warning")
            colours = (first_pixels, second_pixels) if colour_usable else None
            _check_artwork(region, first_detail, second_detail, colours, emit, compare)

    summary = []
    for category, regions in _COVERAGE.items():
        outcome = _outcome([finding.severity for finding in findings if finding.category == category])
        observed = tuple(region for region in regions if (category, region) in assessed)
        unassessed = tuple(region for region in regions if (category, region) not in assessed)
        assessment = "abstain" if outcome == "warning" and unassessed else outcome
        score = {"pass": 100.0, "warning": 50.0, "reject": 0.0}[outcome] if assessment != "abstain" else None
        if not observed:
            confidence = "none"
        elif unassessed or outcome == "warning":
            confidence = "limited"
        else:
            confidence = "supported"
        summary.append(Category(category, outcome, score, assessment, confidence, observed, unassessed))
    outcome = _outcome([item.outcome for item in summary])
    assessment = "abstain" if outcome == "warning" and any(item.assessment == "abstain" for item in summary) else outcome
    return Report(outcome, tuple(summary), tuple(findings), tuple(comparisons), assessment, outcome != "pass")
