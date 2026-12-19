"""Draw the reference opening without a terminal, using the authored scene."""

from hollow_engine import Frame
from hollow_engine.art import render

from . import Clearing


def opening(frame, lit):
    game = Clearing(detail=frame.detail)
    game.state["answered"] = lit
    return game.scene(frame)


def art(level, w, h, t, elapsed, rings, lit):
    frame = Frame(w, h, t, elapsed, level)
    return render(opening(frame, lit), frame, {"bell": rings})
