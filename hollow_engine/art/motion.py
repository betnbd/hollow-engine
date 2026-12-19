"""Continuous weather and small inhabitants, driven only by the frame clock."""

from math import cos, sin

from .model import WINDS
from .surface import rgb
from .terrain import grain


def precipitation(s, e):
    snow = e.kind == "snow"
    wind = WINDS[s.view.scene.environment.wind]
    t = e.clock(s.frame.now)
    for i in range(e.number(s.w * s.h // (48 if snow else 24))):
        speed = (0.6 + grain(i, 4)) * (1.6 if snow else 10)
        y = (s.h * grain(i, 3) + speed * t) % s.h
        x = (
            s.w * grain(i, 2)
            - t * wind * speed * 0.48
            + (1.8 * sin(t + i) if snow else 0)
        ) % s.w
        if s.pixels:
            if snow:
                s.blend(int(x), int(y * 2), (232, 245, 255), 0.45 + 0.5 * grain(i, 4))
            else:
                s.blend(int(x), int(y * 2), (90, 134, 178), 0.48)
                s.blend(int(x), int(y * 2) + 1, (162, 199, 235), 0.72)
        else:
            symbol = ("*" if i % 4 == 1 else ".") if snow else ("/" if wind else "|")
            s.cell(int(x), int(y), symbol, "cce7ff" if snow else "628ab1")


def fog(s, e):
    t = e.clock(s.frame.now)
    _, y = e.anchor(s.w, s.h, 0, s.ground - 4)
    for i in range(e.number(max(4, s.w // 12))):
        x = int((s.w + 21) * grain(i, 9) + 3 * t + cos(t * 0.6 + i)) % (s.w + 21) - 12
        a = y + round(3 * sin(2.5 * i + 0.25 * t))
        for dx in range(-9, 10):
            k = 1 - abs(dx) / 10
            if s.pixels:
                for j in range(-2, 3):
                    s.blend(
                        x + dx, 2 * a + j, (138, 167, 185), 0.26 * k * (1 - abs(j) / 3)
                    )
            elif abs(dx) < 7 and (dx + i) % 8:
                s.cell(x + dx, a, "~" if s.simple else "_..---"[dx % 6], "637489")


def lightning(s, e):
    # One brief fork in the sky. No full-frame flashes.
    t = e.clock(s.frame.now)
    if e.animated and (t + 0.1) % 9 > 0.32:
        return
    x, y = e.anchor(s.w, s.h, s.w // 3, 0)
    for j in range(min(s.h - y, 8)):
        x += -1 if j % 4 < 3 else 2
        if s.pixels:
            s.light(x, 2 * (j + y), 5, "aab6fa", 0.29)
            s.pixel(x, 2 * (j + y), (220, 228, 255))
            s.pixel(x - 1, 2 * (j + y) + 1, (159, 184, 240))
        else:
            s.cell(x, j + y, "/" if j % 4 < 3 else "\\", "dadaff")


def sun(s, e):
    # The upper two styles use a shared sampled sky.
    if s.detail < 4:
        mx, my = s.view.orb(e)
        sprite = (
            [" \\|/ ", "-(*)-", " /|\\ "]
            if s.simple
            else ["   \\ | /", "  .-'''-.", "--(  *  )--", "  '-...-'", "   / | \\"]
        )
        for j, line in enumerate(sprite):
            s.text(
                mx - len(sprite[1]) // 2, my // 2 - len(sprite) // 2 + j, line, "ffda7f"
            )


def motes(s, e):
    t = e.clock(s.frame.now)
    x, y = e.anchor(s.w, s.h, s.w // 2, s.h // 2)
    spread = s.w if e.position == "auto" else 24
    for i in range(e.number(max(4, s.w // 6))):
        u = x + round(
            (spread * grain(i, 5) + 2 * sin(t * 0.4 + i)) % spread - spread / 2
        )
        v = y + round(s.h * 0.27 * sin(grain(i, 83) * 10 + 0.19 * t))
        k = 0.5 + 0.5 * cos(t * 1.7 + 6.1 * i)
        if k < 0.2:
            continue
        if s.pixels:
            s.light(u, v * 2, 4, "45cfcb", k * 0.54)
            s.blend(u, v * 2, (159, 255, 250), k)
        else:
            s.cell(
                u,
                v,
                "*" if k > 0.87 else ".",
                "99f4de" if k > 0.65 else "479caa",
                "215b64" if k > 0.85 else None,
            )


def flame(s, e):
    x, y = e.anchor(s.w, s.h, s.w // 2, s.ground - 1)
    t = e.clock(s.frame.now)
    for i in range(e.number(5)):
        dx = round(2.3 * sin(i * 3.8))
        k = round(2 + 1.5 * sin(t * 5 + i))
        for j in range(k + 1):
            v = y - j
            if s.pixels:
                s.pixel(x + dx, 2 * v, rgb("ffce6a" if j < 2 else "fe6b37"))
                s.pixel(x + dx, 2 * v + 1, rgb("ff9638" if j else "ffebb3"))
            else:
                s.cell(
                    x + dx,
                    v,
                    "()^"[int((i + t * 5 + j) % 3)],
                    "ffca73" if j < 2 else "ec7942",
                    "ae421d",
                )
    s.light(x, y * 2 - 2, 10, "ff9948", 0.7 + 0.12 * sin(t * 5))


def small(s, x, y, lines, shade):
    for j, line in enumerate(lines):
        for i, ch in enumerate(line):
            if ch == " ":
                continue
            if s.pixels:
                s.pixel(x + i, 2 * (y + j) + (ch in "._/"), rgb(shade))
                if ch in "|o#":
                    s.pixel(x + i, 2 * (y + j) + 1, rgb(shade))
            else:
                s.cell(x + i, y + j, ch, shade)


def flock(s, e):
    t = e.clock(s.frame.now)
    bats = e.kind == "bats"
    x, y = e.anchor(s.w, s.h, s.w // 4, s.h // 5)
    for i in range(e.number(4)):
        a = int(x + i * 6 + t * (3 + i * 0.3)) % (s.w + 5) - 3
        b = y + round((1.3 if bats else 0.6) * sin(1.6 * t + i)) + i % 3
        raised = sin(t * (7 if bats else 4) + i) > 0
        line = ("^v^" if raised else "v^v") if bats else ("\\_/" if raised else "_v_")
        small(s, a, b, [line], "9e86b5" if bats else "e0d7c1")


def spider(s, e):
    t = e.clock(s.frame.now)
    x, b = e.anchor(s.w, s.h, s.w // 5, s.h // 2)
    y = max(0, b + round(2 * sin(t * 0.75)))
    for i in range(y):
        if s.pixels:
            s.blend(x, 2 * i, (193, 194, 214), 0.5)
        else:
            s.cell(x, i, "|", "62687e")
    small(s, x - 2, y, ["/oOo\\" if sin(4 * t) > 0 else "\\oOo/"], "a38fa2")


def deer(s, e):
    t = e.clock(s.frame.now)
    x, b = e.anchor(s.w, s.h, s.w // 2, s.ground - 1)
    x += round(s.w * 0.11 * sin(0.27 * t))
    line = " |  /  |" if sin(t * 3) > 0.2 else " /  |  /"
    small(
        s,
        x - 5,
        b - 4,
        ["        \\/", "       /o)", " .----/ /", "'|_____/ ", line],
        "cf9660",
    )
    if s.pixels:
        for j in range(4):
            for i in range(2, 7):
                s.pixel(
                    x - 5 + i,
                    (b - 2) * 2 + j,
                    (156, 91, 59) if j < 3 else (199, 137, 79),
                )


MOTION = {
    "rain": precipitation,
    "snow": precipitation,
    "fog": fog,
    "lightning": lightning,
    "sun": sun,
    "motes": motes,
    "flame": flame,
    "bats": flock,
    "birds": flock,
    "spider": spider,
    "deer": deer,
}
