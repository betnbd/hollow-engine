# Authoring reference

Start with [the clock puzzle](guide.md) for a complete project. This page describes schema 1.

## Command line

| Command | Behavior |
| --- | --- |
| `hollow new NAME` | Create a new folder from Low Tide. Existing folders are left alone. |
| `hollow new NAME --example blank` | Create one editable room. The other templates are `low-tide` and `the-hollow`. |
| `hollow play [DIRECTORY]` | Play an adventure. Use `--detail 1` through `--detail 5`, `--load SLOT` or `--text`. |
| `hollow preview [ROOM] [-p DIRECTORY]` | Open a room fully revealed and watch the project. Use `--no-watch` to disable reloading. |
| `hollow preview --asset NAME` | View a single asset. The light is on where applicable. |
| `hollow preview ROOM --once --size 80x24 --at 2.5` | Print an ANSI frame 2.5 seconds into the room, then exit. Without `--at`, the discovery is complete. |
| `hollow assets` | List built-in asset types by family. |
| `hollow check [DIRECTORY]` | Check the project and run its optional solution in a temporary save directory. `validate` is an alias. |
| `hollow build [DIRECTORY] [-o FILE.pyz]` | Run the same checks, then write an executable game. Use `--force` to replace an output. |
| `hollow --version` | Print the engine version. |

`play` and `preview` use the current project or fall back to *The Hollow*. You can also specify `the-hollow` or `low-tide` as a directory. A real directory of the same name takes precedence. `check` and `build` default to the current directory. All commands support `--help`.

### Previewing a later room

Preview uses the first visit to the requested room in `walkthrough` when one is available. For example, `hollow preview cellar -p the-hollow` shows the cellar by lantern light. Add `--fresh` to enter with initial flags and an empty inventory.

The preview notices edits, new files and deletions. It keeps your room, art level, command line and compatible progress. If an edit removes a room or changes the set of objects or flags, it may reset progress. A broken edit leaves the previous version running and shows a diagnostic. Fix the file and save to continue.

## Files and names

A project contains one `game.yaml` and one file per room in `rooms/`. Both `.yml` and `.json` work too. You can instead embed rooms in a `rooms` mapping in the manifest, keyed by room ID. Duplicate keys and IDs are errors. YAML uses a safe data loader. Use `true` and `false` for booleans. Words like `on` and `no` stay text.

IDs begin with a lowercase letter and contain up to 64 lowercase letters, digits, underscores or hyphens. Each room and object needs a unique ID within its category across the project. A scene layer ID is local to its room. Descriptions and replies can use YAML block strings. Quote text containing YAML punctuation, especially a colon followed by a space.

| Manifest field | Meaning |
| --- | --- |
| `schema` | Use `1`. |
| `id` | Required. Stable save namespace. Give a copied game its own ID. |
| `title` | Required. The heading shown during play. |
| `start` | Required. ID of the initial room. |
| `flags` | Optional mapping of names to initial booleans. `twice`, `finished` and `not` are reserved. |
| `walkthrough` | Optional list of player commands. The last state must have reached `end: true`. |
| `rooms` | Optional inline rooms. |

## Rooms

A room needs a `name`. An optional `id` overrides the file stem. The other fields are `description` or `discovery`, `duration`, `environment`, `scene`, `objects`, `exits`, `actions` and `hint`.

Use `description` for one string or a list of lines. Use `discovery` to stage the entrance instead. Both forms type at 44 characters per second. The player can skip with Space. A return visit immediately gives the current description, including a matching `look` rule.

```yaml
name: The Ford
environment: {time: dawn, weather: fog}
discovery:
  - at: 0
    text: The river is high.
    reveal: [river]
  - at: 1.5
    text: A bridge emerges in the mist.
    reveal: [bridge]
scene: [river, bridge]
```

Times are seconds after arrival. Omitted `at` values start after the previous line finishes plus a quarter-second pause. `reveal` contains scene IDs. Unlisted layers start at zero. A layer's `delay` adds time relative to its start. An explicit `duration` controls when the opening completes. It must cover the last line and layer start. See the [art reference](art.md) for the full scene format.

## Exits

An exit is a destination ID or a mapping. `aliases` let the player type `go bridge` or `cross bridge`. The destination ID and name also work. If the condition fails, the player sees `blocked`. Set `hidden: true` to hide a blocked exit from `exits` and avoid disclosing its name.

```yaml
exits:
  south: meadow
  east:
    to: tower
    aliases: [bridge]
    when: [has lantern, lit lantern]
    blocked: Bring a lit lantern across the bridge.
```

Routes are one-way. Add a return exit in the destination. `back` follows a currently available route to the last room. A rule can also move the player with `go: tower`.

## Objects

```yaml
objects:
  chest:
    name: sea chest
    container: true
    locked: true
    key: iron_key
  iron_key:
    name: iron key
    aliases: [key]
    portable: true
  lamp:
    name: storm lantern
    aliases: [lamp]
    description: A flint is tied to the handle.
    portable: true
    lit: false
    inside: chest
```

