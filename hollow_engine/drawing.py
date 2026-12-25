"""Terminal cells, RGB blending and Unicode half blocks."""

from functools import lru_cache
from math import hypot

NIGHT = (18, 23, 35)


def mix(a, b, k):
    k = min(1.0, max(0.0, k))
    # Most blends are RGB tuples. Keep supporting arbitrary channel iterables.
    if type(a) is tuple and type(b) is tuple and len(a) == len(b) == 3:
        return (
            round(a[0] + (b[0] - a[0]) * k),
            round(a[1] + (b[1] - a[1]) * k),
            round(a[2] + (b[2] - a[2]) * k),
        )
    return tuple(round(i + (j - i) * k) for i, j in zip(a, b))


def glow(pic, cx, cy, radius, color, strength):
    for y in range(max(0, cy - radius), min(len(pic), cy + radius + 1)):
        row = pic[y]
        for x in range(max(0, cx - radius), min(len(row), cx + radius + 1)):
            amount = 1 - hypot(x - cx, y - cy) / radius
            if amount > 0:
                row[x] = mix(row[x], color, strength * amount**2)


STYLES = ("Mono", "Ink", "Etching", "Twilight", "Moonlight")


@lru_cache(maxsize=8192)
def ansi(rgb, background=False):
    r, g, b = rgb
    return f"\033[{48 if background else 38};2;{r};{g};{b}m"


def color(code):
    return ansi(bytes.fromhex(code))


def backdrop(level):
    return ansi((0, 0, 0) if level == 1 else NIGHT, True)


class EncodedRow(str):
    """An ANSI string that retains cell boundaries for incremental drawing."""

    __slots__ = ("cells", "left")

    def __new__(cls, text, cells, left=0):
        row = super().__new__(cls, text)
        row.cells = cells
        row.left = left
        return row

    def indented(self, left):
        if not left:
            return self
        return EncodedRow(" " * left + self, self.cells, left)


def encode(cells):
    cells = tuple(cells)
    return EncodedRow(encode_run(cells), cells)


def encode_run(cells):
    out = []
    fg = bg = None
    for symbol, ink, paper in cells:
        if bg != paper:
            out.append(ansi(paper, True))
            bg = paper
        if symbol != " " and ink != fg:
            out.append(ansi(ink))
            fg = ink
        out.append(symbol)
    if bg != NIGHT:
        out.append(backdrop(3))
    return "".join(out)


@lru_cache(maxsize=256)
def blocks(upper, lower):
    return encode((" " if a == b else "▀", a, b) for a, b in zip(upper, lower))


class Canvas:
    """Clipped character drawing. Coordinates start at (0, 0) in the top left."""

    def __init__(self, frame):
        self.width, self.height = frame.width, frame.height
        self.mono = frame.detail == 1
        self.rows = [
            [(" ", (255, 255, 255), NIGHT)] * self.width for _ in range(self.height)
        ]

    def text(self, x, y, text, ink=(240, 235, 209), paper=NIGHT):
        if not 0 <= y < self.height:
            return
        for i, ch in enumerate(text, x):
            if i >= self.width:
                break
            if i >= 0 and ch.isprintable():
                self.rows[y][i] = (ch, ink, paper)

    def sprite(self, x, y, lines, ink=(240, 235, 209), paper=NIGHT):
        for i, line in enumerate(lines, y):
            self.text(x, i, line, ink, paper)

    def __iter__(self):
        for row in self.rows:
            if self.mono:
                yield color("ffffff") + "".join(ch for ch, _, _ in row)
            else:
                yield encode(row)
