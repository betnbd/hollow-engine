# Hollow Engine

Build a text adventure that draws itself as you read. Describe rooms in YAML, give objects a few rules, and watch a bell swing or a dark cottage light up while the prompt stays ready for your next command.

![A brass bell swings in a pine clearing, a window lights up and fireflies mark the way. The camera stays fixed as the style changes.](docs/demo.gif)

*The Hollow* starts here. The five-room adventure has two endings. [Its opening](examples/the_hollow/rooms/clearing.yaml) uses the same assets and rules available to every game.

## Play in a minute

Download [the-hollow.pyz](https://github.com/betnbd/hollow-engine/releases/latest/download/the-hollow.pyz) or [low-tide.pyz](https://github.com/betnbd/hollow-engine/releases/latest/download/low-tide.pyz). Each game is a single file. Run it with Python 3.10+ on Linux or macOS in a UTF-8 terminal.

```sh
python3 the-hollow.pyz --detail 4
```

Try `examine bell`, `pull the cord` and `listen`. Type `hint` if you get stuck. Use **Space** to skip a discovery or page through long replies. Arrow keys edit and recall commands.

| Press | Style | What you see |
| --- | --- | --- |
| 1 | Mono | White ASCII on black |
| 2 | Ink | Sparse colored line art |
| 3 | Etching | Detailed ASCII, moving grass and fireflies |
| 4 | Twilight | Lettered objects over a shaded sky with pools of light |
| 5 | Moonlight | Animated pixel art using two vertical color samples per cell |

Switch styles at an empty prompt or type `detail 5`. The camera and game state stay put. A true-color terminal such as Ghostty at 100 × 32 works well. The minimum is 60 × 20. Pass `--text` for an immediate plain-text transcript, including with redirected input.

| Purpose | What to type |
| --- | --- |
| Explore | `look`, `things`, `examine window`, `listen`, `exits`, `north`, `go back` |
| Interact | `pick up the key`, `unlock door with it`, `light lamp`, `put key in chest` |
| Check progress | `inventory`, `hint`, `undo`, `help` |
| Come back later | `save camp`, `saves`, `load camp`, `replay`, `quit` |

## Make your own

Install the authoring CLI from this repository. The tools use PyYAML and automatically select its faster LibYAML parser when available. Built games use only Python's standard library.

```sh
git clone https://github.com/betnbd/hollow-engine.git
cd hollow-engine
uv tool install .
hollow play the-hollow --detail 4
```

If you prefer pip, use `python3 -m venv .venv`, `source .venv/bin/activate` and `python3 -m pip install .` in the checkout. You can also run `python3 -m hollow_engine` from a checkout with PyYAML installed.

```sh
hollow new my-adventure
cd my-adventure
hollow preview inlet --detail 4
```

Edit `rooms/inlet.yaml` in another window. Change `dawn` to `dusk` or move the castle. The preview reloads on save, keeps the last working scene through a typo, and lets you play as you edit. Quit the preview with `q`.

```sh
hollow assets
hollow preview --asset fireplace --detail 5
hollow check
hollow play
hollow build
python3 dist/my-adventure.pyz
```

`hollow new` starts from [Low Tide](examples/low_tide), a two-room signal-fire puzzle. Use `--example blank` for a single clean room or `--example the-hollow` for the complete bell adventure.

For larger projects, see how to [nest objects in containers](docs/reference.md#objects) and [keep player saves compatible](docs/reference.md#player-saves).

![Four terminal scenes from the examples, showing the inlet at dawn, a firelit room, a cedar chest and the underground lake.](docs/scenes.png)

## Learn the engine

- [Build a playable adventure](docs/guide.md) in two files, with a working solution you can test.
- [Scene and asset guide](docs/art.md) covers all 47 built-in assets, custom sprites, animation, placement and lighting.
- [Authoring reference](docs/reference.md) covers commands, projects, verbs, object state, saves and packaging.
- [Python API](docs/python.md) shows how to bring your own renderer or drive a game without a terminal. Try `python3 -m examples.switchboard` for a small Python-only game.

## Contribute

Use Python 3.10 or newer. From a checkout with PyYAML installed, run the tests and both walkthroughs.

```sh
python3 -m unittest discover -v
python3 -m hollow_engine check examples/the_hollow
python3 -m hollow_engine check examples/low_tide
```

For art changes, check the smallest terminal, a large terminal and a detail change in motion. The tests compare the clearing with the original camera and artwork at 140 points. Include the terminal size and an example frame when proposing a visual change.

## License

[MIT](LICENSE). Built games carry a copy of the engine license.
