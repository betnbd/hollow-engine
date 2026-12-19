"""Compatibility entry point for the original Python example.

All game content, including the opening's graphics and timings, lives in YAML.
"""

from pathlib import Path

from hollow_engine.adventure import Adventure
from hollow_engine.project import load_project

PROJECT = load_project(Path(__file__).parent)
INTRO = PROJECT.plans["clearing"].intro
_RING = PROJECT.rooms["clearing"]["objects"]["bell"]["actions"]["ring"]
ENDING = tuple(_RING[1]["text"])
ECHO = tuple(_RING[-1]["text"])


class Clearing(Adventure):
    def __init__(self, now=0, detail=3, *, save_dir=None):
        super().__init__(PROJECT, now=now, detail=detail, save_dir=save_dir)

    @property
    def rings(self):
        return self.cues.get("bell", [])

    @property
    def light_at(self):
        return self.visible_at.get("answered")
