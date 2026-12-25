"""Versioned save slots. No clock readings or transient animation state on disk."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from .schema import containment_cycle, openable

SLOT = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
SAVE_LIMIT = 1_000_000


class SaveError(ValueError):
    pass


def save_directory():
    if override := os.getenv("HOLLOW_SAVE_DIR"):
        return Path(override).expanduser()
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return data / "hollow-engine" / "saves"


def snapshot(game):
    return {
        "schema": 1,
        "game": game.project.id,
        "location": game.location,
        "previous": game.previous,
        "visited": sorted(game.visited),
        "flags": game.state.copy(),
        "places": game.places.copy(),
        "inventory": sorted(game.inventory),
        "open": sorted(game.opened),
        "locked": sorted(game.locked),
        "lit": sorted(game.lit),
        "finished": game.finished,
    }


def _validate(data, project):
    rooms, objects = project.rooms, project.objects
    if (
        not isinstance(data, dict)
        or type(data.get("schema")) is not int
        or data["schema"] != 1
        or data.get("game") != project.id
    ):
        raise SaveError("This save belongs to another game or version.")
    groups = {}
    for prop in ("open", "locked", "lit", "visited", "inventory"):
        if not isinstance(data[prop], list):
            raise SaveError("Invalid save list.")
        groups[prop] = set(data[prop])
        if len(groups[prop]) != len(data[prop]):
            raise SaveError("Invalid save list.")
        if not groups[prop] <= (rooms if prop == "visited" else objects).keys():
            raise SaveError("This save refers to an unknown room or object.")
    if data["location"] not in groups["visited"] or (
        data["previous"] is not None and data["previous"] not in groups["visited"]
    ):
        raise SaveError("Invalid location.")
    flags = data["flags"]
    if (
        not isinstance(flags, dict)
        or flags.keys() != project.data.get("flags", {}).keys()
        or not all(type(v) is bool for v in flags.values())
        or type(data["finished"]) is not bool
    ):
        raise SaveError("Incompatible story flags.")
    places = data["places"]
    if not isinstance(places, dict) or places.keys() != objects.keys():
        raise SaveError("The game's objects have changed.")
    if (
        groups["open"] & groups["locked"]
        or any(not openable(objects[k]) for k in data["open"] + data["locked"])
        or any("lit" not in objects[k] for k in data["lit"])
    ):
        raise SaveError("Invalid object state.")
    parents = {}
    for name, place in places.items():
        obj = objects[name]
        if name in groups["inventory"] and (
            place is not None or not obj.get("portable")
        ):
            raise SaveError("Invalid inventory.")
        original = "in:" + obj["inside"] if "inside" in obj else project.homes[name]
        if not obj.get("portable") and place != original:
            raise SaveError("A fixed object moved.")
        if isinstance(place, str) and place.startswith("in:"):
            parent = place[3:]
            if not objects[parent].get("container"):
                raise SaveError("Invalid container.")
            parents[name] = parent
        elif place is not None and place not in rooms:
            raise SaveError("Unknown item location.")
    if containment_cycle(parents):
        raise SaveError("Invalid container.")
    return groups


def restore(game, data, now):
    """Validate the entire slot before changing even one field."""
    try:
        groups = _validate(data, game.project)
    except (TypeError, KeyError, AttributeError) as exc:
        raise SaveError("Incomplete or incompatible save.") from exc
    game.visited = groups["visited"]
    game.enter(data["location"], now)
    game.previous = data["previous"]
    game.inventory = groups["inventory"]
    game.lit = groups["lit"]
    game.locked = groups["locked"]
    game.opened = groups["open"]
    game.places = data["places"].copy()
    game.state = data["flags"].copy()
    game.finished = data["finished"]
    game.cues.clear()
    game.visible_at.clear()


class SaveStore:
    def __init__(self, project_id, directory=None):
        self.folder = (
            Path(directory) if directory is not None else save_directory()
        ) / project_id

    def path(self, name):
        if not SLOT.fullmatch(name):
            raise SaveError(
                "Use 1-32 letters or digits with optional hyphens and underscores."
            )
        return self.folder / (name + ".json")

    def list(self):
        return sorted(
            p.stem
            for p in self.folder.glob("*.json")
            if SLOT.fullmatch(p.stem) and p.is_file()
        )

    def write(self, name, data):
        path = self.path(name)
        self.folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=self.folder, mode="w", encoding="utf-8", delete=False
        ) as tmp:
            filename = tmp.name
            try:
                json.dump(data, tmp, indent=2, sort_keys=True)
                if tmp.tell() > SAVE_LIMIT:
                    raise SaveError("Save is too large.")
                tmp.flush()
                os.fsync(tmp.fileno())
            except BaseException:
                Path(filename).unlink(missing_ok=True)
                raise
        try:
            os.replace(filename, path)
        finally:
            Path(filename).unlink(missing_ok=True)

    def read(self, name):
        path = self.path(name)
        try:
            with path.open("rb") as f:
                data = f.read(SAVE_LIMIT + 1)
        except FileNotFoundError as exc:
            raise SaveError(f"No save named {name}.") from exc
        if len(data) > SAVE_LIMIT:
            raise SaveError("Save is too large.")
        try:
            return json.loads(data.decode("utf-8"))
        except (ValueError, RecursionError) as exc:
            raise SaveError("Unreadable save file.") from exc
