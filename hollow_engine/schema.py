"""Validation for the story language. A rule is data, never evaluated Python."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .parser import parse


class ProjectError(ValueError):
    """An author-facing error, including the file and field where possible."""


def require(test, at, message):
    if not test:
        raise ProjectError(f"{at}: {message}")


def mapping(value, at, fields=None):
    require(isinstance(value, dict), at, "expected a mapping")
    for key in value:
        require(isinstance(key, str), at, f"expected a text key, got {key!r}")
        if fields is not None:
            require(key in fields, at, f"unknown field {key!r}")
    return value


def sequence(value, at):
    require(isinstance(value, list), at, "expected a list")
    return value


def identifier(value, at):
    require(
        isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value),
        at,
        "use a lowercase ID starting with a letter (letters, digits, hyphens and underscores, up to 64 characters)",
    )
    return value


def text(value, at):
    require(
        isinstance(value, str) and value.strip() and value.isprintable(),
        at,
        "expected non-empty printable text on one line",
    )
    return value


def lines(value, at="prose"):
    parts = value if isinstance(value, list) else [value]
    require(parts, at, "expected at least one line of text")
    result = []
    for part in parts:
        require(
            isinstance(part, str) and part.strip(),
            at,
            "expected a non-empty line of text",
        )
        result.extend(text(s, at) for s in part.rstrip("\n").split("\n") if s)
    return tuple(result)


def boolean(value, at):
    require(type(value) is bool, at, "expected true or false")
    return value


def seconds(value, at):
    require(
        type(value) in (float, int) and 0 <= value <= 3600 and math.isfinite(value),
        at,
        "expected a delay from 0 to 3600 seconds",
    )
    return value


def choose(value, choices, at):
    require(
        isinstance(value, str) and value in choices,
        at,
        f"choose one of {', '.join(choices)}",
    )
    return value


def reference(value, options, at, kind):
    require(
        isinstance(value, str) and value in options, at, f"unknown {kind} {value!r}"
    )
    return value


def names(value, at):
    return [text(n, at) for n in sequence(value, at)]


def many(value):
    return value if isinstance(value, list) else [value]


def containment_cycle(parents):
    """Return an object in a cycle, or None. Walk each parent link only once."""
    checked = set()
    for key in parents:
        if key in checked:
            continue
        chain = set()
        while key in parents and key not in checked:
            if key in chain:
                return key
            chain.add(key)
            key = parents[key]
        checked.update(chain)
    return None


@dataclass
class References:
    rooms: dict
    objects: dict
    flags: dict

    def condition(self, value, at):
        if type(value) is bool:
            return
        for term in many(value):
            term = text(term, at).removeprefix("not ")
            test, _, name = term.partition(" ")
            if not name:
                if test not in ("twice", "finished"):
                    reference(test, self.flags, at, "flag")
            elif test in ("visited", "in"):
                reference(name, self.rooms, at, "room")
            else:
                choose(
                    test, ("has", "here", "lit", "open", "locked", "with", "target"), at
                )
                reference(name, self.objects, at, "object")

    def actions(self, actions, at):
        for verb, value in mapping(actions, at).items():
            field = f"{at}.{verb}"
            identifier(verb, field)
            require(
                parse(verb).verb == verb,
                field,
                f"use the canonical verb {parse(verb).verb!r}",
            )
            rules = many(value)
            require(rules, field, "empty action")
            for i, rule in enumerate(rules):
                path = f"{field}[{i}]"
                if isinstance(rule, str):
                    lines(rule, path)
                    require(
                        i == len(rules) - 1,
                        path,
                        "move an unconditional reply to the end",
                    )
                    continue
                self.rule(rule, path)
                require(
                    "when" in rule or i == len(rules) - 1,
                    path,
                    "move a rule without a condition to the end",
                )

    def rule(self, rule, at):
        object_effects = {
            "give",
            "remove",
            "open",
            "close",
            "unlock",
            "lock",
            "light",
            "extinguish",
        }
        mapping(
            rule,
            at,
            object_effects
            | {
                "when",
                "text",
                "set",
                "clear",
                "go",
                "end",
                "animate",
                "delay",
                "pending",
                "beats",
            },
        )
        require(any(k in rule for k in ("text", "go")), at, "a rule needs text or go")
        self.condition(rule.get("when", True), f"{at}.when")
        for key, options, kind in (
            ("set", self.flags, "flag"),
            ("clear", self.flags, "flag"),
            *((k, self.objects, "object") for k in object_effects),
        ):
            for name in many(rule.get(key, [])):
                reference(name, options, f"{at}.{key}", kind)
                if key in ("give", "remove"):
                    require(
                        self.objects[name].get("portable"),
                        at,
                        f"{name} is not portable",
                    )
                if key in ("light", "extinguish"):
                    require("lit" in self.objects[name], at, f"define lit on {name}")
                if key in ("open", "close", "lock", "unlock"):
                    require(
                        openable(self.objects[name]), at, f"{name} cannot be opened"
                    )
        if "go" in rule:
            reference(rule["go"], self.rooms, at + ".go", "room")
        if "end" in rule:
            boolean(rule["end"], at + ".end")
        if "animate" in rule:
            reference(rule["animate"], self.objects, at + ".animate", "object")
        if "text" in rule:
            lines(rule["text"], at + ".text")
        seconds(rule.get("delay", 0), at + ".delay")
        if "pending" in rule:
            text(rule["pending"], at + ".pending")
        if "beats" in rule:
            beats = sequence(rule["beats"], at + ".beats")
            for b in beats:
                seconds(b, at + ".beats")
            require(
                "text" in rule
                and len(beats) == len(lines(rule["text"]))
                and beats[0] == 0
                and beats == sorted(beats),
                at + ".beats",
                "use one time per line, in order, starting at zero",
            )


def openable(obj):
    return obj.get("container") or any(k in obj for k in ("open", "key", "locked"))
