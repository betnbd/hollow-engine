"""Read and validate a directory of YAML rooms or a compiled project mapping."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import ClassVar

from .parser import words
from .scenery import ScenePlan, compile_scene
from .schema import (
    ProjectError,
    References,
    boolean,
    containment_cycle,
    identifier,
    lines,
    mapping,
    names,
    reference,
    require,
    text,
)

ROOT_FIELDS = {"schema", "id", "title", "start", "flags", "rooms", "walkthrough"}
ROOM_FIELDS = {
    "id",
    "name",
    "description",
    "discovery",
    "environment",
    "scene",
    "duration",
    "exits",
    "objects",
    "actions",
    "hint",
}
OBJECT_FIELDS = {
    "name",
    "aliases",
    "description",
    "portable",
    "inside",
    "container",
    "open",
    "locked",
    "key",
    "lit",
    "when",
    "actions",
}
EXTENSIONS = (".yaml", ".yml", ".json")


@dataclass(frozen=True)
class Project:
    """Read-only definitions shared by independent sessions."""

    data: dict
    plans: dict[str, ScenePlan]
    objects: dict
    homes: dict
    exits: dict
    root: Path | None = None

    @property
    def rooms(self):
        return self.data["rooms"]

    @property
    def start(self):
        return self.data["start"]

    @property
    def id(self):
        return self.data["id"]

    @property
    def title(self):
        return self.data["title"]


def _check_object(name, obj, refs, homes, at):
    text(obj.get("name", name), at + ".name")
    names(obj.get("aliases", []), at + ".aliases")
    if "description" in obj:
        lines(obj["description"], at + ".description")
    for field in ("container", "open", "locked", "lit", "portable"):
        if field in obj:
            boolean(obj[field], at + "." + field)
    require(
        not (obj.get("locked") and obj.get("open")), at, "cannot be open and locked"
    )
    if "inside" in obj:
        parent = reference(obj["inside"], refs.objects, at + ".inside", "container")
        require(
            refs.objects[parent].get("container") and homes[parent] == homes[name],
            at + ".inside",
            "expected a container in the same room",
        )
    if "key" in obj:
        key = reference(obj["key"], refs.objects, at + ".key", "object")
        require(
            refs.objects[key].get("portable") and key != name,
            at + ".key",
            "expected another portable object",
        )
    refs.condition(obj.get("when", True), at + ".when")
    refs.actions(obj.get("actions", {}), at + ".actions")


def _check_exits(room, refs, at):
    exits = {}
    seen = set()
    for key, value in mapping(room.get("exits", {}), at + ".exits").items():
        path = f"{at}.exits.{key}"
        text(key, path)
        config = (
            {"to": value}
            if isinstance(value, str)
            else mapping(value, path, {"to", "aliases", "when", "blocked", "hidden"})
        )
        reference(config.get("to"), refs.rooms, path + ".to", "room")
        for alias in [key, *names(config.get("aliases", []), path + ".aliases")]:
            name = words(alias)
            require(
                name and name not in seen,
                path,
                f"duplicate or empty exit name {alias!r}",
            )
            seen.add(name)
        if "blocked" in config:
            lines(config["blocked"], path + ".blocked")
        boolean(config.get("hidden", False), path + ".hidden")
        refs.condition(config.get("when", True), path + ".when")
        exits[key] = config
    return exits


def compile_project(data, *, root=None, sources=None):
    """Validate a self-contained mapping, including references across files."""
    sources = sources or {}
    source = sources.get(None, "game")
    mapping(data, source, ROOT_FIELDS)
    schema = data.get("schema", 1)
    require(
        type(schema) is int and schema == 1, source + ".schema", "expected schema 1"
    )
    identifier(data.get("id"), source + ".id")
    text(data.get("title"), source + ".title")
    rooms = mapping(data.get("rooms"), source + ".rooms")
    require(rooms, source, "add a room in rooms/ or in the rooms mapping")
    reference(data.get("start"), rooms, source + ".start", "starting room")
    flags = mapping(data.get("flags", {}), source + ".flags")
    for name, value in flags.items():
        identifier(name, source + ".flags")
        require(
            name not in ("twice", "finished", "not"),
            source + ".flags",
            f"reserved flag {name!r}",
        )
        boolean(value, source + ".flags." + name)
    names(data.get("walkthrough", []), source + ".walkthrough")
    objects, homes = {}, {}
    for key, room in rooms.items():
        at = sources.get(key, f"{source}.rooms.{key}")
        identifier(key, at)
        mapping(room, at, ROOM_FIELDS)
        require(
            room.get("id", key) == key, at + ".id", "room ID disagrees with mapping key"
        )
        text(room.get("name"), at + ".name")
        for name, obj in mapping(room.get("objects", {}), at + ".objects").items():
            identifier(name, at + ".objects")
            require(
                name not in objects, at + ".objects", f"duplicate object ID {name!r}"
            )
            objects[name] = mapping(obj, at + ".objects." + name, OBJECT_FIELDS)
            homes[name] = key

    refs = References(rooms, objects, flags)
    plans, exits = {}, {}
    for key, room in rooms.items():
        at = sources.get(key, f"{source}.rooms.{key}")
        for name, obj in room.get("objects", {}).items():
            _check_object(name, obj, refs, homes, at + ".objects." + name)
        refs.actions(room.get("actions", {}), at + ".actions")
        if "hint" in room:
            refs.actions({"hint": room["hint"]}, at)
        exits[key] = _check_exits(room, refs, at)
        plans[key] = compile_scene(room, refs, at)

    parents = {k: obj["inside"] for k, obj in objects.items() if "inside" in obj}
    if cycle := containment_cycle(parents):
        room = homes[cycle]
        at = sources.get(room, f"{source}.rooms.{room}")
        raise ProjectError(
            f"{at}.objects.{cycle}.inside: containment cycle at {cycle!r}"
        )
    return Project(data, plans, objects, homes, exits, root)


def _unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ProjectError(f"duplicate key {k!r}")
        result[k] = v
    return result


@lru_cache(maxsize=1)
def _yaml_loader():
    # Compiled adventures never import PyYAML.
    try:
        import yaml
    except ImportError as exc:
        raise ProjectError(
            "reading YAML requires PyYAML. Install the engine or run 'python3 -m pip install PyYAML'"
        ) from exc

    base = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

    class Loader(base):
        # Keep 'on', 'off', 'yes', 'no' and dates usable as ordinary prose.
        yaml_implicit_resolvers: ClassVar = {
            k: [
                pair for pair in values if not pair[0].endswith((":bool", ":timestamp"))
            ]
            for k, values in base.yaml_implicit_resolvers.items()
        }

        def construct_mapping(self, node, deep=False):
            pairs = self.construct_pairs(node, deep=deep)
            for (key, _), (key_node, _) in zip(pairs, node.value):
                if not isinstance(key, str):
                    raise ProjectError(
                        f"line {key_node.start_mark.line + 1}: keys must be text"
                    )
            return _unique(pairs)

    Loader.add_implicit_resolver(
        "tag:yaml.org,2002:bool",
        re.compile(r"^(true|false)$", re.IGNORECASE),
        list("tTfF"),
    )
    return yaml, Loader


def _yaml(source):
    yaml, loader = _yaml_loader()
    try:
        return yaml.load(source, Loader=loader)
    except (KeyError, AttributeError, OverflowError) as exc:
        # PyYAML's explicit scalar tags can fail outside its YAMLError hierarchy.
        raise ProjectError("invalid tagged YAML value") from exc
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f"line {mark.line + 1}, column {mark.column + 1}: " if mark else ""
        raise ProjectError(
            where + (getattr(exc, "problem", None) or "invalid YAML")
        ) from exc


def _read(path):
    try:
        source = path.read_text(encoding="utf-8")
        data = (
            json.loads(source, object_pairs_hook=_unique)
            if path.suffix == ".json"
            else _yaml(source)
        )
        return mapping(data, "document")
    except (OSError, ValueError, RecursionError) as exc:
        raise ProjectError(f"{path}: {exc}") from exc


def project_files(root):
    root = Path(root)
    manifest = [
        root / ("game" + suffix)
        for suffix in EXTENSIONS
        if (root / ("game" + suffix)).is_file()
    ]
    rooms = sorted(
        f
        for f in (root / "rooms").glob("*")
        if f.suffix in EXTENSIONS and f.is_file() and not f.name.startswith(".")
    )
    return manifest, rooms


def load_project(directory):
    root = Path(directory).expanduser().resolve()
    manifest, paths = project_files(root)
    require(len(manifest) == 1, root, "expected one game.yaml, game.yml or game.json")
    data = _read(manifest[0])
    sources = {None: str(manifest[0])}
    rooms = mapping(data.setdefault("rooms", {}), str(manifest[0]) + ".rooms")
    for path in paths:
        room = _read(path)
        key = identifier(room.get("id", path.stem), str(path) + ".id")
        require(key not in rooms, path, f"duplicate room ID {key!r}")
        sources[key] = str(path)
        rooms[key] = room
    return compile_project(data, root=root, sources=sources)
