"""Hand-drawn sprites and time-based motion for the clearing. All coordinates are cells."""

from math import cos, sin
from random import Random

SKY, FAR, FIR, LEAF, MIST = "121723", "455477", "397276", "73b69f", "92aec6"
BARK, COPPER, GOLD, GLOW, PAPER = "a57760", "dc985d", "ffca73", "fff2b2", "e3e3d7"

# The closest surfaces catch the pale light from the right.
SHADE, NEEDLE, LICHEN = "334460", "265459", "50958a"
SLATE, TIMBER, PATINA = "7088a5", "775459", "95c2a5"

MOON = r"""
   _..._
 .'  .-'
/   /
|   \
 '.  '._
   '---'
""".strip("\n").splitlines()

BELL = r"""
   .-^-.
  /'   :\
  | // :|
 /_.---._\
'==-----=='
""".strip("\n").splitlines()

CABIN = r"""
    /\     []
   /  \____||_
  /_<>_\_/_/_/\
  | [] | [] |:|
  |____|____|_|
""".strip("\n").splitlines()

LODGE = r"""
      /\        _T_
     /  \_______|:|_
    / () \_/__/__/__\
   /______\__/__/____\
   | [+]  | [+] .--. |
   | .  . |  .  | o| |
   |______|_____|__|_|
""".strip("\n").splitlines()


