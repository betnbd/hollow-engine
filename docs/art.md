# Scene and asset guide

A scene is a stack of drawings in terminal cells. The top-left corner is the origin. All five styles share one frame. At level 5 each cell contains two vertically stacked color samples drawn with `▀`. A 100 × 32 terminal leaves 100 × 24 cells for the picture, or 100 × 48 square samples.

![Examples of the five-style scene library in use](scenes.png)

Run `hollow assets` to list the library, or `hollow preview --asset bell -d 4` to try one drawing. Press 1–5 to compare it at different levels. Try `hollow preview inlet -p low-tide --once --size 60x20 -d 5` to check a whole composition in a small frame.

## Compose a room

```yaml
name: Frost Hollow
environment: {time: dawn, weather: snow, wind: gentle}
discovery:
  - text: A pale moon hangs over the ridge.
    reveal: [moon, mountains]
  - text: Snow settles on a roof among the pines.
    reveal: [lodge, chimney]
scene:
  - stars
  - {type: moon, position: upper_left}
  - mountains
  - {type: pines, density: sparse}
  - {type: cottage, id: lodge, lit: true}
  - {type: smoke, id: chimney}
  - grass
  - {type: deer, position: lower_left}
```

Layers can be simple names like `grass` or mappings. Use distinct `id` values when you draw several instances of an asset. A reveal references the ID, which defaults to the type name. Each asset has a default depth. The painter draws smaller depths first, and follows list order at equal depth.

| Layer field | How to use it |
| --- | --- |
| `type` | A name from the library or `sprite` for custom art. |
| `position` | `auto`, a named anchor or `[x, y]` in whole percentages of the art area. |
| `offset` | Add `[dx, dy]` in whole terminal cells after positioning. Negative values move left and up. |
| `layer` | An integer from −100 to 100 or `background` (10), `middle` (25), `foreground` (40), `overlay` (60). |
| `delay` | Seconds after this layer's reveal cue. |
| `animated` | `false` holds the asset's motion at time zero. Discovery still works. |
| `density` | `sparse`, `medium` or `dense` for forests, grass, particle fields and flocks. |
| `count` | Override the number of candidates for a particle effect or flock. Range 1–512. Some can be offscreen, occluded or between flashes. |
| `when` | Show the layer only while a [condition](reference.md#conditions) holds. |
| `object` | Link a world object. Follow its presence, light, open state and bell strikes. `interactive: true` binds to the layer ID. |
| `lit`, `open` | Set the visual state with a boolean or condition. Explicit fields override a linked object's state. |
| `min_detail`, `max_detail` | Limit a layer to an inclusive range of styles from 1 to 5. |
| `min_width`, `min_height` | Omit a layer when there are too few columns or art rows. Eight terminal rows are reserved for the heading, prose and prompt. |

A named anchor can be `left`, `center`, `right`, `upper_left`, `upper_center`, `upper_right`, `lower_left`, `lower_center` or `lower_right`. The first three preserve the drawing's normal elevation. For most objects, specify the bottom center. For a sun or moon, specify its center. Full-frame fields such as stars, precipitation and walls cover the viewport.

To keep a lantern on a table as the window changes size, give both the same percentage anchor and move the lantern up six cells.

```yaml
scene:
  - {type: table, position: [47, 98]}
  - {type: lantern, position: [47, 98], offset: [-6, -6], lit: true}
```

The renderer centers a maximum of 132 × 34 art cells. Check tall and short windows before releasing. Keep important clues readable in prose for players on smaller screens and in `--text` mode.

## Environment

`time` selects a palette for the sampled sky at levels 4 and 5. Choose `night` (default), `dusk`, `dawn`, `day`, `indoors` or `underground`. Add a `sun` or `moon` layer for a visible disc. Add `wall` or `cavern` to furnish an interior.

`wind` can be `still`, `gentle` (default) or `strong`. It affects drifting clouds, falling precipitation, smoke, grass and oak foliage.

`weather` can be `clear` (default), `snow`, `fog`, `rain` or `storm`. Storm combines rain with a brief fork of lightning. Declare a matching effect in the scene to control its depth or density. The engine adds only missing effects.

## The built-in library

| Family | Assets | Details |
| --- | --- | --- |
| Sky | `stars`, `sun`, `moon`, `clouds`, `lightning` | In the upper styles celestial bodies share a sampled sky. Clouds drift slowly. |
| Landscape | `mountains`, `hills`, `lake`, `river`, `path`, `cavern` | Water ripples. `lit` gives the lake and cavern a blue-green glow. The path starts at the first cottage by default. |
| Vegetation | `pines`, `pine`, `oak`, `bush`, `grass`, `flowers` | `pines` frames the view. Use `pine` for one tree. |
| Architecture | `cottage`, `castle`, `bridge`, `ruins` | `lit` warms windows. A cottage also accepts `windows: dark` or `windows: lit`. |
| Interiors | `wall`, `window`, `stairs`, `bookshelf`, `fireplace`, `table`, `chair` | The wall includes a floor. Use `lit: true` for a burning fireplace. |
| Objects | `lantern`, `key`, `chest`, `door`, `bell`, `book`, `crystal`, `boat` | Doors, books and chests have open and closed art. Link a bell with `object` and use the `animate` rule effect. |
| Atmosphere | `rain`, `snow`, `fog`, `smoke`, `fireflies`, `motes`, `flame` | Smoke rises from the first cottage chimney by default. `motes` draws cool drifting lights. |
| Creatures | `birds`, `bats`, `spider`, `deer` | Flocks cross the sky. The spider descends on a thread and the deer wanders. |

`mountain_range`, `pine_forest` and `brass_bell` are aliases for `mountains`, `pines` and `bell`.

## Draw your own sprite

Use `type: sprite` for a custom drawing. This pennant alternates three ASCII frames. The vertical bar stays put while the cloth moves. Spaces are transparent.

```yaml
scene:
  - type: sprite
    id: pennant
    position: [60, 40]
    fps: 2
    ink: "ff7259"
    palette: {"|": "d3a572"}
    frames:
      - |-
        |~~>
        |
        |
      - |-
        |--~
        |
        |
      - |-
        |-._
        |
        |
```

Supply one drawing or a list of 1–64 drawings. `fps` accepts 0.05–16 and defaults to 3. Use printable ASCII, up to 132 columns and 34 rows. Use `|2-` instead of `|-` when a drawing starts with spaces. All frames share one bounding box so a short row doesn't move the anchor.

The engine uses white ink at level 1. For color, quote six-digit RGB values. `palette` maps individual characters to colors and `ink` supplies the rest. Level 5 ordinarily draws a silhouette from the ASCII. To paint individual square samples, add `pixels` with one drawing per frame and up to 68 rows. The [shell in the cellar](../examples/the_hollow/rooms/cellar.yaml) has a hand-painted pixel drawing. The [flag in Low Tide](../examples/low_tide/rooms/tower.yaml) illustrates the simpler approach.

## Examples worth opening

- [The clearing](../examples/the_hollow/rooms/clearing.yaml) ties discovery, a bell swing, window light and a path to the same scene.
- [The keeper's room](../examples/the_hollow/rooms/workshop.yaml) anchors items to a table and hides secondary furniture at narrow widths.
- [The lake](../examples/the_hollow/rooms/lake.yaml) layers water, drifting lights and crystals over a cavern.
