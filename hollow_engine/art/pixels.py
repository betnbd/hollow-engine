"""Two square samples per character. Cache the landscape, animate the light."""

from functools import lru_cache
from math import cos, exp, sin
from random import Random

from ..drawing import NIGHT, glow, mix
from .model import BELL, DENSITY, WINDS, Framing, bell_swing
from .sky import moving_clouds, samples
from .surface import Surface, draw_extra


class Landscape:
    """Cache static samples and their depth. Motion is evaluated on a fresh copy."""

    def __init__(self, w, h, scene):
        self.w, self.h, self.scene = w, h, scene
        self.rng = Random(1789)
        self.view = view = Framing(w, h // 2, scene)
        self.floor, self.span, self.moon = 2 * view.ground, view.post, view.moon
        self.cx, self.base = view.center, self.floor - 1
        self.chimney = (view.hut + (17 if view.large else 12), 2 * view.roof)
        self.top = 2 * (view.ground - 10)
        self.pic = [[NIGHT] * w for _ in range(h)]
        self.show = [[0.0] * w for _ in range(h)]
        self.ripples = []
        self.stars = []
        self.embers = []

        self.owners = [[-1] * w for _ in range(h)]
        self.blades, self.trail = [], []
        self.index, self.start = -1, 0
        self.sky()
        painters = {
            "mountains": self.mountains,
            "pines": self.woods,
            "pine": self.woods,
            "cottage": self.cottage,
            "grass": self.meadow,
            "path": self.path,
            "flowers": self.flowers,
            "bell": self.timber,
        }
        for self.index, e in enumerate(scene.elements):
            self.start = e.start
            if e.kind in painters:
                painters[e.kind](e)
        self.last = max(map(max, self.show))

    def dot(self, x, y, c, at):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.pic[y][x] = c
            self.show[y][x] = self.start + at
            self.owners[y][x] = self.index

    def sky(self):
        w, h = self.w, self.h
        stars = self.scene.find("stars")
        if stars:
            probability = (
                stars.count / (w * self.floor)
                if stars.count
                else 0.024 * DENSITY[stars.density]
            )
        for x, y, c, clear, start in samples(self.view):
            if stars and clear and self.rng.random() < probability:
                self.stars.append((x, y, self.rng.random() * 6))
                c, start = (152, 180, 213), stars.start
            self.dot(x, y, c, max(start, 0.4 * y / h + 0.22 * x / w))

    def mountains(self, element):
        w, h = self.w, self.h
        for x, (far, near) in enumerate(self.view.ridges()):
            for i, ridge in enumerate((far, near)):
                start = 2 * ridge + self.rng.randrange(2)
                for y in range(start, self.floor):
                    c = mix(
                        [(48, 61, 112), (20, 47, 82)][i],
                        (103, 144, 171),
                        (y - start) / h * 1.45,
                    )
                    self.dot(x, y, c, 0.48 + 0.16 * i + 0.26 * x / w)
        # A thin strip of water catches the moon between the trees.
        for y in range(round(0.68 * h), self.floor):
            for x in range(w):
                light = exp(-abs(x - self.moon[0]) / (0.06 * w)) * self.rng.random()
                water = mix((32, 79, 104), (153, 234, 246), light)
                self.dot(x, y, water, 1.02)
                if light > 0.16:
                    self.ripples.append((x, y, water))

    def woods(self, element):
        r = self.rng

        def pine(x, base, size, dark, edge, at):
            for j in range(size):
                y = base - size + j
                q = j / size
                radius = (
                    0
                    if q > 0.90
                    else int(
                        size * (0.042 + q * 0.18) * (0.75 + 0.26 * sin(j * 33 / size))
                    )
                )
                for dx in range(-radius, radius + 1):
                    if dx and abs(dx) == radius and r.random() < 0.42:
                        continue
                    sun = (self.moon[0] - x) * dx > 0
                    k = (abs(dx) / max(1, radius)) ** 2
                    c = mix(dark, edge, (0.78 if sun else 0.23) * k + r.random() * 0.2)
                    self.dot(x + dx, y + abs(dx) // 3, c, at + q * 0.34)

        if element.kind == "pines" and element.position == "auto":
            for x in range(self.w):
                pine(
                    x,
                    int(0.705 * self.h),
                    r.randint(2, max(4, int(0.12 * self.h))),
                    (23, 54, 77),
                    (59, 102, 117),
                    0.8,
                )
        for x, base, size, offset in self.view.trees(element):
            distant = offset == self.w // 4
            pine(
                x,
                2 * base,
                2 * size,
                (9, 40, 54) if distant else (5, 21, 37),
                (37, 101, 102),
                0.7 + offset * 0.018,
            )

    def cottage(self, element):
        unit = 3 if self.view.large else 2
        hut, roof = self.view.cottage(element)
        x = hut + 3 * unit
        y = 2 * (roof + len(self.view.house)) - 1
        door = hut + (17 if self.view.large else 13)
        # Put the cottage on a bank, including when it is silhouetted against water.
        for j in range(4):
            for dx in range(-2 * unit - 2 - j, 4 * unit + 3 + j):
                self.dot(x + dx, y + j, (16, 48, 53), -0.17)

        chimney = (hut + (17 if self.view.large else 12), 2 * roof)
        wood = (72, 53, 61) if element.lit else (37, 44, 68)
        for j in range(4 * unit + 1):
            at = 0.02 + 0.11 * j / unit
            for dx in range(-2 * unit, 4 * unit + 1):
                if j < 2 * unit:
                    if dx < -j or dx > 2 * unit + j:
                        continue
                    if dx == -j or dx == j:
                        c = (110, 139, 173)
                    elif dx < j:
                        c = wood
                    else:
                        c = (37, 42, 71) if (dx + j) % 4 else (50, 64, 95)
                    if j == 2 * unit - 1:
                        c = (17, 25, 44)
                else:
                    if dx in (-2 * unit, 4 * unit):
                        continue
                    c = mix(wood, (10, 14, 31), 0.26 if j % 2 else 0)
                    if dx in (1 - 2 * unit, 2 * unit - 1, 4 * unit - 1):
                        c = (19, 23, 41)
                    if abs(x + dx - door) < unit * 0.55 and j > 2.55 * unit:
                        c = (35, 22, 33)
                self.dot(x + dx, y - 4 * unit + j, c, at)
        a, b = chimney
        for j in range(unit + 3):
            for dx in range(-1, 1):
                self.dot(a + dx, b + j, (21, 30, 46) if j == 0 else (68, 60, 78), 0.13)
        for cx, cy in [
            (x, y - 3 * unit),
            (x - unit, y - unit),
            (x + unit, y - unit),
            (door, y - unit),
        ]:
            if element.lit:
                glow(self.pic, cx, cy, unit + 2, (255, 128, 41), 0.8)
            for dy in range(max(1, unit - 1)):
                for dx in range(1 if cy == y - 3 * unit else max(1, unit // 2 + 1)):
                    self.dot(
                        cx + dx,
                        cy - dy,
                        (255, 187, 69) if element.lit else (11, 20, 38),
                        0.45,
                    )
                    if element.lit and 0 <= cx + dx < self.w and 0 <= cy - dy < self.h:
                        self.embers.append((cx + dx, cy - dy, self.index, element))

    def meadow(self, element):
        r = self.rng
        cottage = self.scene.find("cottage")
        for y in range(self.h):
            v = (y - self.floor) / (self.h - self.floor)
            for x in range(self.w):
                if y < self.floor - 1 + round(1.3 * sin(x * 0.12)) + r.randrange(
                    -1, 2
                ) or (
                    cottage
                    and y <= self.floor - 1
                    and self.view.hut <= x < self.view.hut + self.view.span
                ):
                    continue
                c = mix((20, 80, 76), (5, 19, 36), v + 0.16 * r.random())
                if r.random() < 0.3:
                    c = mix(c, (66, 149, 127), r.random() * 0.45)
                self.dot(x, y, c, 1.12 + 0.3 * x / self.w)
                if r.random() < 0.2 * DENSITY[element.density]:
                    self.blades.append((x, y, element, self.index))

    def path(self, element):
        r = self.rng
        b = self.floor - 1
        for y in range(b + 1, self.h):
            t = (y - b) / (self.h - b)
            depth = (y - self.floor) / 2
            x = round(self.view.path(depth, element) + sin(t * 6))
            n = round(depth + 0.5)
            for i in range(-n, n + 1):
                c = mix(
                    (50, 47, 68),
                    (218, 153, 81) if element.lit else (142, 105, 99),
                    0.14 + 0.5 * (1 - t) + r.random() * 0.19,
                )
                self.dot(x + i, y, c, 1.88)

            if element.lit:
                self.trail.append(
                    (x + n * (-1 if y % 2 else 1), y, element, self.index)
                )

    def flowers(self, element):
        r = self.rng
        for _ in range(element.number(self.w // 5)):
            x, y = r.randrange(self.w), r.randrange(self.floor + 1, self.h)
            if element.position != "auto":
                cx, cy = element.anchor(
                    self.w, self.h // 2, self.w // 2, self.h // 2 - 1
                )
                x, y = cx + r.randint(-6, 6), cy * 2 + r.randint(-2, 1)
            elif self.scene.find("bell") and self.cx - self.span <= x <= self.w * 0.88:
                continue
            if element.position != "auto" or element.count:
                self.dot(x, y + 1, (46, 123, 91), 0)
            self.dot(
                x,
                y,
                r.choice([(152, 130, 199), (153, 193, 198), (104, 116, 167)]),
                1.92,
            )

    def timber(self, element):
        self.cx, top = self.view.bell(element)
        self.top, self.base = 2 * top, 2 * top + 19
        n = 20
        half = self.span
        rng = self.rng
        thickness = max(2, n // 10)
        for side in (-1, 1):
            x = self.cx + side * half
            left = x if side < 0 else x - thickness + 1
            for j in range(n):
                y = self.top + j
                for k in range(thickness):
                    c = mix(
                        (44, 26, 42),
                        (180, 99, 54),
                        0.15 + 0.6 * k / thickness + 0.12 * rng.random(),
                    )
                    if j >= n - 2:
                        c = (53, 57, 78)
                    if j == n - 3:
                        c = (23, 26, 37)
                    self.dot(
                        left + k,
                        y,
                        c,
                        0.03 + 0.55 * j / n,
                    )
                    if j < n * 0.24:
                        self.dot(
                            left - side * (round(n * 0.24) - j) + k,
                            y,
                            c,
                            0.19,
                        )
            for dx in range(-thickness, thickness + 1):
                self.dot(x + dx, self.base - 1, (89, 95, 111), 0.59)
                self.dot(x + dx, self.base, (39, 43, 62), 0.6)
            for j in range(n // 2 if side < 0 else n // 4):
                self.dot(
                    x + side * (thickness // 2 + rng.randint(0, 1)),
                    self.top + j,
                    rng.choice([(61, 128, 87), (26, 76, 66)]),
                    0.57,
                )
        for j in range(thickness):
            for x in range(self.cx - half - thickness, self.cx + half + thickness + 1):
                c = mix(
                    (56, 32, 38),
                    (177, 94, 57),
                    1 - j / thickness + rng.uniform(-0.23, 0.04),
                )
                self.dot(x, self.top + j, c, 0)
        for j in (2, 3):
            self.dot(self.cx, self.top + j, (168, 109, 49), 0.23)
        for i in (-half, 0, half):
            self.dot(self.cx + i, self.top + 1, (31, 27, 31), 0.06)

    def bell(self, pic, t, elapsed, rings, element=None, index=None):
        # Test the same silhouette independently of the surrounding frame.
        if element is None:
            element = self.scene.find("bell")
        cx, pivot = self.view.bell(element)
        top = 2 * pivot + 4
        bottom = 2 * pivot + 19
        swing = bell_swing(t, rings)
        elapsed -= element.start

        def dot(x, y, c):
            if (
                0 <= x < self.w
                and 0 <= y < self.h
                and (index is None or self.owners[y][x] <= index)
            ):
                pic[y][x] = c

        length = 2 * len(BELL) - 1
        s = self.view.radius

        # Sample in bell coordinates to rotate about the hanger without holes.
        angle = 0.25 * swing
        sn, cs = sin(angle), cos(angle)
        for py in range(length + 2):
            for px in range(-s - length // 2, s + length // 2 + 1):
                j = round(py * cs + px * sn)
                dx = round(px * cs - py * sn)
                if not 0 <= j <= length or elapsed < 0.43 + 0.095 * (j // 2):
                    continue
                v = j / length
                radius = round(s * (0.63 + 0.37 * v**6) * min(1, (v * 5) ** 0.5))
                if abs(dx) > radius:
                    continue
                u = dx / max(1, radius)
                k = (
                    0.33
                    + 0.22 * u
                    + 0.55 * exp(-20 * (u - 0.47 + 0.15 * sn) ** 2)
                    + 0.19 * cos(v * 6)
                )
                if j in (2, length - 1):
                    k += 0.27
                if j == length:
                    k *= 0.45
                c = mix((72, 31, 28), (255, 181, 61), k)
                if k > 0.76:
                    c = mix(c, (255, 251, 182), (k - 0.76) * 2.5)
                if abs(v - 0.57) < 0.1 and dx in (-2, 0):
                    c = (62, 107, 81)
                dot(cx + px, top + py, c)
        # A flexible cord hangs from the moving lip.
        a, b = cx + round(length * sn), top + round(length * cs)
        for y in range(b, bottom + 1):
            if elapsed >= 0.81 + 0.095 * ((y - b + 1) // 2):
                x = round(a + (cx + 2.4 * swing - a) * (y - b) / (bottom - b))
                dot(x, y, (219, 150, 78) if y % 2 else (162, 87, 43))
                if y in (b + 1, bottom):
                    dot(x, y, (255, 208, 102))

    def frame(self, frame, cues):
        elapsed = frame.elapsed
        pic = [row.copy() for row in self.pic]
        if elapsed < self.last:
            for y, row in enumerate(pic):
                for x, at in enumerate(self.show[y]):
                    if at > elapsed:
                        row[x] = NIGHT
        for x, y, amount in moving_clouds(self.view, frame.now, elapsed):
            if (
                self.owners[y][x] < 0
                and elapsed >= self.show[y][x]
                and max(pic[y][x]) < 200
            ):
                pic[y][x] = mix(pic[y][x], (173, 193, 218), amount)
        if elapsed > 1.45:
            mountains = self.scene.find("mountains")
            t = mountains.clock(frame.now) if mountains else 0
            for x, y, water in self.ripples:
                if pic[y][x] == water:
                    pic[y][x] = mix(
                        water,
                        (49, 104, 131),
                        0.43 + 0.4 * sin(3 * t + x * 0.7 + y * 2.5),
                    )

            stars = self.scene.find("stars")
            t = stars.clock(frame.now) if stars else 0
            for x, y, p in self.stars:
                if pic[y][x] == (152, 180, 213):
                    pic[y][x] = mix(
                        (63, 107, 167), (255, 252, 215), 0.5 + 0.5 * sin(p + t)
                    )

            for x, y, element, index in self.blades:
                t = element.clock(frame.now) * WINDS[self.scene.environment.wind]
                if (
                    y
                    and self.owners[y - 1][x] <= index
                    and sin(x * 0.3 - t * 2 + y * 0.17) > 0.44
                    and pic[y - 1][x][1] > 50
                    and pic[y - 1][x][0] < 55
                ):
                    pic[y - 1][x] = mix(pic[y - 1][x], (75, 148, 123), 0.35)

        for x, y, index, element in self.embers:
            if elapsed >= self.show[y][x] and self.owners[y][x] == index:
                t = element.clock(frame.now)
                pic[y][x] = mix(
                    (255, 147, 48), (255, 250, 161), 0.66 + 0.28 * cos(4 * t + x * 0.12)
                )

        for x, y, element, index in self.trail:
            if (
                0 <= x < self.w
                and self.owners[y][x] == index
                and elapsed >= self.show[y][x]
            ) and sin(y + 2 * element.clock(frame.now)) > 0.33:
                pic[y][x] = (255, 211, 91)
        surface = Surface(self.view, frame, pic=pic, owners=self.owners)
        for index, e in enumerate(self.scene.elements):
            if elapsed < e.start:
                continue
            surface.index = index
            t = e.clock(frame.now)
            if e.kind == "bell":
                rings = cues.get(e.object_id, ()) if e.animated else ()
                self.bell(pic, t, elapsed, rings, e, index)
            elif e.kind == "fireflies":
                for x, row, strength, at in self.view.fireflies(e, t):
                    if elapsed >= at and self.owners[2 * row][x] <= index:
                        y = 2 * row
                        glow(pic, x, y, 3, (245, 222, 72), strength * 0.53)
                        pic[y][x] = mix(pic[y][x], (255, 253, 105), strength)
            elif e.kind == "smoke":
                a, b = (
                    self.chimney
                    if self.scene.find("cottage")
                    else (self.w // 2, self.floor)
                )
                a, y = e.anchor(self.w, self.h // 2, a, b // 2)
                wind = WINDS[self.scene.environment.wind]
                for j in range(min(e.number(9), 2 * y)):
                    x = a + round(wind * (1.3 * sin(t - j * 0.77) + 0.27 * j))
                    surface.blend(
                        x, 2 * y - 1 - j, (187, 176, 190), max(0.06, 0.58 - j * 0.056)
                    )
            elif e.kind not in {
                "sun",
                "moon",
                "clouds",
                "stars",
                "mountains",
                "pine",
                "pines",
                "cottage",
                "grass",
                "path",
                "flowers",
            }:
                draw_extra(surface, e)
        return pic


@lru_cache(maxsize=6)
def landscape(width, height, scene):
    return Landscape(width, height, scene)
