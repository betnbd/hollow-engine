"""Expose the reference scene at two vertical samples per terminal cell."""

from hollow_engine import Frame
from hollow_engine.art.pixels import landscape as pixels

from .render import opening


def landscape(width, height, lit):
    frame = Frame(width, height // 2, 0, 0, 5)
    return pixels(width, height, opening(frame, lit))
