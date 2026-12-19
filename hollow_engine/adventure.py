"""A session for an authored adventure, independent of the terminal event loop."""

from __future__ import annotations

from collections import deque
from dataclasses import replace

from .art import render
from .game import Game, Room
from .interaction import dispatch
from .parser import parse
from .schema import lines, many
from .storage import SaveError, SaveStore, restore, snapshot


def draw(game, frame):
    if frame.elapsed >= game.room.reveal_time:
        frame = replace(frame, elapsed=float("inf"))
    return render(game.scene(frame), frame, game.cues)


class Adventure(Game):
    def __init__(self, project, *, now=0, detail=3, start=None, save_dir=None):
        self.project = project
        self.saves = SaveStore(project.id, save_dir)
        rooms = {}
        first = start or project.start
        for key in dict.fromkeys((first, *project.rooms)):
            plan = project.plans[key]
            rooms[key] = Room(
                plan.intro,
                draw,
                exits={k: v["to"] for k, v in project.exits[key].items()},
                duration=plan.duration,
            )
        super().__init__(project.title, rooms, now=now, detail=detail)

    @property
    def definition(self):
        return self.project.rooms[self.location]

    def restart(self, now):
        self.previous = None
        self.location = None
        self.undo_stack = deque(maxlen=32)
        self.cues = {}
        self.visible_at = {}
        self.finished = False
        super().restart(now)
        self.state = self.project.data.get("flags", {}).copy()
        objects = self.project.objects
        self.places = {
            key: "in:" + obj["inside"] if "inside" in obj else self.project.homes[key]
            for key, obj in objects.items()
        }
        self.opened = {key for key, obj in objects.items() if obj.get("open")}
        self.locked = {key for key, obj in objects.items() if obj.get("locked")}
        self.lit = {key for key, obj in objects.items() if obj.get("lit")}

    def enter(self, location, now):
        self.previous = self.location
        self.focus = None
        self.question = None
        self.timing = None
        super().enter(location, now)

    def scene(self, frame):
        return self.project.plans[self.location].resolve(self, frame)

    def name(self, key):
        return self.project.objects[key].get("name", key.replace("_", " "))

    def _reachable(self, key, *, inventory, conditions):
        while True:
            obj = self.project.objects[key]
            if key in self.inventory:
                return inventory
            if conditions and not self.matches(obj.get("when", True)):
                return False
            place = self.places[key]
            if not place or not place.startswith("in:"):
                return place == self.location
            key = place[3:]
            if key not in self.opened:
                return False

    def visible(self, key):
        return self._reachable(key, inventory=True, conditions=True)

    def here(self, key):
        return self._reachable(key, inventory=False, conditions=True)

    def move_item(self, key, place=None, *, carry=False):
        self.places[key] = place
        if carry:
            self.inventory.add(key)
        else:
            self.inventory.discard(key)

    def matches(self, conditions, intent=None, other=None, now=None):
        if type(conditions) is bool:
            return conditions
        for condition in many(conditions):
            negate = condition.startswith("not ")
            test, _, arg = condition.removeprefix("not ").partition(" ")
            if test == "twice":
                yes = bool(intent and intent.twice)
            elif test == "finished":
                yes = self.finished
            elif not arg:
                yes = self.state[test] and (
                    now is None or now >= self.visible_at.get(test, 0)
                )
            elif test == "with":
                yes = other == arg
            elif test == "target":
                yes = bool(intent and intent.noun and arg == self.focus)
            elif test == "in":
                yes = self.location == arg
            elif test == "has":
                yes = arg in self.inventory
            elif test == "here":
                yes = self._reachable(arg, inventory=False, conditions=False)
            elif test == "visited":
                yes = arg in self.visited
            elif test == "lit":
                yes = arg in self.lit
            elif test == "open":
                yes = arg in self.opened
            elif test == "locked":
                yes = arg in self.locked
            else:
                raise ValueError(f"Unknown condition {test!r}")
            if yes == negate:
                return False
        return True

    def say(self, *parts):
        self.timing = None
        super().say(*parts)

    def story(self, now):
        if self.timing is None:
            return super().story(now)
        start, pending, beats = self.timing
        if now < start:
            return (pending,) if pending else ()
        if beats:
            return self.reply[: sum(now >= start + offset for offset in beats)]
        return self.reply

    def run_rules(self, rules, intent, other, now):
        """Run only the first matching rule, keeping game time separate from prose."""
        if rules is None:
            return False
        for rule in many(rules):
            if isinstance(rule, str):
                self.say(*lines(rule))
                return True
            if self.matches(rule.get("when", True), intent, other):
                self.apply(rule, intent, now)
                return True
        return False

    def apply(self, rule, intent, now):
        start = now + rule.get("delay", 0)
        if key := rule.get("animate"):
            self.cues[key] = [now, now + 0.49] if intent.twice else [now]
        for key in many(rule.get("set", [])):
            self.state[key] = True
            self.visible_at[key] = start
        for key in many(rule.get("clear", [])):
            self.state[key] = False
            self.visible_at.pop(key, None)
        for op in ("give", "remove"):
            for key in many(rule.get(op, [])):
                self.move_item(key, carry=op == "give")
        for op, field, value in (
            ("open", self.opened, True),
            ("close", self.opened, False),
            ("lock", self.locked, True),
            ("unlock", self.locked, False),
            ("light", self.lit, True),
            ("extinguish", self.lit, False),
        ):
            for key in many(rule.get(op, [])):
                if op == "lock":
                    self.opened.discard(key)
                if op == "open":
                    self.locked.discard(key)
                if value:
                    field.add(key)
                else:
                    field.discard(key)
        if "go" in rule:
            self.enter(rule["go"], now)
        if rule.get("end"):
            self.finished = True
        if "text" in rule:
            self.say(*lines(rule["text"]))
            if start > now or "beats" in rule:
                self.timing = start, rule.get("pending"), rule.get("beats")

    def save_command(self, intent, now):
        slot = intent.noun or "quick"
        try:
            if intent.verb == "saves":
                self.say(
                    "Saved games — " + (", ".join(self.saves.list()) or "none yet.")
                )
            elif intent.verb == "save":
                self.saves.write(slot, snapshot(self))
                self.say(f"Saved as {slot}.")
            else:
                restore(self, self.saves.read(slot), now)
                self.undo_stack.clear()
                self.say(
                    f"Restored {slot}. {self.definition['name']}.",
                    "Type LOOK to get your bearings.",
                )
        except (SaveError, OSError) as exc:
            self.say(str(exc))

    def handle(self, cmd, now):
        intent = parse(cmd)
        if intent.verb in ("save", "load", "saves"):
            self.save_command(intent, now)
        elif intent.verb == "undo":
            if not self.undo_stack:
                self.say("Nothing to undo.")
                return
            restore(self, self.undo_stack.pop(), now)
            self.say(f"Undone. {self.definition['name']}.")
        else:
            before = snapshot(self)
            dispatch(self, intent, now)
            if snapshot(self) != before:
                self.undo_stack.append(before)
