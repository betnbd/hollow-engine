"""Two square samples per character. Cache the landscape, animate the light."""

from functools import lru_cache
from math import cos, exp, hypot, sin
from random import Random

from hollow_engine.drawing import NIGHT, glow, mix

from .scene import BELL, Framing, bell_swing


def night_sky(w, h, floor, moon):
    """Yield sky samples and whether a star can be drawn clear of the moon."""
    mx, my = moon
    radius = max(3, min(h * 0.112, w * 0.059))
    for y in range(floor):
        v = y / h
        sky = mix((8, 12, 42), (48, 92, 148), v * 2.3)
        if v > 0.43:
            sky = mix(sky, (248, 155, 147), (v - 0.43) * 5)
        for x in range(w):
            d = hypot(x - mx, y - my) / radius
            c = mix(sky, (99, 229, 243), 0.85 * exp(-0.48 * d))
            # Ragged banks of cloud, lit from below.
            band = y + 0.62 * sin(0.4 * x) + 1.3 * sin(0.13 * x)
            if abs(band - h * 0.33) < 1.3 and sin(0.17 * x) + sin(0.05 * x) > 0.28:
                c = mix(c, (165, 171, 221), 0.32)
            if (
                d < 1
                and hypot(x - mx - radius * 0.42, y - my + radius * 0.27)
                > radius * 0.87
            ):
                c = mix((255, 253, 214), (177, 242, 253), d * 0.6)
            yield x, y, c, d > 1.4


