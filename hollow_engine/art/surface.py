"""A clipped drawing surface for assets common to all five styles."""

from functools import lru_cache
from math import hypot

from ..drawing import NIGHT, glow, mix


@lru_cache(maxsize=2048)
def rgb(shade):
    return tuple(bytes.fromhex(shade))


class Surface:
    def __init__(
        self, view, frame, *, grid=None, materials=None, pic=None, owners=None
    ):
        self.view, self.frame = view, frame
        self.w, self.h, self.detail = frame.width, frame.height, frame.detail
        self.ground = view.ground
        self.simple = self.detail < 3
        self.grid, self.materials = grid, materials
        self.pic, self.owners = pic, owners
        self.pixels = pic is not None
        self.index = 0

    def cell(self, x, y, ch, ink, paper=None):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.grid[y][x] = ch, ink
            if self.materials is not None:
                under = self.materials[y][x]
                if paper is None and isinstance(under, tuple):
                    return
                self.materials[y][x] = (paper,)

    def text(self, x, y, text, ink, paper=None):
        for i, ch in enumerate(text, x):
            self.cell(i, y, ch, ink, paper)

    def pixel(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h * 2 and self.owners[y][x] <= self.index:
            self.pic[y][x] = c

    def blend(self, x, y, c, strength):
        if 0 <= x < self.w and 0 <= y < self.h * 2 and self.owners[y][x] <= self.index:
            self.pic[y][x] = mix(self.pic[y][x], c, strength)

    def light(self, cx, cy, radius, shade, power):
        """Cast a pool of light. Coordinates and radius are in square samples."""
        if self.pixels:
            glow(self.pic, cx, cy, radius, rgb(shade), power)
        elif self.materials is not None:
            for y in range(
                max(0, (cy - radius) // 2), min(self.h, (cy + radius) // 2 + 1)
            ):
                for x in range(max(0, cx - radius), min(self.w, cx + radius + 1)):
                    strength = 1 - hypot(x - cx, 2 * y - cy) / radius
                    material = self.materials[y][x]
                    if strength > 0 and isinstance(material, tuple):
                        bg = rgb(material[0]) if material[0] else NIGHT
                        self.materials[y][x] = (
                            bytes(mix(bg, rgb(shade), strength**2 * power)).hex(),
                        )


def draw_extra(surface, element):
    if surface.frame.elapsed < element.start:
        return
    from .custom import draw_custom
    from .motion import MOTION
    from .sprites import SPRITES, draw_sprite
    from .terrain import TERRAIN

    if element.kind == "sprite":
        draw_custom(surface, element)
    elif element.kind in SPRITES:
        draw_sprite(surface, element)
    elif element.kind in TERRAIN:
        TERRAIN[element.kind](surface, element)
    else:
        MOTION[element.kind](surface, element)
