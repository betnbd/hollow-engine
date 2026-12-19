"""Shared, immutable descriptions for both the character and pixel painters."""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, sin
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .custom import Animation

# Default depth is independent of YAML mapping order. Ties follow the scene list.
GROUPS = {
    "Sky": ("stars", "sun", "moon", "clouds", "lightning"),
    "Landscape": ("mountains", "hills", "lake", "river", "path", "cavern"),
    "Vegetation": ("pines", "pine", "oak", "bush", "grass", "flowers"),
    "Architecture": ("cottage", "castle", "bridge", "ruins"),
    "Interiors": (
        "wall",
        "window",
        "stairs",
        "bookshelf",
        "fireplace",
        "table",
        "chair",
    ),
    "Objects": ("lantern", "key", "chest", "door", "bell", "book", "crystal", "boat"),
    "Weather and light": (
        "rain",
        "snow",
        "fog",
        "smoke",
        "fireflies",
        "motes",
        "flame",
    ),
    "Custom artwork": ("sprite",),
    "Creatures": ("birds", "bats", "spider", "deer"),
}
ALIASES = {"mountain_range": "mountains", "pine_forest": "pines", "brass_bell": "bell"}
DEPTH = {
    name: z
    for z, names in (
        (0, "stars sun moon clouds"),
        (5, "mountains hills"),
        (10, "lake river wall cavern"),
        (15, "pines pine oak window stairs"),
        (20, "bridge cottage castle ruins bookshelf fireplace door"),
        (25, "smoke grass"),
        (28, "path"),
        (30, "flowers bush table chair boat"),
        (40, "chest bell deer"),
        (45, "lantern key book crystal sprite"),
        (50, "flame fireflies motes birds bats spider"),
        (60, "rain snow fog lightning"),
    )
    for name in names.split()
}
LAYERS = {"background": 10, "middle": 25, "foreground": 40, "overlay": 60}
POSITIONS = {
    "left": (19, None),
    "center": (50, None),
    "right": (81, None),
    "upper_left": (24, 20),
    "upper_center": (50, 18),
    "upper_right": (72, 20),
    "lower_left": (22, 93),
    "lower_center": (50, 93),
    "lower_right": (78, 93),
}
DENSITY = {"sparse": 0.5, "medium": 1.0, "dense": 1.8}
WINDS = {"still": 0, "gentle": 1, "strong": 2.4}
TIMES = ("night", "dusk", "dawn", "day", "indoors", "underground")
WEATHER = ("clear", "rain", "snow", "fog", "storm")


@dataclass(frozen=True)
class Environment:
    time: str = "night"
    wind: str = "gentle"
    weather: str = "clear"


@dataclass(frozen=True)
class Element:
    """A resolved instance. Positions are named anchors or percentages of the frame."""

    kind: str
    position: str | tuple[int, int] = "auto"
    start: float = 0.0
    animated: bool = True
    density: str = "medium"
    count: int | None = None
    lit: bool = False
    opened: bool = False
    # Sound cues belong to the active session, never to a cached landscape.
    object_id: str | None = None
    offset: tuple[int, int] = (0, 0)
    clip: Animation | None = None

    def number(self, default):
        if self.count is not None:
            return self.count
        return max(1, round(default * DENSITY[self.density])) if default else 0

    def clock(self, now):
        return now if self.animated else 0.0

    def anchor(self, w, h, x, y):
        if self.position != "auto":
            u, v = POSITIONS.get(self.position, self.position)
            x = round((w - 1) * u / 100)
            if v is not None:
                y = round((h - 1) * v / 100)
        return x + self.offset[0], y + self.offset[1]


@dataclass(frozen=True)
class Scene:
    elements: tuple[Element, ...]
    environment: Environment = Environment()

    def find(self, kind):
        return next((e for e in self.elements if e.kind == kind), None)


