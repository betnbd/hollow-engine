"""Procedural backdrops, water, and vegetation. No frame-to-frame random state."""

from functools import lru_cache
from math import cos, exp, sin

from ..drawing import mix
from .model import DENSITY, WINDS
from .surface import rgb


def grain(x, y):
    n = (x * 2654435761 + y * 19349663) & 0xFFFFFFFF
    return ((n ^ (n >> 13)) * 1274126177 & 65535) / 65535


@lru_cache(maxsize=12)
def boards(w, h, floor, pixels, bright):
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            beam = min(x, w - 1 - x) < 4 or y < 3 or y in (floor, floor - 1)
            gap = (x % 7 == 0 or y % 12 == 2) if y < floor else (y - floor) % 4 == 0
            v = (
                0.05
                + 0.16 * grain(x // 7, y // 12)
                + 0.11 * grain(x, y)
                + 0.035 * sin(y * 0.3 + x * 4)
            )
            if beam:
                v = 0.32 + 0.11 * grain(x, y)
            if gap:
                v *= 0.32
            v += (0.3 if bright else 0.11) * (1 - abs(x - w * 0.5) / w) * (y / h)
            col = mix((13, 14, 31), (143, 80, 56), v)
            row.append(col if pixels else bytes(col).hex())
        rows.append(row)
    return rows


def wall(s, e):
    samples = (
        boards(s.w, s.h * 2, s.ground * 2, s.pixels, e.lit) if s.detail >= 4 else None
    )
    age = s.frame.elapsed - e.start
    for y in range(s.h):
        for x in range(s.w):
            if age < 0.32 * x / s.w + 0.15 * y / s.h:
                continue
            if s.pixels:
                s.pixel(x, 2 * y, samples[2 * y][x])
                s.pixel(x, 2 * y + 1, samples[2 * y + 1][x])
                continue
            ch = " "
            if x in (1, 3, s.w - 4, s.w - 2):
                ch = "|"
            elif y in (0, 1, s.ground):
                ch = "=" if y in (0, s.ground) else "-"
            elif y > s.ground:
                if (x + y * 9) % 28 == 0:
                    ch = "/"
                elif (x + 3 * y) % 9 == 0 and not s.simple:
                    ch = "_"
            elif not s.simple:
                if x % 14 == 0:
                    ch = "|" if y % 4 else ":"
                elif y % 6 == 1:
                    ch = "-"
                elif grain(x, y) > 0.972:
                    ch = "."
            ink = "976451" if ch == "=" else "56414b"
            s.cell(x, y, ch, ink, samples[2 * y][x] if samples else None)


def stairs(s, e):
    cx, base = e.anchor(s.w, s.h, s.w // 2, s.ground - 1)
    # A narrow arch frames the vanishing point. Each tread grows toward us.
    height = max(6, min(base, 13))
    for j in range(height):
        if s.frame.elapsed - e.start < j * 0.04:
            break
        depth = j / (height - 1)
        y = base - height + 1 + j
        width = round(3 + depth * 6)
        center = cx + round((1 - depth) * 3)
        for dx in range(-width - 1, width + 2):
            x = center + dx
            side = abs(dx) >= width
            if j == 0 and abs(dx) > 2:
                continue
            if side or j == 0:
                top = (90, 90, 114) if j % 3 == 1 else (65, 65, 90)
                bottom = (54, 51, 77)
                ch = "_" if j == 0 else ("/" if dx < 0 else "\\")
            elif j < height * 0.3:
                top = bottom = (10, 11, 23)
                ch = " "
            else:
                top = mix(
                    (27, 32, 55), (105, 103, 117), depth * (0.74 + 0.25 * grain(x, y))
                )
                bottom = mix((13, 13, 28), (46, 43, 60), depth)
                ch = "_" if s.simple or abs(dx) % 6 else "."
            if s.pixels:
                s.pixel(x, 2 * y, top)
                s.pixel(x, 2 * y + 1, bottom)
            else:
                s.cell(x, y, ch, "9d92a0" if side else "6e7188", bytes(bottom).hex())


def ceiling(w, h, x):
    # Several overlapping mineral veils, with a large opening in the middle.
    edge = abs(2 * x / w - 1)
    return int(
        h
        * (
            0.06
            + 0.18 * edge**3
            + 0.07 * grain(x // 3, 7)
            + 0.11 * grain(x, 81) ** 4
            + 0.04 * sin(0.17 * x)
        )
    )


@lru_cache(maxsize=8)
def rock(w, h, lit):
    rows = []
    for x in range(w):
        tip = ceiling(w, h, x)
        column = []
        for y in range(h):
            edge = min(x, w - 1 - x) / w
            v = y / h
            wall = edge < 0.055 + 0.22 * abs(v - 0.58) ** 2 + 0.018 * cos(
                y * 0.4
            ) + 0.021 * grain(x, 5)
            if y <= tip or wall:
                k = 0.08 + 0.18 * grain(x, y // 9) + 0.09 * grain(x, y)
                if y == tip or (wall and edge > 0.065):
                    k += 0.22
                c = mix((9, 7, 23), (71, 90, 143), k)
            else:
                horizon = exp(-6 * abs(0.76 - v))
                strand = (
                    0.32
                    + 0.32 * sin(0.12 * x + 0.42 * sin(y * 0.07))
                    + grain(x // 2, y // 7) * 0.4
                )
                c = mix(
                    (10, 8, 29),
                    (26, 91, 100) if lit else (44, 48, 80),
                    horizon * (0.45 + 0.5 * strand),
                )
                if v < 0.57 - 0.16 * grain(x // 4, 22) and x % 5 < 2:
                    c = mix(c, (30, 24, 48), 0.48)
            column.append(c)
        rows.append(column)
    return rows


def cavern(s, e):
    samples = rock(s.w, 2 * s.h, e.lit) if s.detail >= 4 else None
    for x in range(s.w):
        tip = ceiling(s.w, s.h, x)
        if s.frame.elapsed - e.start < x / s.w * 0.45:
            continue
        for y in range(s.h):
            if s.pixels:
                s.pixel(x, 2 * y, samples[x][2 * y])
                s.pixel(x, 2 * y + 1, samples[x][2 * y + 1])
                continue
            edge = min(x, s.w - x - 1)
            ch = " "
            shade = "455477"
            if y == tip:
                ch = "v" if x % 3 else "\\"
                shade = "758aa2"
            elif y < tip and not s.simple:
                ch = "|: ./"[(x * 3 + y // 2) % 5]
            elif edge < 2 + int(2 * (1 + sin(y * 0.8))):
                ch = "|/"[y % 2] if x < s.w // 2 else "\\|"[y % 2]
            elif y > tip and not s.simple and grain(x, y) > 0.987:
                ch = "."
                shade = "71b6bc"
            s.cell(
                x, y, ch, shade, bytes(samples[x][2 * y + 1]).hex() if samples else None
            )


def water(s, e):
    river = e.kind == "river"
    cx, bank = e.anchor(s.w, s.h, s.w // 2, round(s.h * (0.57 if river else 0.64)))
    t = e.clock(s.frame.now)
    c = "a4fff1" if e.lit else "8baccd"
    base = rgb("139398" if e.lit else "365678")
    highlight = rgb(c)
    for y in range(max(0, bank), s.h):
        v = (y - bank) / max(1, s.h - bank)
        if s.frame.elapsed - e.start < v * 0.33:
            break
        center = cx + round(s.w * 0.12 * sin(5 * v + 1)) if river else cx
        half = round(s.w * (0.07 + v * 0.17)) if river else s.w
        for x in range(max(0, center - half), min(s.w, center + half + 1)):
            dx = x - center
            ripple = sin(0.38 * x + 2.4 * y + 1.7 * t) + 0.6 * sin(
                0.9 * x - 3.7 * y - 0.8 * t
            )
            stripe = exp(-abs(dx) / (s.w * 0.22)) * max(0, ripple) * 0.5
            if s.pixels:
                a = mix((6, 21, 44), base, 0.32 + 0.35 * (1 - v) + 0.15 * ripple)
                noise = grain(x, y)
                tint = mix(a, highlight, stripe * (0.5 + 0.5 * noise)) if stripe else a
                s.pixel(x, y * 2, tint)
                s.pixel(x, y * 2 + 1, mix(a, (10, 17, 36), 0.18 + 0.26 * noise))
            else:
                ch = " "
                if ripple > 1.24 or (stripe > 0.22 and not s.simple):
                    ch = "~" if x % 3 else "_"
                if y == bank and (x % 6 < 4 or river):
                    ch = "-"
                if river and abs(dx) == half:
                    ch = "." if s.simple else "/"
                bg = (
                    bytes(
                        mix(
                            (6, 21, 44),
                            base,
                            0.32 + 0.25 * (1 - v) + 0.13 * ripple,
                        )
                    ).hex()
                    if s.detail == 4
                    else None
                )
                s.cell(x, y, ch, c if stripe > 0.24 else "53719b", bg)


def hills(s, e):
    _, base = e.anchor(s.w, s.h, s.w // 2, s.h // 2)
    for x in range(s.w):
        if s.frame.elapsed - e.start < x / s.w * 0.46:
            continue
        y = base + round(0.13 * s.h * sin(0.12 * x) + 0.045 * s.h * cos(0.26 * x))
        for j in range(y, s.ground):
            if s.pixels:
                c = mix((29, 71, 85), (11, 39, 54), (j - y) / max(1, s.ground - y))
                s.pixel(x, 2 * j, c)
                s.pixel(x, 2 * j + 1, c)
            else:
                s.cell(x, j, "_" if j == y else " ", "659996", "193c4a")


def oak(s, e):
    cx, bottom = e.anchor(s.w, s.h, s.w // 2, s.ground - 1)
    height = max(8, round(s.ground * 0.86))
    crown = bottom - round(height * 0.7)
    t = e.clock(s.frame.now) * WINDS[s.view.scene.environment.wind]
    # A crooked, split bole with branches ending inside the crown.
    age = s.frame.elapsed - e.start
    for j in range(height):
        if j * 0.025 > age:
            break
        y = bottom - j
        x = cx + round(1.1 * sin(j * 0.55))
        radius = 2 if j < 2 else 1
        for dx in range(-radius, radius + 1):
            if s.pixels:
                for k in (0, 1):
                    s.pixel(
                        x + dx, 2 * y + k, (109, 66, 48) if dx < 0 else (64, 42, 46)
                    )
            else:
                s.cell(
                    x + dx,
                    y,
                    "|" if dx else ":" if not s.simple else " ",
                    "90614a",
                    "37222d",
                )
        if height * 0.37 <= j <= height * 0.70:
            for side in (-1, 1):
                dx = round((j - height * 0.37) * 1.3) * side
                if s.pixels:
                    s.pixel(cx + dx, 2 * y, (89, 57, 38))
                    s.pixel(cx + dx, 2 * y + 1, (89, 57, 38))
                else:
                    s.cell(cx + dx, y, "\\" if side < 0 else "/", "af7952")
    r = min(16, height * 0.72)
    for dx in range(-round(r), round(r) + 1):
        for dy in range(-round(r * 0.52), round(r * 0.52) + 1):
            d = (dx / r) ** 2 + (2 * dy / r) ** 2
            n = grain(dx, dy)
            if (
                d > 0.65 + 0.36 * n
                or (n > 0.84 * DENSITY[e.density] and d > 0.42)
                or age < 0.25 + 0.23 * d
            ):
                continue
            x = cx + dx + round(0.55 * sin(t + dy)) * (d > 0.6)
            y = crown + dy
            if s.pixels:
                k = 0.14 + 0.33 * n + 0.3 * max(0, -dy / r)
                s.pixel(x, 2 * y, mix((9, 38, 51), (94, 170, 113), k))
                s.pixel(x, 2 * y + 1, mix((8, 26, 39), (58, 109, 76), k))
            else:
                char = "(" if dx < 0 else ")"
                if d < 0.52:
                    char = " " if s.simple else "v:'.o"[int(n * 4.99)]
                s.cell(x, y, char, "629b7c" if n > 0.46 else "33635a", "102f35")


TERRAIN = {
    "wall": wall,
    "stairs": stairs,
    "cavern": cavern,
    "hills": hills,
    "river": water,
    "lake": water,
    "oak": oak,
}
