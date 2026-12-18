"""The Hollow, a one-room example of the five art styles."""

import re

from hollow_engine import Game, Room

from .render import art

INTRO = (
    (0.0, "Moonrise. The pines part around a clearing."),
    (1.4, "Across the hollow, a cottage stands dark."),
    (2.25, "A brass bell hangs here, its cord within reach."),
)
ENDING = (
    "Two notes cross the hollow. A window fills with light.",
    "Fireflies mark a path through the grass.",
    'From the cottage, your own voice calls, "You made it."',
)
ECHO = (
    "A low note rolls into the trees.",
    "From the dark cottage comes an answer.",
    "Two quick chimes. Then silence.",
)


def draw(game, frame):
    lit = game.light_at is not None and frame.now >= game.light_at
    return art(
        frame.detail,
        frame.width,
        frame.height,
        frame.now,
        frame.elapsed,
        game.rings,
        lit,
    )


class Clearing(Game):
    def __init__(self, now=0, detail=3):
        room = Room(INTRO, draw, duration=4.3, fallback=Clearing.interact)
        super().__init__("The Hollow", {"clearing": room}, now=now, detail=detail)

    def restart(self, now):
        super().restart(now)
        self.rings = []
        self.light_at = None

    def interact(self, words, now):
        words = re.sub(r"\b(the|a|at|on|please|brass|old|to)\b", " ", words.lower())
        cmd = " ".join(re.findall(r"[a-z0-9]+", words))
        verb, _, obj = cmd.partition(" ")
        if cmd in ("help", "commands"):
            self.reply = (
                "Look around, examine something, listen, pull a cord.",
                "Press 1-5 at an empty prompt or type DETAIL 5.",
                "REPLAY starts over. QUIT leaves the hollow.",
            )
        elif cmd in ("look", "l", "look around", "look clearing"):
            self.reply = ENDING if self.light_at else tuple(line for _, line in INTRO)
        elif cmd in ("listen", "listen bell", "wait", "listen echo"):
            if self.light_at:
                self.reply = (
                    "Your voice is humming inside the cottage.",
                    "You know the tune.",
                )
            elif self.rings:
                self.reply = (
                    "You count the answering notes again. One, two.",
                    "Perhaps you should ring twice, too.",
                )
            else:
                self.reply = (
                    "The cord taps against the post in the wind.",
                    "Somewhere a floorboard creaks.",
                )
        elif verb in (
            "ring",
            "pull",
            "tug",
            "sound",
            "strike",
            "use",
            "hit",
            "chime",
            "answer",
            "reply",
        ) and (
            not obj
            or set(obj.split())
            <= {
                "bell",
                "rope",
                "cord",
                "clapper",
                "twice",
                "again",
                "two",
                "2",
                "times",
                "once",
                "back",
                "echo",
            }
        ):
            twice = bool({"twice", "two", "2"} & set(obj.split()))
            second = bool(self.rings)
            self.rings = [now, now + 0.49] if twice else [now]
            if self.light_at:
                self.reply = (
                    "This time the voice laughs.",
                    '"I heard you the first time."',
                )
            elif twice or second:
                self.light_at = now + (1.12 if twice else 0.64)
                self.reply = (
                    ENDING
                    if twice
                    else (
                        "The second note lights a window across the hollow.",
                        *ENDING[1:],
                    )
                )
            else:
                self.reply = ECHO
        elif verb in ("examine", "x", "inspect", "look", "read", "study") and obj in (
            "bell",
            "cord",
            "rope",
            "clapper",
            "post",
        ):
            self.reply = (
                "Two tally marks cut through the green on the brass.",
                "The cord is worn smooth where a hand would pull it.",
            )
        elif any(
            noun in cmd.split()
            for noun in (
                "house",
                "cottage",
                "window",
                "path",
                "door",
                "go",
                "walk",
                "enter",
                "north",
                "n",
            )
        ):
            self.reply = (
                (
                    "The path leads to a door just beginning to open.",
                    "Here the first scene ends. REPLAY or QUIT.",
                )
                if self.light_at
                else (
                    "No path leads up to the cottage.",
                    "Perhaps you can call someone with the bell.",
                )
            )
        elif cmd in ("i", "inventory"):
            self.reply = ("Empty pockets. Two free hands.",)
        elif cmd in (
            "look trees",
            "examine trees",
            "look pines",
            "look moon",
            "look grass",
            "look fireflies",
        ):
            self.reply = ("Fireflies wink in the grass. A breeze stirs the pines.",)
        else:
            self.reply = ("Try EXAMINE BELL, LISTEN, or HELP.",)

    def story(self, now):
        if self.reply is None:
            return super().story(now)
        if self.reply == ECHO:
            age = now - self.rings[0]
            return self.reply[: 1 + int(age > 0.65) + int(age > 1.24)]
        if self.light_at and self.reply[-1] == ENDING[-1]:
            if now < self.light_at:
                return ("The brass swings out over the grass...",)
            return self.reply[
                : 1 + int(now >= self.light_at + 0.45) + int(now >= self.light_at + 1.1)
            ]
        return self.reply
