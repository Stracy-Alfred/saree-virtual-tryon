"""Bounded garment observations for the Genlook product description."""

from .fidelity.conditioning import ReferenceObservation, build_conditioning_brief


REFERENCE_DESCRIPTION = (
    "Undraped saree in the product photo, for a Nivi drape. "
    "Follow the visible fabric's colours, original borders and pallu, motif placement and scale, "
    "embroidery and texture through the folds. Do not add decoration. "
    "Keep the person's original face, skin tone, pose and body proportions."
)
_COLOURS = frozenset(
    "black white grey cream beige brown red maroon pink magenta orange yellow gold green teal blue indigo purple silver".split()
)
_MOTIFS = frozenset(("tree", "floral", "paisley", "geometric", "striped", "checked", "dotted", "none"))
_BORDERS = frozenset(("present", "absent"))
_OPTIONS = {
    "body_colour": _COLOURS,
    "pallu_colour": _COLOURS,
    "body_motif_colour": _COLOURS,
    "body_motif": _MOTIFS,
    "edge_a_border": _BORDERS,
    "edge_b_border": _BORDERS,
}


def describe_reference_notes(notes):
    """Build a context sentence from choices an operator confirmed in the photo."""
    if type(notes) is not dict or any(
        key not in _OPTIONS or type(value) is not str or value not in _OPTIONS[key]
        for key, value in notes.items()
    ):
        raise ValueError("Choose only the supported saree reference details.")
    motif = notes.get("body_motif")
    motif_colour = notes.get("body_motif_colour")
    if motif_colour and motif in (None, "none"):
        raise ValueError("Choose a visible body motif before selecting its colour.")

    observations = []
    for region in ("body", "pallu"):
        colour = notes.get(f"{region}_colour")
        if colour:
            observations.append(ReferenceObservation(region, "color", "present", colour))
    for region in ("edge_a", "edge_b"):
        border = notes.get(f"{region}_border")
        if border:
            observations.append(ReferenceObservation(
                region, "border", border, "a visible border" if border == "present" else None,
                fully_covered=border == "absent",
            ))
    if motif == "none":
        observations.append(ReferenceObservation("body", "motifs", "absent", fully_covered=True))
    elif motif:
        style = " ".join(part for part in (motif_colour, motif) if part)
        observations.append(ReferenceObservation("body", "motifs", "present", style))
    description = build_conditioning_brief(observations).description
    anchors = [f"Reference edge {edge.upper()} is the long fabric edge on the {side} of the product photo."
               for edge, side in (("a", "left"), ("b", "right")) if f"edge_{edge}_border" in notes]
    if anchors:
        return " ".join((*anchors, description))
    return description
