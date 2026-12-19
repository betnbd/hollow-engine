"""Line art, from sparse ASCII to the material pass for Twilight."""

from math import cos, sin
from random import Random

from .model import BELL, DENSITY, WINDS, Framing, bell_swing
from .surface import Surface, draw_extra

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


def paint(scene, frame, cues, layers=None):
    """Compose strokes in depth order. Material names also carry Twilight lighting."""
    width, height, detail, elapsed = (
        frame.width,
        frame.height,
        frame.detail,
        frame.elapsed,
    )
    grid = [[(" ", SKY)] * width for _ in range(height)]
    simple = detail < 3
    view = Framing(width, height, scene, simple)
    ground, center = view.ground, view.center
    rng = Random(813)
    wind_speed = WINDS[scene.environment.wind]

    def put(x, y, text, color, reveal=0):
        reveal += element.start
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
                    material = (
                        "lit_house" if layer == "house" and element.lit else layer
                    )
                    if not element.animated and material in (
                        "lit_house",
                        "meadow",
                        "firefly",
                    ):
                        material = "still_" + material
                    layers[y][i] = material
                grid[y][i] = (ch, color) if elapsed >= reveal else (" ", SKY)

    def sprite(x, y, rows, color, start, step=0.05):
        for k, row in enumerate(rows):
            put(x, y + k, row, color, start + k * step)

    def stars():
        for _ in range(element.number(width * height // (96 if simple else 26))):
            x, y = rng.randrange(width), rng.randrange(max(1, ground - 3))
            bright = sin(t * 1.2 + x * 7 + y * 4)
            put(
                x,
                y,
                "+" if bright > 0.97 else ".",
                MIST if bright > 0.64 else FAR,
                x / width,
            )

    def moon():
        if detail == 4:
            return
        rows = MOON if height >= 17 else [" .-", "(  ", " '-"]
        if element.position == "auto":
            x, y = element.anchor(width, height, width * 2 // 3, 0)
        else:
            x, y = view.orb(element)
            x -= max(map(len, rows)) // 2
            y = y // 2 - len(rows) // 2
        sprite(x, y, rows, GLOW, 0.15)

    def clouds():
        if detail == 4:
            return
        x, y = element.anchor(width, height, width // 4 + 8, 1)
        drift = round(3 * sin(t * 0.19 * wind_speed))
        sprite(x - 8 + drift, y, ["     .--._", "_.-''     '---.._"], SHADE, 0.42)
        if width >= 102 and element.position == "auto":
            put(width // 2 - 1 + drift, 4, "  _..--'~~'--.._", SHADE, 0.85)

    def mountains():
        if detail == 4:
            return
        # Trace the ridge instead of scattering unrelated marks along it.
        last = None
        for x in range(width):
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

    def pines():
        if not simple and element.kind == "pines" and element.position == "auto":
            step = round(4 / DENSITY[element.density])
            for x in range(1, width, step):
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
                        left, right = (
                            ("/", "\\") if (radius - k) % 3 == 0 else ("'", "'")
                        )
                        if skirt and k < radius:
                            left, right = ("_", "_") if k % 2 == 0 else ("/", "\\")
                        elif k < radius and k % 2 == 0:
                            continue
                        put(x - k, y, left, shadow if k < radius else color, at)
                        put(x + k, y, right, edge if k == radius else color, at)
                    put(x, y, "|" if not skirt else "^", color, at)

        for x, base, size, offset in view.trees(element):
            pine(
                x,
                base,
                size,
                FIR if offset != width // 4 else FAR,
                0.7 + offset * 0.018,
            )

    def cottage():
        large, house, lit = view.large, view.house, element.lit
        hut, roof = view.cottage(element)
        ground = roof + len(house)
        sprite(hut, roof, house, SLATE if lit else FAR, 0.08)
        windows = (5, 12) if large else (4, 9)
        window_y = ground - (3 if large else 2)
        for offset in windows:
            light = GLOW if sin(t * 3 + offset) > 0.3 else GOLD
            put(
                hut + offset,
                window_y,
                "**" if lit and simple else "[+]" if large else "[]",
                light if lit else SLATE,
                0.32,
            )
        if large:
            put(hut + 6, roof + 2, "()", COPPER if lit else SLATE, 0.2)
            put(hut + 16, roof + 4, ".--.", BARK if lit else SLATE, 0.3)

    def smoke():
        hut, roof, large = view.hut, view.roof, view.large
        x = hut + (17 if large else 12)
        if not scene.find("cottage"):
            x, roof = width // 2, ground
        x, roof = element.anchor(width, height, x, roof)
        for i in range(min(element.number(6), roof)):
            put(
                x + round(1.2 * wind_speed * sin(i * 0.9 - t)),
                roof - 1 - i,
                "~" if i % 2 else ".",
                MIST if i < 3 else FAR,
            )

    def grass():
        for y in range(ground, height):
            for x in range(width):
                wind = sin(0.21 * x - 2 * t * wind_speed + 0.34 * y)
                blade = "\\" if wind < -0.52 else "/" if wind > 0.52 else "|"
                c = rng.choice([" ", ".", ",", "'", blade, blade, " ", " ", " "])
                if simple and (x * 7 + y * 3) % 5:
                    continue
                if element.density == "sparse" and (x + y) % 2:
                    continue
                if element.density == "dense" and c == " ":
                    c = blade
                put(x, y, c, rng.choice([FIR, LEAF, FIR]), 1.28 + x / width * 0.7)

    def path():
        for y in range(ground, height):
            d = y - ground
            x = view.path(d, element)
            put(x - d, y, "." + " " * (2 * d) + ".", GOLD if element.lit else BARK)

    def flowers():
        if element.position != "auto" or element.count or height < 16 or simple:
            cx, cy = element.anchor(width, height, width // 2, height - 1)
            count = element.number(1 if element.position != "auto" else 3)
            for i in range(count):
                x = round(cx + (i - (count - 1) / 2) * min(8, width / count))
                put(x - 1, cy - 1, ".*.", MIST)
                put(x - 1, cy, r"\|/", LEAF)
            return
        # Tufts of moonlit flowers and little caps at the forest edge.
        if not simple and height >= 16:
            for pos in (width // 7, center - 5, width - 4):
                put(pos - 1, height - 2, ".*.", MIST, 1.95)
                put(pos - 1, height - 1, r"\|/", LEAF, 2.0)
        if not simple and height >= 21:
            put(center - 16, ground + 1, ",-, .^.", COPPER, 1.99)
            put(center - 16, ground + 2, " |   | ", LICHEN, 2.08)

    def bell():
        nonlocal layer
        center, top = view.bell(element)
        ground = top + 10
        rings = cues.get(element.object_id, ()) if element.animated else ()
        swing = bell_swing(t, rings)
        # Trestle. The bell pivots below a fixed iron hanger.
        layer = "wood"
        for y in range(top + 1, ground):
            if elapsed - element.start >= 0.15 + 0.045 * (y - top):
                put(center - 9, y, "||" + " " * 17 + "||", BARK)
        if simple:
            put(center - 11, top, "+" + "-" * 21 + "+", BARK, 0.0)
        else:
            put(center - 11, top, "[=o=====-==+==-=====o=]", COPPER, 0.0)
            for side in (-1, 1):
                post = center + side * view.post
                for j in range(2, 9):
                    put(
                        post,
                        top + j,
                        ":" if j in (3, 6) else "|",
                        TIMBER,
                        0.15 + 0.045 * j,
                    )
                put(post - 1, ground - 2, "[=]", BARK, 0.65)
                put(post - 2, ground - 1, "(_._)", SLATE, 0.7)
            for i, leaf in enumerate(("v.", "';v", " :", "v;", " '")):
                put(center - 11, top + 2 + i, leaf, LICHEN, 0.60 + 0.07 * i)
        put(center - 9, top + 1, r"||\      [O]      /||", COPPER, 0.23)
        put(center - 6, top + 2, "\\", BARK, 0.30)
        put(center + 6, top + 2, "/", BARK, 0.30)
        layer = "bell"
        for k, line in enumerate(BELL):
            dx = round(0.46 * (k + 1) * swing)
            reveal = 0.43 + 0.095 * k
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
        put(center + shift, top + 7, "o", GLOW, 0.90)
        put(center + shift, top + 8, "|", COPPER, 1.0)
        put(center + shift, top + 9, "O", GOLD, 1.09)
        for hit in rings:
            age = t - hit
            if 0 <= age < 0.85:
                for side in (-1, 1):
                    x = center + side * int(7 + age * width * 0.56)
                    put(
                        x,
                        top + 5,
                        "(" if side < 0 else ")",
                        GLOW if age < 0.35 else MIST,
                    )

    def fireflies():
        for x, y, brightness, at in view.fireflies(element, t):
            put(x, y, "*" if brightness > 0.94 else ".", GOLD, at - element.start)

    strokes = {
        "stars": ("sky", stars),
        "moon": ("sky", moon),
        "clouds": ("sky", clouds),
        "mountains": ("sky", mountains),
        "pine": ("firs", pines),
        "pines": ("firs", pines),
        "cottage": ("house", cottage),
        "smoke": ("smoke", smoke),
        "grass": ("meadow", grass),
        "path": ("meadow", path),
        "flowers": ("meadow", flowers),
        "bell": ("wood", bell),
        "fireflies": ("firefly", fireflies),
    }
    surface = Surface(view, frame, grid=grid, materials=layers)
    for element in scene.elements:
        t = element.clock(frame.now)
        if element.kind in strokes:
            layer, draw = strokes[element.kind]
            draw()
        else:
            draw_extra(surface, element)
    return grid
