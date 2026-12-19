"""Deterministic room and command handling. Times are monotonic seconds."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Frame:
    """The art area excludes the heading, prose and input prompt."""

    width: int
    height: int
    now: float
    elapsed: float
    detail: int


@dataclass
class Room:
    """A room definition holds no player state and can be shared by sessions."""

    intro: Sequence[tuple[float, str]] = ()
    draw: Callable[[Game, Frame], Iterable[str]] | None = None
    actions: Mapping[str, Callable[[Game, str, float], None]] = field(
        default_factory=dict
    )
    exits: Mapping[str, str] = field(default_factory=dict)
    duration: float | None = None
    fallback: Callable[[Game, str, float], None] | None = None

    @property
    def reveal_time(self):
        if self.duration is not None:
            return self.duration
        return max((delay + len(line) / 44 for delay, line in self.intro), default=0.0)


class Game:
    """A live session. Each command and frame receives its time from the caller."""

    def __init__(
        self, title: str, rooms: Mapping[str, Room], *, now: float = 0, detail: int = 3
    ):
        if not rooms:
            raise ValueError("A game needs at least one room")
        if detail not in range(1, 6):
            raise ValueError("Detail must be 1 through 5")
        for key, room in rooms.items():
            for target in room.exits.values():
                if target not in rooms:
                    raise ValueError(f"Unknown exit from {key!r} to {target!r}")
        self.title = title
        self.rooms = rooms
        self.detail = detail
        self.restart(now)

    @property
    def room(self):
        return self.rooms[self.location]

    def restart(self, now):
        self.state = {}
        self.inventory = set()
        self.visited = set()
        self.enter(next(iter(self.rooms)), now)

    def enter(self, location, now):
        """Enter a room, skipping its discovery sequence on subsequent visits."""
        if location not in self.rooms:
            raise KeyError(location)
        self.location = location
        self.start = now
        self.reply = None
        if location in self.visited:
            self.skip(now)
        self.visited.add(location)

    def skip(self, now):
        self.start = min(self.start, now - self.room.reveal_time - 0.01)

    def say(self, *lines: str):
        self.reply = lines

    def story(self, now):
        if self.reply is not None:
            return self.reply
        return [
            line[: max(0, int((now - self.start - delay) * 44))]
            for delay, line in self.room.intro
        ]

    def command(self, words, now):
        """Return False only when the player requests exit."""
        cmd = " ".join(words.lower().split())
        setting = re.fullmatch(r"(?:(?:detail|graphics) )?([1-5])", cmd)
        if setting:
            self.detail = int(setting[1])
            return True
        if cmd in ("quit", "q", "exit"):
            return False
        if cmd in ("restart", "replay"):
            self.restart(now)
            return True
        self.skip(now)
        self.handle(cmd, now)
        return True

    def handle(self, cmd, now):
        """Dispatch a normalized command after the session controls."""
        room = self.room
        if cmd in room.actions:
            room.actions[cmd](self, cmd, now)
        elif cmd.removeprefix("go ") in room.exits:
            self.enter(room.exits[cmd.removeprefix("go ")], now)
        elif room.fallback:
            room.fallback(self, cmd, now)
        elif cmd in ("look", "l"):
            self.reply = None
        elif cmd in ("i", "inventory"):
            self.say(", ".join(sorted(self.inventory)) or "Empty pockets.")
        elif cmd == "help":
            self.say(
                "Try "
                + ", ".join([*room.actions, *room.exits, "look", "inventory"])
                + ".",
                "Press 1-5 to change detail. REPLAY restarts. QUIT exits.",
            )
        else:
            self.say("Try HELP for available commands.")

    def art(self, width, height, now):
        if self.room.draw is None:
            return [""] * height
        frame = Frame(width, height, now, now - self.start, self.detail)
        return self.room.draw(self, frame)
