"""Translate a short English command into a verb, two nouns and a modifier.

This step knows no game state. Resolving a noun against things in reach happens
later so the parser cannot leak the name of a hidden object.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DIRECTIONS = {
    "n": "north",
    "s": "south",
    "e": "east",
    "w": "west",
    "ne": "northeast",
    "nw": "northwest",
    "se": "southeast",
    "sw": "southwest",
    "u": "up",
    "d": "down",
    "in": "in",
    "out": "out",
    "upstairs": "up",
    "downstairs": "down",
    "outside": "out",
    "inside": "in",
    "back": "back",
}

VERBS = {
    "look": ("l", "look around", "survey"),
    "examine": ("x", "inspect", "study", "look at", "check", "examine closely"),
    "search": ("look in", "look inside", "look into", "search inside"),
    "take": ("pick up", "get", "grab", "collect", "carry"),
    "drop": ("put down", "leave", "discard"),
    "put": ("place", "insert", "store"),
    "go": ("walk", "move", "head", "travel", "run", "follow", "climb", "cross"),
    "ring": ("chime", "strike", "sound", "hit"),
    "pull": ("tug", "pull on", "tug on"),
    "light": ("ignite", "turn on", "switch on", "kindle"),
    "extinguish": ("turn off", "switch off", "put out", "douse", "snuff"),
    "inventory": ("i", "inv", "pockets"),
    "exits": ("directions", "ways"),
    "listen": ("listen to", "hear"),
    "help": ("commands", "?"),
    "wait": ("z",),
    "load": ("restore",),
    "save": ("save game",),
}
ALIASES = {alias: verb for verb, names in VERBS.items() for alias in names}
FILLERS = {"the", "a", "an", "please"}
PREPOSITIONS = {
    "with",
    "using",
    "on",
    "in",
    "into",
    "inside",
    "from",
    "to",
    "at",
    "through",
}


@dataclass(frozen=True)
class Intent:
    verb: str
    noun: str = ""
    preposition: str = ""
    other: str = ""
    twice: bool = False


def words(text):
    tokens = re.findall(r"[\w'-]+", text.casefold().replace("_", " "))
    return " ".join(w for w in tokens if w not in FILLERS)


def parse(text: str) -> Intent:
    clean = text.strip().casefold()
    if clean == "?":
        return Intent("help")
    # Slot names are literal and never processed as game nouns.
    first, _, tail = clean.partition(" ")
    if first in ("save", "load", "restore"):
        return Intent(
            ALIASES.get(first, first), "" if tail.strip() == "game" else tail.strip()
        )
    tokens = words(clean).split()
    if not tokens:
        return Intent("")
    if len(tokens) == 1 and (
        tokens[0] in DIRECTIONS or tokens[0] in DIRECTIONS.values()
    ):
        return Intent("go", DIRECTIONS.get(tokens[0], tokens[0]))
    pair = " ".join(tokens[:2])
    if pair in ALIASES:
        verb, args = ALIASES[pair], tokens[2:]
    else:
        verb, args = ALIASES.get(tokens[0], tokens[0]), tokens[1:]
    if verb == "pick" and args and args[-1] == "up":
        verb, args = "take", args[:-1]
    if verb == "put" and args and args[-1] == "down":
        verb, args = "drop", args[:-1]
    if verb in ("turn", "switch") and args and args[-1] in ("on", "off"):
        verb, args = ("light" if args[-1] == "on" else "extinguish"), args[:-1]
    if verb == "look" and args:
        verb = "examine"
    if verb == "go":
        while len(args) > 1 and args[0] in (
            "to",
            "toward",
            "towards",
            "through",
            "into",
            "along",
        ):
            args.pop(0)
        dest = " ".join(args)
        return Intent("go", DIRECTIONS.get(dest, dest))
    if args and args[0] in ("at", "on", "to", "with", "into", "through"):
        args.pop(0)
    twice = False
    if verb in ("ring", "pull", "answer", "reply", "use", "knock"):
        twice = any(w in ("twice", "two", "2") for w in args)
        args = [
            w
            for w in args
            if w not in ("twice", "two", "2", "times", "once", "again", "back")
        ]
    for i, w in enumerate(args[1:], 1):
        if w in PREPOSITIONS:
            return Intent(verb, " ".join(args[:i]), w, " ".join(args[i + 1 :]), twice)
    return Intent(verb, " ".join(args), twice=twice)
