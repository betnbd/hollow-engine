"""Author-supplied ASCII animation with an optional half-cell pixel track."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..schema import mapping, require
from .surface import rgb

# Frames share an anchor and an envelope. Short rows never move the pivot.
DEFAULT = ("|~~>\n|\n|", "|--~\n|\n|", "|-._\n|\n|")
FIELDS = {"frames", "pixels", "fps", "palette", "ink"}


@dataclass(frozen=True)
class Animation:
    frames: tuple[tuple[str, ...], ...]
    pixels: tuple[tuple[str, ...], ...]
    fps: float
    palette: tuple[tuple[str, str], ...]
    ink: str
    width: int
    height: int


def _frames(value, at, limit):
    parts = [value] if isinstance(value, str) else value
    require(
        isinstance(parts, list) and 1 <= len(parts) <= 64,
        at,
        "supply one drawing or a list of up to 64 drawings",
    )
    out = []
    for frame in parts:
        require(
            isinstance(frame, str) and frame.strip(),
            at,
            "expected a non-empty ASCII drawing",
        )
        rows = tuple(frame.strip("\n").split("\n"))
        require(len(rows) <= limit, at, f"maximum height is {limit}")
        for row in rows:
            require(
                row.isascii() and row.isprintable() and len(row) <= 132,
                at,
                "use up to 132 printable ASCII characters per line",
            )
        out.append(rows)
    return tuple(out)


def _shade(value, at):
    require(
        isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{6}", value),
        at,
        "expected six RGB hex digits in quotes",
    )
    return value


def animation(item, at):
    frames = _frames(item.get("frames", list(DEFAULT)), at + ".frames", 34)
    pixels = _frames(item["pixels"], at + ".pixels", 68) if "pixels" in item else ()
    require(
        not pixels or len(frames) == len(pixels),
        at + ".pixels",
        "use one pixel drawing per ASCII drawing",
    )
    palette = mapping(item.get("palette", {}), at + ".palette")
    for marker, shade in palette.items():
        require(
            len(marker) == 1
            and marker.isprintable()
            and marker.isascii()
            and marker != " ",
            at + ".palette",
            "a palette key must be one visible ASCII character",
        )
        _shade(shade, at + ".palette")
    fps = item.get("fps", 3)
    require(
        type(fps) in (float, int) and 0.05 <= fps <= 16,
        at + ".fps",
        "expected 0.05 to 16 frames per second",
    )
    width = max(
        len(row) for track in (frames, pixels) for frame in track for row in frame
    )
    height = max(max(map(len, frames)), (max(map(len, pixels), default=0) + 1) // 2)
    return Animation(
        frames,
        pixels,
        fps,
        tuple(palette.items()),
        _shade(item.get("ink", "f1cb89"), at + ".ink"),
        width,
        height,
    )


PENNANT = animation({}, "sprite")


def draw_custom(s, e):
    clip = e.clip or PENNANT
    x, y = e.anchor(s.w, s.h, s.w // 2, s.ground - 1)
    n = int(e.clock(s.frame.now) * clip.fps) % len(clip.frames)
    palette = dict(clip.palette)
    use_pixels = s.pixels and clip.pixels
    rows = clip.pixels[n] if use_pixels else clip.frames[n]
    left = x - clip.width // 2
    top = y + 1 - clip.height
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == " ":
                continue
            shade = palette.get(ch, clip.ink)
            if use_pixels:
                s.pixel(left + i, 2 * top + j, rgb(shade))
            elif s.pixels:
                if ch not in "_.,":
                    s.pixel(left + i, 2 * (top + j), rgb(shade))
                if ch not in "'^-":
                    s.pixel(left + i, 2 * (top + j) + 1, rgb(shade))
            else:
                s.cell(left + i, top + j, ch, shade)