| Field | Behavior |
| --- | --- |
| `name`, `aliases` | Display name and extra names the parser can match. The ID also works. |
| `description` | A line or list of lines for `examine`. |
| `portable` | Enables taking, dropping and putting the object into an open container. |
| `container` | Enables storage and makes the object openable. Containers start closed. |
| `inside` | The ID of a container in this room. A closed container conceals its contents. Containers can nest, but a container cannot hold itself, even indirectly. |
| `open` | Sets the initial open state, including for a door without storage. |
| `locked`, `key` | Initial lock state and the ID of a portable key for locking and unlocking. |
| `lit` | Declaring this field enables lighting and extinguishing. Its value sets the initial state. |
| `when` | Visibility condition for this object in the world. Carried objects remain accessible. |
| `actions` | Custom responses keyed by verb. |

Link the art to its object with `object: chest` on a layer. It follows visibility and open or lit state. Picking up the item removes its layer. Dropping an item elsewhere puts the item in that room's text and command scope. Draw another layer there to give it a specific position.

## Actions

Room actions handle verbs without a noun. Object actions can override the built-in behavior of a verb. A short action can be a single string. A longer one can be a rule or an ordered list of rules. Only the first match runs. Put an unconditional fallback last. `hint` uses the same format.

```yaml
actions:
  listen:
    - when: awake
      text: The clock ticks steadily.
    - text: A gear clicks once and stops.
```

The language accepts short English commands. It removes articles and `please`, understands common synonyms, and resolves `it` against the last object in reach. If two names match, give the distinguishing word at the prompt. Use a canonical single verb such as `examine` in YAML, even when a player types `look at`. You can add new verbs such as `polish` or `wind` simply by declaring them.

| Input | Parsed action |
| --- | --- |
| `x box`, `look at the box` | `examine` |
| `look in chest` | `search` |
| `pick up the key`, `get key from chest` | `take` |
| `put down key`, `put key in chest` | `drop`, `put` |
| `unlock the door with it` | `unlock` with the resolved key |
| `turn lamp on`, `snuff lamp` | `light`, `extinguish` |
| `strike bell twice`, `pull on rope` | `ring` with the twice modifier, `pull` |
| `n`, `go north`, `walk to the cottage` | `go` with a direction or destination |

### Conditions

Use `when: flag_name` or an all-of list such as `when: [has lamp, lit lamp, not finished]`. For alternatives, write another rule. Prefix one test with `not ` to invert it.

| Test | Meaning |
| --- | --- |
| `flag_name` | A declared story flag is set. |
| `has item` | The player carries the item directly. |
| `here item` | The item is physically here, outside the inventory and reachable through any containing lids. |
| `lit item`, `open item`, `locked item` | The object has the specified state. |
| `in room`, `visited room` | The player is there now, or has visited the room. |
| `with item` | The command names the item as a tool or second object. |
| `target item` | The named target of the command resolves to the item. |
| `twice` | The player requested two strikes, pulls, knocks or replies. |
| `finished` | An ending has been reached. |

### Rule effects

Each rule includes `text`, `go` or both. Unless noted, effects that name objects or flags also take a list of IDs.

| Field | Effect |
| --- | --- |
| `text` | One line or a list of reply lines. |
| `set`, `clear` | Change declared flags. |
| `give`, `remove` | Put portable objects directly into the inventory or remove them from play. |
| `open`, `close`, `lock`, `unlock` | Change openable objects. Opening unlocks, locking closes. |
| `light`, `extinguish` | Change objects with a `lit` property. |
| `go` | Travel to one room. |
| `animate` | Strike the bell linked to this object ID. Two strikes are 0.49 seconds apart. |
| `delay`, `pending` | Hold the reply and newly set flag lighting for a number of seconds. Show optional text while waiting. Game rules take effect immediately. |
| `beats` | One reveal time per reply line, starting at zero, relative to the delay. |
| `end` | Set `true` to mark completion. The player can still explore, replay or quit. |

See the [clearing's rules](../examples/the_hollow/rooms/clearing.yaml) for a timed call and response.

## Player saves

`save` and `load` use the `quick` slot by default. `save cabin` replaces the named slot and `saves` lists slots. Names use up to 32 letters, digits, hyphens and underscores, starting with a letter or digit. `undo` reverses the most recent world change, up to 32 steps. `replay` resets the session and leaves files alone.

Saves are JSON under `$XDG_DATA_HOME/hollow-engine/saves/GAME_ID`, defaulting to `~/.local/share/hollow-engine/saves/GAME_ID`. Set `HOLLOW_SAVE_DIR` to replace the parent of the game ID. A save remembers locations, inventory, visited rooms, flags, object states and completion. The art preference, transient motion, pending text and undo history belong to the current session.

Each slot can hold up to 1,000,000 bytes of UTF-8 JSON. If a save exceeds that limit, the previous file stays intact. Loading validates the data before replacing the current world. Changing object IDs, flags or room IDs can make an old save incompatible. Keep stable IDs across compatible updates.

## Distribution

`hollow build` creates `dist/GAME_ID.pyz` under the current directory. The archive includes engine Python files, the MIT notice and a JSON copy of the project. Files such as editor history and private notes outside the story data stay out of the package. Players can inspect the story data, including the solution. Treat `.pyz` files as executable software and run files from sources you trust.
