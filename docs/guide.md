# Your first adventure

Make a clock strike again in **The Thirteenth Hour**. A key sits inside a chest. A verb you write, `wind`, starts the clock, rings a bell and brings the village back to life.

With the [CLI installed](../README.md#make-your-own), create a project and start previewing its only room.

```sh
hollow new thirteenth-hour --example blank
cd thirteenth-hour
hollow preview clearing --detail 4
```

Keep that terminal open. Use another window to edit the two files below. The preview checks for changes four times a second. If you save halfway through an edit, the last good picture stays visible and the message area tells you what needs attention.

## 1. Give the story a memory

Replace `game.yaml` with this file.

```yaml
schema: 1
id: thirteenth-hour
title: The Thirteenth Hour
start: clearing
flags: {awake: false}
walkthrough:
  - open chest
  - take key
  - wind clock with key
```

The ID also names this game's save folder. The `awake` flag begins false for every new player. The walkthrough is a set of commands the engine can play for you when you run `hollow check`.

## 2. Draw the room and give it a puzzle

Replace `rooms/clearing.yaml` with the following. Indent with spaces. The file name supplies the room ID.

```yaml
name: The Clock Meadow
environment: {time: dusk, wind: gentle}
discovery:
  - text: For twelve years it has been one minute to midnight.
    reveal: [stars, moon, hills, grass]
  - text: The village is dark. A clock bell hangs in the meadow.
    reveal: [village, bell]
  - text: You see a little chest to your left.
    reveal: [chest]

scene:
  - stars
  - {type: moon, position: upper_right}
  - hills
  - grass
  - {type: cottage, id: village, position: right, lit: awake}
  - {type: bell, position: center, object: clock}
  - {type: chest, position: lower_left, object: chest}
  - {type: fireflies, count: 15, when: awake}

objects:
  chest:
    name: cedar chest
    container: true
    description: There is no lock.
  key:
    name: winding key
    portable: true
    inside: chest
  clock:
    name: village clock
    aliases: [bell, mechanism]
    description: A square hole waits for a key.
    actions:
      wind:
        - when: awake
          text: "Tick. Tock. Tick. Tock."
        - when: [has key, with key]
          animate: clock
          set: awake
          end: true
          beats: [0, 1, 2]
          text:
            - The bell strikes thirteen.
            - Every window in the village fills with light.
            - At last, tomorrow. The End.
        - text: Wind it with what?

hint:
  - when: awake
    text: Tomorrow has arrived. You can replay or quit.
  - when: has key
    text: Wind the clock with the key.
  - text: Open the chest and take what is inside.
```

Three connections make this work.

- **Timing.** A discovery line names the layers to reveal as the line begins. `village` is the ID of the cottage layer. If you omit `at`, the next line starts after the last line finishes typing.
- **Objects.** The chest drawing follows the `chest` object. Opening it changes the drawing and exposes the key. The engine already understands containers and inventory.
- **Rules.** The clock takes the first matching `wind` rule. `has key` checks your inventory, and `with key` checks what you typed. A successful turn sets `awake`, which lights the cottage and reveals the fireflies. `animate: clock` strikes the bell attached to that object.

## 3. Test as a player

Type `open chest`, `take the winding key` and `wind clock with it`. Try `undo`, change the detail level and wind the clock again. Quit with `q`, then run the scripted solution and start a fresh session to see the timed discovery.

```sh
hollow check
hollow play --detail 5
```

Try changing `time: dusk` to `time: dawn` and adding `weather: snow` to `environment`. Move the moon to `upper_left`. Use `hollow preview clearing --once --size 60x20` to check a small terminal.

## 4. Share it

```sh
hollow build
python3 dist/thirteenth-hour.pyz
```

Give a player the `.pyz` file. They need Python 3.10+ on a POSIX system. They do not need PyYAML or the authoring CLI. To rebuild over the previous file, use `hollow build --force`.

For a second location, add another file under `rooms/` and connect it with [an exit](reference.md#exits). See [Low Tide](../examples/low_tide/rooms) for a round trip across a bridge and the [art guide](art.md#draw-your-own-sprite) for a flag you can animate yourself.
