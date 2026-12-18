"""Translate the same clearing and clock to five different terminal styles."""

from functools import lru_cache
from math import exp, hypot, sin

from hollow_engine.drawing import NIGHT, blocks, color, encode, mix

from .moonlight import landscape, night_sky
from .scene import (
    FAR,
    FIR,
    GLOW,
    GOLD,
    LICHEN,
    MIST,
    NEEDLE,
    PATINA,
    SHADE,
    SLATE,
    TIMBER,
    Framing,
    paint,
)


@lru_cache(maxsize=3)
def horizon(w, h):
    """A two-sample sky above ridges etched with single-cell hatching."""
    view = Framing(w, h)
    ground, moon = view.ground, view.moon
    samples = [[NIGHT] * w for _ in range(2 * h)]
    for x, y, c, _ in night_sky(w, h * 2, ground * 2, moon):
        samples[y][x] = c
    rows = []
    ridges = view.ridges()
    for y in range(h):
        row = []
        for x, (far, near) in enumerate(ridges):
            if y >= ground:
                c = mix((16, 56, 56), (6, 20, 31), (y - ground + 1) / (h - ground))
                cell = (" ", c, c)
            elif y >= near:
                cell = ("▒" if y == near else "░", (31, 58, 89), (19, 39, 64))
            elif y >= far:
                cell = ("░" if y > far else "▒", (69, 91, 142), (44, 58, 102))
            else:
                cell = ("▀", samples[2 * y][x], samples[2 * y + 1][x])
            row.append(cell)
        rows.append(row)
    return rows


def illuminated(grid, layers, w, h, t, elapsed, lit):
    """Composite the strokes over the sky, preserving even a moving bell's shading."""
    rows = horizon(w, h)
    ground = h - max(2, h // 6)
    light = {}
    for y, materials in enumerate(layers):
        for x, material in enumerate(materials):
            ch, shade = grid[y][x]
            if material == "firefly" or (
                material == "meadow" and shade == GOLD and ch == "."
            ):
                power = 0.68 if ch == "*" else 0.35 + 0.09 * sin(t * 3 + x)
                radius = 4
            elif (
                material == "house"
                and lit
                and shade in (GLOW, GOLD)
                and ch in ("+", "[")
            ):
                power = 0.75 + 0.06 * sin(3 * t + x)
                radius = 6
            else:
                continue
            for j in range(max(0, y - 2), min(h, y + 3)):
                for i in range(max(0, x - radius), min(w, x + radius + 1)):
                    falloff = max(0, 1 - hypot(i - x, 2 * (j - y)) / radius)
                    light[i, j] = max(light.get((i, j), 0), power * falloff**2)

    for y, row in enumerate(grid):
        cells = []
        brass = [x for x, m in enumerate(layers[y]) if m == "bell"]
        for x, (ch, shade) in enumerate(row):
            layer = layers[y][x]
            glyph, upper, bg = rows[y][x]
            if elapsed < (
                0.4 * y / h + 0.35 * x / w
                if glyph == "▀"
                else 0.57 + 0.61 * x / w + 0.35 * y / h
            ):
                glyph, upper, bg = " ", NIGHT, NIGHT
            ink = bytes.fromhex(shade)
            if layer == "sky":
                if ch == " " or glyph != "▀" or max(upper) > 170 or max(bg) > 170:
                    ch, ink = glyph, upper
                else:
                    ink = (244, 250, 226) if shade == MIST else (124, 166, 202)
                    ch = "✧" if ch == "+" else "·"
            elif layer == "firs":
                if shade in (SHADE, FAR):
                    bg = (14, 36, 56)
                    ink = (53, 88, 106) if shade == SHADE else (82, 129, 142)
                else:
                    bg = (6, 30, 40)
                    ink = {
                        NEEDLE: (33, 83, 76),
                        FIR: (57, 138, 121),
                        LICHEN: (109, 192, 153),
                    }[shade]
            elif layer == "house":
                bg = (41, 37, 52) if lit else (22, 30, 51)
                if shade in (FAR, SLATE):
                    ink = (144, 163, 192) if lit else (98, 124, 156)
                if lit and shade in (GOLD, GLOW):
                    bg = (184, 81, 25)
                    ink = (255, 248, 177)
            elif layer == "smoke":
                ink = (150, 165, 189)
            elif layer == "wood":
                bg = (54, 34, 40) if shade != SLATE else (28, 34, 54)
                if shade == TIMBER:
                    ink = (157, 98, 67)
                if shade == LICHEN:
                    bg = (12, 44, 44)
            elif layer == "bell":
                u = (x - brass[0]) / max(1, brass[-1] - brass[0])
                k = 0.11 + 0.2 * u + 0.66 * exp(-28 * (u - 0.68) ** 2)
                if y == ground - 4:
                    k *= 0.65
                bg = mix((69, 32, 25), (219, 133, 36), k)
                ink = (255, 223, 134) if shade != PATINA else (156, 244, 204)
            elif layer == "cord":
                ink = (255, 215, 122)
            elif layer == "meadow" and shade == GOLD:
                bg = (82, 55, 39)
            elif layer == "firefly":
                ch = "✦" if ch == "*" else "·"
                ink = (255, 251, 157)
            if (x, y) in light:
                amount = light[x, y]
                bg = mix(bg, (255, 164, 45), amount)
                if ch == "▀":
                    ink = mix(ink, (255, 164, 45), amount)
            cells.append((ch, ink, bg))
        yield encode(cells)


def art(level, w, h, t, elapsed, rings, lit):
    if level == 5:
        pic = landscape(w, h * 2, lit).frame(t, elapsed, rings)
        for y in range(0, len(pic), 2):
            yield blocks(tuple(pic[y]), tuple(pic[y + 1]))
        return
    layers = [["sky"] * w for _ in range(h)] if level == 4 else None
    grid = paint(w, h, t, elapsed, rings, lit, level, layers=layers)
    if level == 4:
        yield from illuminated(grid, layers, w, h, t, elapsed, lit)
    elif level == 1:
        for row in grid:
            yield color("ffffff") + "".join(ch for ch, _ in row)
    else:
        for row in grid:
            yield encode((ch, bytes.fromhex(c), NIGHT) for ch, c in row)