class Framing:
    """Scene anchors in terminal cells. Half blocks double only the vertical samples."""

    post = 9
    radius = max(map(len, BELL)) // 2

    def __init__(self, width, height, simple=False):
        self.width, self.height, self.simple = width, height, simple
        self.ground = height - max(2, height // 6)
        self.center = width // 2 - 3
        self.top = self.ground - 10
        self.large = not simple and width >= 84 and height >= 17
        self.house = LODGE if self.large else CABIN
        self.span = max(map(len, self.house))
        self.hut = min(width - self.span - 2, self.center + max(13, width // 6))
        self.roof = self.ground - len(self.house)
        # The half-block sky needs a precise elevation even within a cell.
        self.moon = (
            max(round(width * 0.66), width // 2 + 12),
            max(3, round(height * 0.33) - (width < 72)),
        )

    def trees(self):
        w = self.width
        trees = (
            [(w // 5, 0.68), (w // 16, 0.91)]
            if self.simple
            else [(w // 4, 0.63), (w // 7, 0.84), (1, 1.12)]
        )
        for side in (0, 1):
            for offset, size in trees:
                x = w - 1 - offset if side else offset
                yield (
                    x,
                    int(self.ground * size) + (side if offset == w // 4 else 0),
                    offset,
                )

    def fireflies(self, t):
        for i in range(self.width // (24 if self.simple else 8)):
            x = round((i * 37.1 + 3 * sin(i + t * 0.38)) % self.width)
            y = self.ground - 2 + round(1.6 * cos(t * 0.61 + i * 4))
            brightness = sin(t * 1.7 + i * 7)
            if (
                abs(x - self.center) > 11
                and brightness > 0.24
                and (x < self.hut or x > self.hut + self.span)
            ):
                yield x, y, brightness, 3.5 + i * 0.045

    def path(self, depth):
        return self.hut + (17 if self.large else 13) - 2 * depth

    def ridges(self):
        h = self.height
        return [
            (
                round(h * (0.485 + 0.067 * sin(0.183 * x) + 0.034 * sin(0.435 * x))),
                round(h * (0.63 + 0.06 * sin(0.172 * x + 2) + 0.025 * sin(0.35 * x))),
            )
            for x in range(self.width)
        ]


def bell_swing(t, rings):
    return sum(
        sin(7 * (t - hit)) * max(0, 1 - (t - hit) / 2.1)
        for hit in rings
        if hit <= t < hit + 2.1
    )


def paint(width, height, t, elapsed, rings, lit, detail=3, *, layers=None):
    """Return character/color pairs. Recompose each frame so resizing is harmless."""
    grid = [[(" ", SKY)] * width for _ in range(height)]
    simple = detail < 3
    view = Framing(width, height, simple)
    ground, center = view.ground, view.center
    rng = Random(813)
    swing = bell_swing(t, rings)

    # Twilight needs the material behind each stroke, including interior spaces.
    layer = "sky"

    def put(x, y, text, color, reveal=0):
        if not 0 <= y < height:
            return
        for j, ch in enumerate(text):
            i = x + j
            if 0 <= i < width:
                if layers is not None:
                    if elapsed < reveal:
                        continue
                    if (
                        layer in ("bell", "wood", "house")
                        and ch == " "
                        and (
                            layer == "wood"
                            or j < len(text) - len(text.lstrip())
                            or j >= len(text.rstrip())
                        )
                    ):
                        continue
                    layers[y][i] = layer
                grid[y][i] = (ch, color) if elapsed >= reveal else (" ", SKY)

    def sprite(x, y, rows, color, start, step=0.05):
        for k, row in enumerate(rows):
            put(x, y + k, row, color, start + k * step)

    for _ in range(width * height // (96 if simple else 26)):
        x, y = rng.randrange(width), rng.randrange(max(1, ground - 3))
        bright = sin(t * 1.2 + x * 7 + y * 4)
        put(
            x,
            y,
            "+" if bright > 0.97 else ".",
            MIST if bright > 0.64 else FAR,
            x / width,
        )
    if detail != 4:
        sprite(
            width * 2 // 3,
            0,
            MOON if height >= 17 else [" .-", "(  ", " '-"],
            GLOW,
            0.15,
        )

        # Long, low clouds leave negative space around the moon.
        if not simple and height >= 18:
            sprite(width // 4, 1, ["     .--._", "_.-''     '---.._"], SHADE, 0.42)
            if width >= 102:
                put(width // 2 - 1, 4, "  _..--'~~'--.._", SHADE, 0.85)

        # Trace the ridge instead of scattering unrelated marks along it.
        last = None
        for x in range(0 if simple else width):
            y = (
                ground
                - 3
                - round(
                    (ground - 5) * (0.32 + 0.14 * cos(x * 0.19) + 0.08 * sin(0.33 * x))
                )
            )
            if last is not None:
                y = max(last - 1, min(last + 1, y))
            stroke = "_" if last is None or last == y else ("/" if y < last else "\\")
            put(x, y, stroke, SHADE, 0.45 + x / width)
            last = y

    layer = "firs"
    for x in range(1, 0 if simple else width, 4):
        tip = ground - rng.randrange(2, 5)
        for y in range(tip, ground):
            put(x - 1, y, " ^ " if y == tip else "/|\\", FAR, 0.65 + x / width)

    def pine(x, base, size, color, start):
        # Each bough fans out and ends with a skirt of trailing needles.
        edge = LICHEN if color == FIR else FAR
        shadow = NEEDLE if color == FIR else SHADE
        for j in range(size):
            y = base - size + j
            at = start + j * 0.04
            if simple:
                if j >= size - 2:
                    put(x, y, "|", color, at)
                else:
                    n = min(7, j // 3 + j % 3)
                    put(
                        x - n,
                        y,
                        "/" + " " * (2 * n - 1) + "\\" if n else "^",
                        color,
                        at,
                    )
                continue
            if j >= size - 2:
                put(x - 1, y, "/|\\" if j == size - 1 else "|||", shadow, at)
            elif j == 0:
                put(x, y, "^", edge, at)
            else:
                radius = min(10, (j - 1) // 3 + (j - 1) % 3 + 1)
                skirt = j % 3 == 0 or j == size - 3
                put(x - radius, y, " " * (2 * radius + 1), shadow, at)
                for k in range(1, radius + 1):
                    left, right = ("/", "\\") if (radius - k) % 3 == 0 else ("'", "'")
                    if skirt and k < radius:
                        left, right = ("_", "_") if k % 2 == 0 else ("/", "\\")
                    elif k < radius and k % 2 == 0:
                        continue
                    put(x - k, y, left, shadow if k < radius else color, at)
                    put(x + k, y, right, edge if k == radius else color, at)
                put(x, y, "|" if not skirt else "^", color, at)

    for x, size, offset in view.trees():
        pine(
            x, ground, size, FIR if offset != width // 4 else FAR, 0.7 + offset * 0.018
        )

    large, house, hut, roof = (
        view.large,
        view.house,
        view.hut,
        view.roof,
    )
    layer = "house"
    sprite(hut, roof, house, SLATE if lit else FAR, 1.48)
    windows = (5, 12) if large else (4, 9)
    window_y = ground - (3 if large else 2)
    for offset in windows:
        light = GLOW if sin(t * 3 + offset) > 0.3 else GOLD
        put(
            hut + offset,
            window_y,
            "**" if lit and simple else "[+]" if large else "[]",
            light if lit else SLATE,
            1.72,
        )
    if large:
        put(hut + 6, roof + 2, "()", COPPER if lit else SLATE, 1.6)
        put(hut + 16, roof + 4, ".--.", BARK if lit else SLATE, 1.7)
    layer = "smoke"
    if lit:
        for i in range(min(6, roof)):
            put(
                hut + (17 if large else 12) + round(1.2 * sin(i * 0.9 - t)),
                roof - 1 - i,
                "~" if i % 2 else ".",
                MIST if i < 3 else FAR,
            )

    layer = "meadow"
    for y in range(ground, height):
        for x in range(width):
            wind = sin(0.21 * x - 2 * t + 0.34 * y)
            blade = "\\" if wind < -0.52 else "/" if wind > 0.52 else "|"
            c = rng.choice([" ", ".", ",", "'", blade, blade, " ", " ", " "])
            if simple and (x * 7 + y * 3) % 5:
                continue
            put(x, y, c, rng.choice([FIR, LEAF, FIR]), 1.28 + x / width * 0.7)
        if lit:
            d = y - ground
            path = view.path(d)
            put(path - d, y, "." + " " * (2 * d) + ".", GOLD)

    # Tufts of moonlit flowers and little caps at the forest edge.
    if not simple and height >= 16:
        for pos in (width // 7, center - 5, width - 4):
            put(pos - 1, height - 2, ".*.", MIST, 1.95)
            put(pos - 1, height - 1, r"\|/", LEAF, 2.0)
    if not simple and height >= 21:
        put(center - 16, ground + 1, ",-, .^.", COPPER, 1.99)
        put(center - 16, ground + 2, " |   | ", LICHEN, 2.08)

    # Trestle. The bell pivots below a fixed iron hanger.
    layer = "wood"
    top = view.top
    for y in range(top + 1, ground):
        if elapsed >= 2.4 + 0.045 * (y - top):
            put(center - 9, y, "||" + " " * 17 + "||", BARK)
    if simple:
        put(center - 11, top, "+" + "-" * 21 + "+", BARK, 2.24)
    else:
        put(center - 11, top, "[=o=====-==+==-=====o=]", COPPER, 2.24)
        for side in (-1, 1):
            post = center + side * view.post
            for j in range(2, 9):
                put(post, top + j, ":" if j in (3, 6) else "|", TIMBER, 2.4 + 0.045 * j)
            put(post - 1, ground - 2, "[=]", BARK, 2.9)
            put(post - 2, ground - 1, "(_._)", SLATE, 2.95)
        for i, leaf in enumerate(("v.", "';v", " :", "v;", " '")):
            put(center - 11, top + 2 + i, leaf, LICHEN, 2.85 + 0.07 * i)
    put(center - 9, top + 1, r"||\      [O]      /||", COPPER, 2.48)
    put(center - 6, top + 2, "\\", BARK, 2.55)
    put(center + 6, top + 2, "/", BARK, 2.55)
    layer = "bell"
    for k, line in enumerate(BELL):
        dx = round(0.46 * (k + 1) * swing)
        reveal = 2.68 + 0.095 * k
        if simple:
            line = line.replace(":", " ").replace("=", "-")
        put(
            center - view.radius + dx,
            top + 2 + k,
            line,
            GOLD if k != 4 else COPPER,
            reveal,
        )
        if not simple and k in (1, 2):
            put(center + 2 + dx, top + 2 + k, ":", COPPER, reveal)
        if k == 2:
            put(center - 1 + dx, top + 2 + k, "//", PATINA, reveal)
        if k == 3:
            put(center - 1 + dx, top + 2 + k, "---", GLOW, reveal)
    layer = "cord"
    shift = round(swing * 2.4)
    put(center + shift, top + 7, "o", GLOW, 3.15)
    put(center + shift, top + 8, "|", COPPER, 3.25)
    put(center + shift, top + 9, "O", GOLD, 3.34)
    for hit in rings:
        age = t - hit
        if 0 <= age < 0.85:
            for side in (-1, 1):
                x = center + side * int(7 + age * width * 0.56)
                put(x, top + 5, "(" if side < 0 else ")", GLOW if age < 0.35 else MIST)

    layer = "firefly"
    for x, y, brightness, at in view.fireflies(t):
        put(x, y, "*" if brightness > 0.94 else ".", GOLD, at)
    return grid
