"""Expose the reference scene's material grid for camera comparisons."""

from hollow_engine import Frame
from hollow_engine.art.letters import paint as strokes

from .render import opening


def paint(width, height, t, elapsed, rings, lit, detail=3, *, layers=None):
    frame = Frame(width, height, t, elapsed, detail)
    return strokes(opening(frame, lit), frame, {"bell": rings}, layers)
