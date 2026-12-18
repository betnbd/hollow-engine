# Hollow Engine

Build animated text adventures in a terminal with Python. A room can draw itself as its description appears, keep moving while the player thinks, and react to a typed command.

![The Hollow opening in three styles. A bell swings, a cottage lights up, and a path appears.](docs/demo.gif)

*The Hollow* is the reference scene. The animation above shows the same clearing at levels 3, 4 and 5.

## Run the examples

Use Python 3.10+ on Linux or another POSIX system with a UTF-8 terminal. The engine has no runtime dependencies beyond the standard library. Allow at least 60 columns and 20 rows. Try 100 by 32 in a true-color terminal.

```sh
git clone https://github.com/betnbd/hollow-engine.git
cd hollow-engine
python3 hollow.py --detail 4
```

Try `examine bell`, `pull cord` and `listen`. Press Space to finish the opening. The arrow keys recall previous commands. Type `replay` to start over or `quit` to leave.

Press **1–5** at an empty prompt to switch art styles without moving the camera or resetting the room.

| Key | Style | How The Hollow draws the scene |
| --- | --- | --- |
| 1 | Mono | White ASCII outlines on black |
| 2 | Ink | Colored line art |
| 3 | Etching | Detailed ASCII with animated grass and fireflies |
| 4 | Twilight | A pixel moon behind shaded Unicode ridges and ASCII trees |
| 5 | Moonlight | Two vertically stacked color samples per cell using Unicode half blocks |

For a smaller example, run `python3 -m examples.switchboard`. Type `toggle`, `east`, then `west`. The transmitter remembers the switch position when you change rooms. Its [source](examples/switchboard.py) is a good starting point for a new game.

## Write a room

Save this as `beacon.py` in the checkout and run `python3 beacon.py`. For a separate project, install the package in a virtual environment with `python3 -m pip install .` from this directory.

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

## How it fits together

- [Game and Room](hollow_engine/game.py) handle timed introductions, commands, exits, inventory and per-session state. The first room in the mapping is the starting room. Revisits skip the opening. State lasts until replay or exit.
- [Canvas and drawing tools](hollow_engine/drawing.py) support clipped text, sprites, color blending and half blocks. Each game decides how to interpret `frame.detail`. The five illustrations in the reference scene are hand-authored.
- [The terminal host](hollow_engine/terminal.py) handles input, redraws changed lines and restores the terminal on exit. Use `frame.now` for continuous motion and `frame.elapsed` for skippable scene reveals.
- [The Hollow](examples/the_hollow/) adds its own command vocabulary, bell animation and lighting. The engine package runs independently of both examples.

## Contributing

This is an early Python API. Keep game-specific art and rules in examples. Use single-column glyphs and fit narration into four wrapped lines. Run the tests from the repository root.

```sh
python3 -m unittest discover -v
```

For visual changes, check a small and a large terminal, switch detail during an animation and try replay. Include the terminal size and a screenshot or recording in the pull request.

## License

[MIT](LICENSE)
