# Python API

The terminal host accepts ordinary Python games and adventures loaded from data. Each session has its own mutable state. Times are monotonic seconds supplied by the caller.

## Drive an authored game

From a checkout with PyYAML installed, run this script in the repository root.

```python
from hollow_engine import Adventure, load_project, screen

project = load_project("examples/the_hollow")
game = Adventure(project, now=0, detail=4)
game.command("ring the bell twice", 5)
assert game.state["answered"]
assert game.location == "clearing"
lines, cursor = screen(game, 7.9, (100, 32), "")
print("\n".join(lines) + "\033[0m")
game.command("north", 8)
assert game.location == "porch"
```

`compile_project(mapping)` validates a self-contained mapping with inline rooms. `load_project(directory)` collects room files before doing the same work. Invalid data raises `ProjectError`. Treat a project's definitions as read-only. Give `Adventure` a `save_dir` for test isolation or a `start` room ID for a different entrance.

`game.command(text, now)` returns false when the player wants to quit. Inspect `game.story(now)`, `game.inventory`, `game.state`, `game.visited`, `game.location` and `game.finished` to test a solution. A second `Adventure(project)` starts independently. The [play tests](../tests/test_play.py) cover complete routes.

## Write a Python room

This example uses the standard library and Hollow Engine. Save it as `beacon.py` and run `python3 beacon.py`. Type `switch` while the light is off.

```python
from hollow_engine import Canvas, Game, Room, play


def switch(game, command, now):
    game.state["on"] = not game.state.get("on")
    game.say("The beacon pulses." if game.state["on"] else "The light fades.")


def draw(game, frame):
    canvas = Canvas(frame)
    x, y = frame.width // 2, frame.height // 2
    if frame.elapsed >= 0.4:
        lit = game.state.get("on") and int(frame.now * 2) % 2
        canvas.text(x - 1, y, "(*)" if lit else "( )", (255, 190, 80))
        canvas.text(x, y + 1, "|")
    return canvas


room = Room(
    intro=((0, "A beacon stands on the pier."), (1, "Type SWITCH.")),
    draw=draw,
    actions={"switch": switch},
)
play(Game("Beacon", {"pier": room}))
```

`Game` starts in the first room of its mapping. Each `Room` accepts timed `intro` pairs, a `draw` function, exact `actions`, an `exits` mapping, an optional `duration` and a `fallback` handler. Actions receive the session, normalized command and current time. Use `game.enter(room_id, now)` to travel, `game.say(*lines)` for a reply and `game.state` for Python values.

The Python API gives you control over parsing and persistence. The YAML rules, built-in verb handling, versioned saves and `hollow build` are features of data-driven `Adventure` projects. See [Switchboard](../examples/switchboard.py) for a second Python room with an animated oscilloscope.

## Reuse the art in Python

A drawing function may also return the built-in renderer's rows. Replace the drawing function above with this one.

```python
from hollow_engine import Element, Environment, Scene, render


def draw(game, frame):
    scene = Scene(
        (
            Element("stars"),
            Element("moon", position="upper_right"),
            Element("mountains"),
            Element("pines"),
            Element("lantern", lit=bool(game.state.get("on"))),
            Element("snow", density="sparse"),
        ),
        Environment(time="night", wind="gentle"),
    )
    return render(scene, frame)
```

A `Scene` here is an already ordered tuple of elements. Include weather as explicit elements. The YAML compiler handles named depths, conditional presence and automatic weather for authored games. To strike an `Element("bell", object_id="bell")`, pass a third argument to `render` such as `{"bell": [now, now + 0.49]}` with the strike times recorded when the command runs.

### Frame contract

- `frame.width` and `frame.height` describe the art area in terminal cells. The host already accounts for the heading, command prompt and prose.
- `frame.now` drives continuous motion. `frame.elapsed` measures skippable discovery time. `frame.detail` is 1–5.
- Return exactly `frame.height` strings. Use single-column glyphs. `Canvas.text` and `Canvas.sprite` clip to the frame. `blocks(upper, lower)` converts RGB samples to half blocks. `encode` takes triples of character, foreground RGB and background RGB.
- `screen(game, now, (columns, rows), typed)` returns ANSI lines and a one-based cursor position, or `None` for the cursor if the terminal is too small. Use `page=1` for the second page of prose.
- `play(game)` starts a fresh interactive session and handles CLI options. Use `play(game, argv=[])` when another program has already parsed its own arguments.
