"""A tiny two-room control panel. Run with python3 -m examples.switchboard."""

from math import sin

from hollow_engine import Canvas, Game, Room, play


def draw(game, frame):
    canvas = Canvas(frame)
    x, y = frame.width // 2, frame.height // 2
    if frame.elapsed < 0.35:
        return canvas
    powered = game.state.get("power", False)
    if game.location == "panel":
        canvas.sprite(
            x - 6,
            y - 2,
            ["+-----------+", "|   POWER   |", "|           |", "+-----------+"],
        )
        canvas.text(x - 3, y, "[ ON  ]" if powered else "[ OFF ]", (132, 220, 154))
    else:
        canvas.text(x - 5, y - 2, "SIGNAL OUT")
        for i in range(-22, 23):
            amplitude = round(2 * sin(0.4 * i - frame.now * 4)) if powered else 0
            canvas.text(
                x + i, y + 1 + amplitude, "*" if powered else "-", (93, 203, 245)
            )
    return canvas


def toggle(game, command, now):
    game.state["power"] = not game.state.get("power")
    game.say(
        "Power on." if game.state["power"] else "Power off.",
        "Type EAST to check the signal.",
    )


def make_game():
    return Game(
        "Switchboard",
        {
            "panel": Room(
                intro=(
                    (0, "A switch controls the transmitter."),
                    (0.85, "Type TOGGLE or go EAST."),
                ),
                draw=draw,
                actions={"toggle": toggle},
                exits={"east": "scope"},
            ),
            "scope": Room(
                intro=(
                    (0, "An oscilloscope monitors the transmitter."),
                    (1, "The switch is WEST."),
                ),
                draw=draw,
                exits={"west": "panel"},
            ),
        },
    )


if __name__ == "__main__":
    play(make_game())