class Landscape:
    def __init__(self, w, h, lit):
        self.w, self.h = w, h
        self.lit = lit
        self.rng = Random(1789)
        self.view = view = Framing(w, h // 2)
        self.floor = 2 * view.ground
        self.cx = view.center
        self.base = self.floor - 1
        self.top = 2 * view.top
        self.size = self.floor - self.top
        self.span = view.post
        self.moon = view.moon
        self.pic = [[NIGHT] * w for _ in range(h)]
        self.show = [[0.0] * w for _ in range(h)]
        self.ripples = []
        self.stars = []
        self.embers = []
        self.sky()
        self.woods()
        self.cottage()
        self.meadow()
        self.timber()

    def dot(self, x, y, c, at):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.pic[y][x] = c
            self.show[y][x] = at

    def sky(self):
        w, h = self.w, self.h
        for x, y, c, clear in night_sky(w, h, self.floor, self.moon):
            if clear and self.rng.random() < 0.024:
                self.stars.append((x, y, self.rng.random() * 6))
                c = (152, 180, 213)
            self.dot(x, y, c, 0.4 * y / h + 0.22 * x / w)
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

    def woods(self):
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

        for x in range(self.w):
            pine(
                x,
                int(0.705 * self.h),
                r.randint(2, max(4, int(0.12 * self.h))),
                (23, 54, 77),
                (59, 102, 117),
                0.8,
            )
        for x, size, offset in self.view.trees():
            distant = offset == self.w // 4
            pine(
                x,
                self.floor,
                2 * size,
                (9, 40, 54) if distant else (5, 21, 37),
                (37, 101, 102),
                0.7 + offset * 0.018,
            )

    def cottage(self):
        unit = 3 if self.view.large else 2
        x = self.view.hut + 3 * unit
        y = self.floor - 1
        # Put the cottage on a bank, including when it is silhouetted against water.
        for j in range(4):
            for dx in range(-2 * unit - 2 - j, 4 * unit + 3 + j):
                self.dot(x + dx, y + j, (16, 48, 53), 1.23)
        self.door = (self.view.path(0), y)
        self.chimney = (
            self.view.hut + (17 if self.view.large else 12),
            2 * self.view.roof,
        )
        wood = (72, 53, 61) if self.lit else (37, 44, 68)
        for j in range(4 * unit + 1):
            at = 1.42 + 0.11 * j / unit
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
                    if abs(x + dx - self.door[0]) < unit * 0.55 and j > 2.55 * unit:
                        c = (35, 22, 33)
                self.dot(x + dx, y - 4 * unit + j, c, at)
        a, b = self.chimney
        for j in range(unit + 3):
            for dx in range(-1, 1):
                self.dot(a + dx, b + j, (21, 30, 46) if j == 0 else (68, 60, 78), 1.53)
        for cx, cy in [
            (x, y - 3 * unit),
            (x - unit, y - unit),
            (x + unit, y - unit),
            (self.door[0], y - unit),
        ]:
            if self.lit:
                glow(self.pic, cx, cy, unit + 2, (255, 128, 41), 0.8)
            for dy in range(max(1, unit - 1)):
                for dx in range(1 if cy == y - 3 * unit else max(1, unit // 2 + 1)):
                    self.dot(
                        cx + dx,
                        cy - dy,
                        (255, 187, 69) if self.lit else (11, 20, 38),
                        1.85,
                    )
                    if self.lit:
                        self.embers.append((cx + dx, cy - dy))

    def meadow(self):
        r = self.rng
        self.grass = []
        self.path = []
        for y in range(self.h):
            v = (y - self.floor) / (self.h - self.floor)
            for x in range(self.w):
                if y < self.floor - 1 + round(1.3 * sin(x * 0.12)) + r.randrange(
                    -1, 2
                ) or (
                    y <= self.door[1]
                    and self.view.hut <= x < self.view.hut + self.view.span
                ):
                    continue
                c = mix((20, 80, 76), (5, 19, 36), v + 0.16 * r.random())
                if r.random() < 0.3:
                    c = mix(c, (66, 149, 127), r.random() * 0.45)
                self.dot(x, y, c, 1.12 + 0.3 * x / self.w)
                if r.random() < 0.2:
                    self.grass.append((x, y))
        if self.lit:
            _, b = self.door
            for y in range(b + 1, self.h):
                t = (y - b) / (self.h - b)
                depth = (y - self.floor) / 2
                x = round(self.view.path(depth) + sin(t * 6))
                n = round(depth + 0.5)
                for i in range(-n, n + 1):
                    c = mix(
                        (50, 47, 68),
                        (218, 153, 81),
                        0.14 + 0.5 * (1 - t) + r.random() * 0.19,
                    )
                    self.dot(x + i, y, c, 1.88)
                self.path.append((x + n * (-1 if y % 2 else 1), y))
        for _ in range(self.w // 5):
            x, y = r.randrange(self.w), r.randrange(self.floor + 1, self.h)
            if x < self.cx - self.span or x > self.w * 0.88:
                self.dot(
                    x,
                    y,
                    r.choice([(152, 130, 199), (153, 193, 198), (104, 116, 167)]),
                    1.92,
                )

    def timber(self):
        n = self.size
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
                        2.28 + 0.55 * j / n,
                    )
                    if j < n * 0.24:
                        self.dot(
                            left - side * (round(n * 0.24) - j) + k,
                            y,
                            c,
                            2.44,
                        )
            for dx in range(-thickness, thickness + 1):
                self.dot(x + dx, self.base - 1, (89, 95, 111), 2.84)
                self.dot(x + dx, self.base, (39, 43, 62), 2.85)
            for j in range(n // 2 if side < 0 else n // 4):
                self.dot(
                    x + side * (thickness // 2 + rng.randint(0, 1)),
                    self.top + j,
                    rng.choice([(61, 128, 87), (26, 76, 66)]),
                    2.82,
                )
        for j in range(thickness):
            for x in range(self.cx - half - thickness, self.cx + half + thickness + 1):
                c = mix(
                    (56, 32, 38),
                    (177, 94, 57),
                    1 - j / thickness + rng.uniform(-0.23, 0.04),
                )
                self.dot(x, self.top + j, c, 2.25)
        for j in (2, 3):
            self.dot(self.cx, self.top + j, (168, 109, 49), 2.48)
        for i in (-half, 0, half):
            self.dot(self.cx + i, self.top + 1, (31, 27, 31), 2.31)

    def bell(self, pic, t, elapsed, rings):
        swing = bell_swing(t, rings)
        top = self.top + 4
        bottom = self.base
        length = 2 * len(BELL) - 1
        s = self.view.radius

        # Sample in bell coordinates to rotate about the hanger without holes.
        angle = 0.25 * swing
        sn, cs = sin(angle), cos(angle)
        for py in range(length + 2):
            for px in range(-s - length // 2, s + length // 2 + 1):
                j = round(py * cs + px * sn)
                dx = round(px * cs - py * sn)
                if not 0 <= j <= length or elapsed < 2.68 + 0.095 * (j // 2):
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
                pic[top + py][self.cx + px] = c
        # A flexible cord hangs from the moving lip.
        a, b = self.cx + round(length * sn), top + round(length * cs)
        for y in range(b, bottom + 1):
            if elapsed >= 3.06 + 0.095 * ((y - b + 1) // 2):
                x = round(a + (self.cx + 2.4 * swing - a) * (y - b) / (bottom - b))
                pic[y][x] = (219, 150, 78) if y % 2 else (162, 87, 43)
                if y in (b + 1, bottom):
                    pic[y][x] = (255, 208, 102)

    def frame(self, t, elapsed, rings):
        pic = [row.copy() for row in self.pic]
        if elapsed < 3:
            for y, row in enumerate(pic):
                for x, at in enumerate(self.show[y]):
                    if at > elapsed:
                        row[x] = NIGHT
        if elapsed > 1.45:
            for x, y, water in self.ripples:
                if pic[y][x] == water:
                    pic[y][x] = mix(
                        water,
                        (49, 104, 131),
                        0.43 + 0.4 * sin(3 * t + x * 0.7 + y * 2.5),
                    )
            for x, y, p in self.stars:
                if pic[y][x] == (152, 180, 213):
                    pic[y][x] = mix(
                        (63, 107, 167), (255, 252, 215), 0.5 + 0.5 * sin(p + t)
                    )
            for x, y in self.grass:
                if (
                    y
                    and sin(x * 0.3 - t * 2 + y * 0.17) > 0.44
                    and pic[y - 1][x][1] > 50
                    and pic[y - 1][x][0] < 55
                ):
                    pic[y - 1][x] = mix(pic[y - 1][x], (75, 148, 123), 0.35)
        if self.lit:
            for x, y in self.embers:
                pic[y][x] = mix(
                    (255, 147, 48), (255, 250, 161), 0.66 + 0.28 * cos(4 * t + x * 0.12)
                )
            a, b = self.chimney
            for j in range(min(9, b)):
                x = a + round(1.3 * sin(t - j * 0.77) + 0.27 * j)
                pic[b - 1 - j][x] = mix(
                    pic[b - 1 - j][x], (187, 176, 190), 0.58 - j * 0.056
                )
            for x, y in self.path:
                if sin(y + 2 * t) > 0.33:
                    pic[y][x] = (255, 211, 91)
        if elapsed > 2.55:
            self.bell(pic, t, elapsed, rings)
        if elapsed > 3.4:
            for x, row, strength, at in self.view.fireflies(t):
                if x < self.w and elapsed >= at:
                    y = 2 * row
                    glow(pic, x, y, 3, (245, 222, 72), strength * 0.53)
                    pic[y][x] = mix(pic[y][x], (255, 253, 105), strength)
        return pic


@lru_cache(maxsize=3)
def landscape(width, height, lit):
    return Landscape(width, height, lit)