def bell_swing(t, rings):
    return sum(
        sin(7 * (t - hit)) * max(0, 1 - (t - hit) / 2.1)
        for hit in rings
        if hit <= t < hit + 2.1
    )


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
    """A common camera, measured in cells even at two samples per cell."""

    post = 9
    radius = max(map(len, BELL)) // 2

    def __init__(self, width, height, scene, simple=False):
        self.width, self.height, self.simple = width, height, simple
        self.ground = height - max(2, height // 6)
        self.large = not simple and width >= 84 and height >= 17
        self.house = LODGE if self.large else CABIN
        self.span = max(map(len, self.house))
        self.scene = scene
        self.center, _ = self.bell(scene.find("bell") or Element("bell"))
        self.hut, self.roof = self.cottage(scene.find("cottage") or Element("cottage"))
        self.moon = self.orb(scene.find("moon") or scene.find("sun") or Element("moon"))

    def bell(self, element):
        x, y = element.anchor(
            self.width, self.height, self.width // 2 - 3, self.ground - 1
        )
        return x, y + 1 - 10

    def cottage(self, element):
        x = min(
            self.width - self.span - 2, self.width // 2 - 3 + max(13, self.width // 6)
        )
        x, y = element.anchor(
            self.width, self.height, x + self.span // 2, self.ground - 1
        )
        return x - self.span // 2, y - len(self.house) + 1

    def orb(self, element):
        if element.position == "auto":
            return (
                max(round(self.width * 0.66), self.width // 2 + 12) + element.offset[0],
                max(3, round(self.height * 0.33) - (self.width < 72))
                + 2 * element.offset[1],
            )
        x, y = element.anchor(self.width, self.height, 0, self.height // 6)
        return x, y * 2

    def trees(self, element):
        w = self.width
        trees = (
            [(w // 5, 0.68), (w // 16, 0.91)]
            if self.simple
            else [(w // 4, 0.63), (w // 7, 0.84), (1, 1.12)]
        )
        if element.kind == "pine":
            trees = [(w // 2, 0.85)]
        elif element.density == "sparse":
            trees = trees[1:]
        elif element.density == "dense":
            trees = [(w // 3, 0.46), (w // 10, 0.76), *trees]
        sides = (
            (0, 1) if element.kind == "pines" and element.position == "auto" else (0,)
        )
        for side in sides:
            for offset, size in trees:
                x = w - 1 - offset if side else offset
                base = self.ground
                if element.kind == "pine":
                    x, base = element.anchor(w, self.height, x, base - 1)
                    base += 1
                elif element.position != "auto":
                    x, base = element.anchor(w, self.height, x, base - 1)
                    x += offset - w // 7
                    base += 1
                yield (
                    x,
                    base,
                    int(self.ground * size) + (side if offset == w // 4 else 0),
                    offset,
                )

    def fireflies(self, element, t):
        count = element.number(self.width // (24 if self.simple else 8))
        for i in range(count):
            x = round((i * 37.1 + 3 * sin(i + t * 0.38)) % self.width)
            y = self.ground - 2 + round(1.6 * cos(t * 0.61 + i * 4))
            brightness = sin(t * 1.7 + i * 7)
            if element.position != "auto":
                cx, cy = element.anchor(
                    self.width, self.height, self.width // 2, self.ground - 2
                )
                x = cx + (x % 21) - 10
                y += cy - self.ground + 2
            elif (self.scene.find("bell") and abs(x - self.center) <= 11) or (
                self.scene.find("cottage") and self.hut <= x <= self.hut + self.span
            ):
                continue
            if brightness > 0.24 and 0 <= x < self.width and 0 <= y < self.height:
                yield x, y, brightness, element.start + i * 0.045

    def path(self, depth, element=None):
        x = self.hut + (17 if self.large else 13)
        if element is not None:
            if not self.scene.find("cottage"):
                x = self.width // 2
            x, _ = element.anchor(self.width, self.height, x, self.ground)
        return x - 2 * depth

    def ridges(self):
        h = self.height
        return [
            (
                round(h * (0.485 + 0.067 * sin(0.183 * x) + 0.034 * sin(0.435 * x))),
                round(h * (0.63 + 0.06 * sin(0.172 * x + 2) + 0.025 * sin(0.35 * x))),
            )
            for x in range(self.width)
        ]
