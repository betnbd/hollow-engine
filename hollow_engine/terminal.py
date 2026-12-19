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

from .drawing import STYLES, EncodedRow, backdrop, color, encode_run
from .editor import Editor, fit, viewport, width
from .storage import SaveError, restore

GOLD, MIST, FAR, PAPER, LEAF = "ffca73", "92aec6", "455477", "e3e3d7", "73b69f"


def _paragraphs(game, now, cols, notice):
    body = notice.splitlines() if notice else game.story(now)
    result = []
    for line in body:
        clean = "".join(c if c.isprintable() else " " for c in line)
        for part in textwrap.wrap(clean, cols - 4) or [""]:
            while width(part) > cols - 4:
                prefix = fit(part, cols - 4)
                result.append(prefix)
                part = part[len(prefix) :]
            result.append(part)
    return result


def screen(game, now, size, typed, *, caret=None, page=0, notice="", preview=False):
    """Compose one frame. Four prose lines are visible per page."""
    w, h = size
    if w < 60 or h < 20:
        return [
            color(PAPER) + "Resize to 60 x 20 or larger. Ctrl-C exits."[: max(0, w - 1)]
        ], None
    level = game.detail
    cols, rows = min(w, 132), min(h, 42)
    left, top = (w - cols) // 2, (h - rows) // 2
    body = _paragraphs(game, now, cols, notice)
    pages = max(1, (len(body) + 3) // 4)
    page = min(page, pages - 1)
    status = (
        "Space to skip" if now - game.start < game.room.reveal_time else "help / quit"
    )
    if pages > 1:
        status = f"Space {page + 1}/{pages}"
    if preview and pages == 1:
        status = "edit error" if notice else "preview"
    label = f"[1-5] {STYLES[level - 1]} {level}/5   {status}"
    title = fit(
        game.location if preview else " ".join(game.title.upper()),
        cols - len(label) - 5,
    )
    ink = (lambda _: color("ffffff")) if level == 1 else color
    heading = (
        "  " + ink(GOLD) + title + ink(MIST) + label.rjust(cols - width(title) - 4)
    )
    lines = [heading, ink(FAR) + "-" * cols]
    artwork = list(game.art(cols, rows - 8, now))
    if len(artwork) != rows - 8:
        raise ValueError("Room drawing must return exactly frame.height rows")
    lines.extend(artwork)
    lines.append(ink(FAR) + "-" * cols)
    story = body[page * 4 : page * 4 + 4]
    lines.extend("  " + ink(GOLD if notice else PAPER) + line for line in story)
    lines.extend([""] * (4 - len(story)))
    visible, column = viewport(typed, len(typed) if caret is None else caret, cols - 6)
    lines.append("  " + ink(LEAF) + "> " + ink(PAPER) + visible)
    return [""] * top + [
        line.indented(left) if isinstance(line, EncodedRow) else " " * left + line
        for line in lines
    ], (
        top + rows,
        left + 5 + column,
    )


def changes(lines, previous):
    """Update short changed runs instead of repainting an entire sky per star."""
    for i, line in enumerate(lines):
        old = previous[i] if i < len(previous) else None
        if old == line:
            continue
        whole = f"\033[{i + 1};1H\033[2K" + line
        if not (
            isinstance(line, EncodedRow)
            and isinstance(old, EncodedRow)
            and line.left == old.left
            and len(line.cells) == len(old.cells)
        ):
            yield whole
            continue
        different = [x for x, (a, b) in enumerate(zip(line.cells, old.cells)) if a != b]
        if not different or len(different) > len(line.cells) // 2:
            yield whole
            continue
        runs = []
        start = last = different[0]
        for x in different[1:]:
            if x > last + 2:
                runs.append((start, last + 1))
                start = x
            last = x
        runs.append((start, last + 1))
        partial = "".join(
            f"\033[{i + 1};{line.left + x + 1}H" + encode_run(line.cells[x:end])
            for x, end in runs
        )
        yield partial if len(partial) < len(whole) else whole


def run(game, *, watcher=None, preview=False):
    previous, size, last_cursor = [], None, None
    editor = Editor()
    notice = ""
    while True:
        now = time.monotonic()
        dims = os.get_terminal_size()
        if watcher is not None:
            fresh, message = watcher.poll(game, now)
            if fresh is not game or message != notice:
                editor.page = 0
            game, notice = fresh, message
        lines, cursor = screen(
            game,
            now,
            dims,
            editor.line,
            caret=editor.caret,
            page=editor.page,
            notice=notice,
            preview=preview,
        )
        dims = (*dims, game.detail)
        output = []
        if dims != size:
            size, previous = dims, []
            output.append(backdrop(game.detail) + "\033[2J")
        output.extend(changes(lines, previous))
        if output or cursor != last_cursor:
            if cursor:
                output.append(f"\033[{cursor[0]};{cursor[1]}H\033[?25h")
            sys.stdout.write("\033[?25l" + "".join(output))
            sys.stdout.flush()
        previous, last_cursor = lines, cursor
        if not select.select([0], [], [], max(0, 0.06 - (time.monotonic() - now)))[0]:
            continue
        data = os.read(0, 256)
        if not data:
            return
        for key in editor.keys(data):
            now = time.monotonic()
            if key in ("\x03", "\x04"):
                return
            if key in "12345" and not editor.line:
                game.detail = int(key)
                continue
            if now - game.start < game.room.reveal_time:
                game.skip(now)
                if key in " \r\n":
                    continue
            if key in (" ", "\x1b[6~", "\x1b[5~") and not editor.line:
                n = len(_paragraphs(game, now, max(60, min(132, dims[0])), notice))
                pages = max(1, (n + 3) // 4)
                editor.page = (editor.page + (-1 if key == "\x1b[5~" else 1)) % pages
                continue
            command = editor.edit(key)
            if command and not game.command(command, now):
                return


def transcript(game):
    """A linear, non-ANSI interface for screen readers, pipes and playthroughs."""
    now = time.monotonic()
    print(game.title)
    while True:
        print(*game.story(now + 3601), sep="\n", flush=True)
        try:
            command = input("> " if sys.stdin.isatty() else "")
        except (EOFError, KeyboardInterrupt):
            return
        now = time.monotonic()
        if not game.command(command, now):
            return


def start(game, *, text=False, preview=False, watcher=None, load=None):
    """Start a fresh game, restoring all terminal settings on exit."""
    now = time.monotonic()
    game.restart(now)
    if preview:
        game.skip(now)
    if load:
        try:
            restore(game, game.saves.read(load.lower()), now)
        except (SaveError, OSError) as exc:
            raise SystemExit(str(exc)) from exc
        game.command("look", now)
    if text:
        return transcript(game)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("Run in an interactive terminal or pass --text.")
    old = termios.tcgetattr(0)
    original = signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        tty.setcbreak(0)
        print("\033[?1049h", end="", flush=True)
        run(game, watcher=watcher, preview=preview)
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGTERM, original)
        termios.tcsetattr(0, termios.TCSADRAIN, old)
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)
    return None


def play_options(parser, detail=3, *, slots=True):
    parser.add_argument(
        "--detail",
        "-d",
        type=int,
        choices=range(1, 6),
        default=detail,
        help="starting art level (default %(default)s)",
    )
    parser.add_argument(
        "--text",
        action="store_true",
        help="print prose without animation or ANSI controls",
    )
    if slots:
        parser.add_argument("--load", metavar="SLOT", help="resume a saved game")


def play(game, argv=None):
    """Start a fresh session with optional command-line arguments."""
    parser = argparse.ArgumentParser(description=game.title)
    play_options(parser, game.detail, slots=hasattr(game, "saves"))
    args = parser.parse_args(argv)
    game.detail = args.detail
    start(game, text=args.text, load=getattr(args, "load", None))
