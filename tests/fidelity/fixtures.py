"""Deterministic RGB swatches with independently defined textile artwork."""

from PIL import Image


SIDE = 96
GAP = 12
BACKGROUND = (16, 18, 21)
BASE = (61, 89, 71)
GOLD = (220, 175, 84)
BURGUNDY = (142, 35, 82)
BLUE = (42, 85, 180)
REGIONS = ("edge_a", "edge_b", "body", "pallu", "pleat")
POSITIONS = ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1))
BOXES = {
    region: (x * (SIDE + GAP), y * (SIDE + GAP), x * (SIDE + GAP) + SIDE, y * (SIDE + GAP) + SIDE)
    for region, (x, y) in zip(REGIONS, POSITIONS)
}
SPARSE = ((12, 14), (65, 62))
DENSE = tuple((x, y) for y in (9, 34, 59, 78) for x in (9, 34, 59, 78))


def plain(color=BASE):
    return Image.new("RGB", (SIDE, SIDE), color)


def bordered(width, color=GOLD):
    swatch = plain()
    swatch.paste(color, (0, 0, SIDE, width))
    return swatch


def patterned(anchors, *, size=12, background=BASE, color=GOLD):
    swatch = plain(background)
    for x, y in anchors:
        swatch.paste(color, (x, y, x + size, y + size))
    return swatch


def embroidered():
    swatch = plain()
    for y in range(4, SIDE - 4, 8):
        for x in range(4, SIDE - 4, 8):
            swatch.paste(GOLD, (x, y, x + 2, y + 6))
            swatch.paste(GOLD, (x + 2, y + 4, x + 6, y + 6))
    return swatch


def textured():
    swatch = plain()
    thread = (73, 101, 83)
    for y in range(0, SIDE, 6):
        for x in range(0, SIDE, 6):
            swatch.paste(thread, (x, y, x + 3, y + 3))
            swatch.paste(thread, (x + 3, y + 3, x + 6, y + 6))
    return swatch


def pallu_design():
    swatch = plain()
    swatch.paste(BURGUNDY, (8, 8, 31, 88))
    swatch.paste(GOLD, (51, 8, 81, 88))
    swatch.paste(BLUE, (19, 32, 67, 58))
    return swatch


def contrast_panel():
    swatch = plain()
    swatch.paste(BURGUNDY, (0, 0, 32, SIDE))
    swatch.paste(BLUE, (64, 0, SIDE, SIDE))
    return swatch


def canvas(*, background=BACKGROUND, **panels):
    image = Image.new("RGB", (3 * SIDE + 2 * GAP, 2 * SIDE + GAP), background)
    for region in REGIONS:
        image.paste(panels[region] if region in panels else plain(), BOXES[region])
    return image


def reference_cases():
    return {
        "borderless": canvas(),
        "single lower edge": canvas(edge_b=bordered(16)),
        "both edges": canvas(edge_a=bordered(16), edge_b=bordered(16)),
        "asymmetric edges": canvas(edge_a=bordered(10), edge_b=bordered(23, BURGUNDY)),
        "plain body": canvas(edge_a=bordered(14, BURGUNDY), body=plain(), pallu=pallu_design()),
        "sparse motifs": canvas(body=patterned(SPARSE)),
        "dense motifs": canvas(body=patterned(DENSE)),
        "distinctive pallu": canvas(pallu=pallu_design()),
        "contrasting colors": canvas(body=contrast_panel()),
        "subtle texture": canvas(body=textured()),
    }
