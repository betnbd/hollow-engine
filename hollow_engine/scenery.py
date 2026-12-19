"""Compile an authored room into a timed description and ordered, reusable layers."""

from __future__ import annotations

from dataclasses import dataclass, replace

from .art.custom import FIELDS, animation
from .art.model import (
    ALIASES,
    DENSITY,
    DEPTH,
    LAYERS,
    POSITIONS,
    TIMES,
    WEATHER,
    WINDS,
    Element,
    Environment,
    Scene,
)
from .schema import (
    boolean,
    choose,
    identifier,
    lines,
    mapping,
    names,
    reference,
    require,
    seconds,
    sequence,
)


@dataclass(frozen=True)
class Layer:
    element: Element
    depth: int
    when: object = True
    light: object = None
    opened: object = None
    min_detail: int = 1
    max_detail: int = 5
    min_height: int = 0
    min_width: int = 0


@dataclass(frozen=True)
class ScenePlan:
    environment: Environment
    layers: tuple[Layer, ...]
    intro: tuple[tuple[float, str], ...]
    duration: float

    def resolve(self, game, frame):
        """Resolve object locations and delayed visual cues at the current time."""
        elements = []
        for layer in self.layers:
            if not (
                layer.min_detail <= frame.detail <= layer.max_detail
                and frame.height >= layer.min_height
                and frame.width >= layer.min_width
            ):
                continue
            e = layer.element
            obj = e.object_id
            if obj and not game.here(obj):
                continue
            if not game.matches(layer.when, now=frame.now):
                continue
            light = (
                obj in game.lit
                if layer.light is None
                else game.matches(layer.light, now=frame.now)
            )
            opened = (
                obj in game.opened
                if layer.opened is None
                else game.matches(layer.opened, now=frame.now)
            )
            elements.append(
                replace(e, lit=light, opened=opened) if light or opened else e
            )
        return Scene(tuple(elements), self.environment)


def narration(room, at):
    intro = []
    reveals = {}
    if "discovery" not in room:
        paragraphs = lines(room.get("description", room["name"]), at + ".description")
        intro = [(0, s) for s in paragraphs]
    else:
        require("description" not in room, at, "choose description or discovery")
        for i, step in enumerate(sequence(room["discovery"], at + ".discovery")):
            path = f"{at}.discovery[{i}]"
            mapping(step, path, {"text", "reveal", "at"})
            start = seconds(
                step.get(
                    "at", intro[-1][0] + len(intro[-1][1]) / 44 + 0.25 if intro else 0
                ),
                path + ".at",
            )
            require(
                not intro or start >= intro[-1][0],
                path + ".at",
                "put discoveries in time order",
            )
            intro.append((start, " ".join(lines(step.get("text"), path + ".text"))))
            for layer_id in names(step.get("reveal", []), path + ".reveal"):
                require(
                    layer_id not in reveals,
                    path + ".reveal",
                    f"duplicate reveal {layer_id!r}",
                )
                reveals[layer_id] = start
        require(intro, at + ".discovery", "give the player at least one line")
    return tuple(intro), reveals


