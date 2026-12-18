"""Interactive POSIX terminal host and a headless screen compositor."""

import argparse
import os
import select
import signal
import sys
import termios
import textwrap
import time
import tty

from .drawing import STYLES, backdrop, color

GOLD, MIST, FAR, PAPER, LEAF = "ffca73", "92aec6", "455477", "e3e3d7", "73b69f"


def screen(game, now, size, typed):
    w, h = size
    if w < 60 or h < 20:
        return [
            color(PAPER) + "Resize to 60 x 20 or larger. Ctrl-C exits."[: max(0, w - 1)]
        ], None
    level = game.detail
    cols, rows = min(w, 132), min(h, 42)
    left, top = (w - cols) // 2, (h - rows) // 2
    intro = now - game.start
    status = "Space to skip" if intro < game.room.reveal_time else "help / quit"
    label = f"[1-5] {STYLES[level - 1]} {level}/5   {status}"
    title = " ".join(game.title.upper())[: cols - len(label) - 5]
    ink = (lambda _: color("ffffff")) if level == 1 else color
    heading = "  " + ink(GOLD) + title + ink(MIST) + label.rjust(cols - len(title) - 4)
    lines = [heading, ink(FAR) + "-" * cols]
    artwork = list(game.art(cols, rows - 8, now))
    if len(artwork) != rows - 8:
        raise ValueError("Room drawing must return exactly frame.height rows")
    lines.extend(artwork)
    lines.append(ink(FAR) + "-" * cols)
    story = [
        part
        for line in game.story(now)
        for part in textwrap.wrap(line, cols - 4) or [""]
    ][:4]
    lines.extend("  " + ink(PAPER) + line for line in story)
    lines.extend([""] * (4 - len(story)))
    visible = typed[-(cols - 6) :]
    lines.append("  " + ink(LEAF) + "> " + ink(PAPER) + visible)
    return [""] * top + [" " * left + line for line in lines], (
        top + rows,
        left + 5 + len(visible),
    )


def run(game):
    previous, size = [], None
    typed, history, index, escape = "", [], 0, ""
    while True:
        now = time.monotonic()
        dims = os.get_terminal_size()
        lines, cursor = screen(game, now, dims, typed)
        dims = (*dims, game.detail)
        output = []
        if dims != size:
            size, previous = dims, []
            output.append(backdrop(game.detail) + "\033[2J")
        for y, line in enumerate(lines):
            if y >= len(previous) or line != previous[y]:
                output.append(f"\033[{y + 1};1H\033[2K" + line)
        if output:
            if cursor:
                output.append(f"\033[{cursor[0]};{cursor[1]}H\033[?25h")
            sys.stdout.write("\033[?25l" + "".join(output))
            sys.stdout.flush()
        previous = lines
        if not select.select([0], [], [], max(0, 0.06 - (time.monotonic() - now)))[0]:
            continue
        data = os.read(0, 256)
        if not data:
            return
        for key in data.decode("ascii", "ignore"):
            now = time.monotonic()
            if key in ("\x03", "\x04"):
                return
            if key == "\x1b":
                escape = key
                continue
            if escape:
                if escape == "\x1b" and key == "[":
                    escape += key
                    continue
                if escape == "\x1b[" and key in "AB":
                    index = min(len(history), max(0, index + (-1 if key == "A" else 1)))
                    typed = history[index] if index < len(history) else ""
                escape = ""
                continue
            if key in "12345" and not typed:
                game.detail = int(key)
                continue
            if now - game.start < game.room.reveal_time:
                game.skip(now)
                if key in " \r\n":
                    continue
            if key in "\r\n" and typed.strip():
                history.append(typed)
                index = len(history)
                if not game.command(typed, now):
                    return
                typed = ""
            elif key in ("\x7f", "\b"):
                typed = typed[:-1]
            elif key == "\x15":
                typed = ""
            elif key.isprintable() and len(typed) < 160:
                typed += key


def play(game, argv=None):
    """Start a fresh session with optional command-line arguments."""
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--detail",
        type=int,
        choices=range(1, 6),
        default=game.detail,
        help="starting art level (default %(default)s)",
    )
    options = args.parse_args(argv)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("Run in an interactive terminal.")
    old = termios.tcgetattr(0)
    original = signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        tty.setcbreak(0)
        print("\033[?1049h", end="", flush=True)
        game.detail = options.detail
        game.restart(time.monotonic())
        run(game)
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGTERM, original)
        termios.tcsetattr(0, termios.TCSADRAIN, old)
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)