def compile_scene(room, refs, at):
    intro, reveals = narration(room, at)
    env = mapping(
        room.get("environment", {}), at + ".environment", {"time", "weather", "wind"}
    )
    environment = Environment(
        choose(env.get("time", "night"), TIMES, at + ".environment.time"),
        choose(env.get("wind", "gentle"), WINDS, at + ".environment.wind"),
        choose(env.get("weather", "clear"), WEATHER, at + ".environment.weather"),
    )
    layers = []
    ids = set()
    for i, entry in enumerate(sequence(room.get("scene", []), at + ".scene")):
        path = f"{at}.scene[{i}]"
        item = (
            {"type": entry}
            if isinstance(entry, str)
            else mapping(
                entry,
                path,
                {
                    "id",
                    "type",
                    "position",
                    "offset",
                    "layer",
                    "animated",
                    "density",
                    "count",
                    "when",
                    "lit",
                    "open",
                    "object",
                    "delay",
                    "min_detail",
                    "max_detail",
                    "min_height",
                    "min_width",
                    "interactive",
                    "windows",
                    *FIELDS,
                },
            )
        )
        name = identifier(item.get("type"), path + ".type")
        kind = reference(ALIASES.get(name, name), DEPTH, path + ".type", "asset")
        require(
            kind == "sprite" or not FIELDS.intersection(item),
            path,
            "use type sprite for custom drawings",
        )
        key = identifier(item.get("id", name), path + ".id")
        require(
            key not in ids,
            path + ".id",
            f"duplicate layer {key!r}, give each instance a unique id",
        )
        ids.add(key)
        pos = item.get("position", "auto")
        if isinstance(pos, list):
            require(
                len(pos) == 2 and all(type(v) is int and 0 <= v <= 100 for v in pos),
                path + ".position",
                "expected [x, y] in whole percentages, 0 to 100",
            )
            pos = tuple(pos)
        else:
            choose(pos, ("auto", *POSITIONS), path + ".position")
        offset = item.get("offset", [0, 0])
        require(
            isinstance(offset, list)
            and len(offset) == 2
            and all(type(v) is int and -132 <= v <= 132 for v in offset),
            path + ".offset",
            "expected [dx, dy] in cells between -132 and 132",
        )
        depth = item.get("layer", DEPTH[kind])
        if isinstance(depth, str):
            depth = reference(depth, LAYERS, path + ".layer", "depth name")
            depth = LAYERS[depth]
        require(
            type(depth) is int and -100 <= depth <= 100,
            path + ".layer",
            "expected a depth between -100 and 100",
        )
        count = item.get("count")
        if "count" in item:
            require(
                type(count) is int and 1 <= count <= 512,
                path + ".count",
                "expected a number from 1 to 512",
            )
        obj = item.get("object")
        if (
            boolean(item.get("interactive", False), path + ".interactive")
            and obj is None
        ):
            obj = key
        if obj is not None:
            reference(obj, refs.objects, path + ".object", "object")
        element = Element(
            kind,
            pos,
            reveals.get(key, 0) + seconds(item.get("delay", 0), path + ".delay"),
            boolean(item.get("animated", True), path + ".animated"),
            choose(item.get("density", "medium"), DENSITY, path + ".density"),
            count,
            object_id=obj,
            offset=tuple(offset),
            clip=animation(item, path) if kind == "sprite" else None,
        )
        for prop in ("lit", "open", "when"):
            if prop in item:
                refs.condition(item[prop], path + "." + prop)
        light = item.get("lit")
        if "windows" in item:
            require(
                kind == "cottage" and light is None,
                path + ".windows",
                "use only on a cottage without lit",
            )
            light = choose(item["windows"], ("lit", "dark"), path + ".windows") == "lit"
        small, big, height = (
            item.get("min_detail", 1),
            item.get("max_detail", 5),
            item.get("min_height", 0),
        )
        require(
            type(small) is int and type(big) is int and 1 <= small <= big <= 5,
            path,
            "detail bounds must be 1 to 5 in order",
        )
        require(
            type(height) is int and 0 <= height <= 34,
            path + ".min_height",
            "expected a height from 0 to 34",
        )
        width = item.get("min_width", 0)
        require(
            type(width) is int and 0 <= width <= 132,
            path + ".min_width",
            "expected a width from 0 to 132",
        )
        layers.append(
            Layer(
                element,
                depth,
                item.get("when", True),
                light,
                item.get("open"),
                small,
                big,
                height,
                width,
            )
        )
    for key in reveals:
        reference(key, ids, at + ".discovery.reveal", "scene id")
    weather = environment.weather
    effects = (
        ("rain", "lightning")
        if weather == "storm"
        else ()
        if weather == "clear"
        else (weather,)
    )
    for effect in effects:
        if not any(layer.element.kind == effect for layer in layers):
            layers.append(Layer(Element(effect), DEPTH[effect]))
    layers.sort(key=lambda layer: layer.depth)
    prose = max(start + len(line) / 44 for start, line in intro)
    last = max((layer.element.start for layer in layers), default=0)
    duration = seconds(
        room.get("duration", max(prose, last + 2.1 if layers else 0)), at + ".duration"
    )
    require(
        duration >= max(prose, last),
        at + ".duration",
        "duration cuts off a discovery or layer",
    )
    return ScenePlan(environment, tuple(layers), intro, duration)
