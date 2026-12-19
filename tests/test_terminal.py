"""Run the real cbreak event loop through a pseudoterminal, including resize."""

import fcntl
import os
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from pathlib import Path

from hollow_engine import Game, Room, screen
from hollow_engine.author import new_project
from hollow_engine.editor import Editor, viewport, width

ROOT = Path(__file__).resolve().parents[1]


class TerminalTests(unittest.TestCase):
    def test_caret_history_and_escaped_sequences(self):
        editor = Editor()

        def feed(packet):
            return [out for key in editor.keys(packet) if (out := editor.edit(key))]

        feed(b"rinbell\033[")
        feed(b"D\033[D\033[D\033[D")
        self.assertEqual(feed(b"g \r"), ["ring bell"])
        feed(b"draft\033[A")
        self.assertEqual(editor.line, "ring bell")
        feed(b"\033[B")
        self.assertEqual(editor.line, "draft")
        feed(b"\x15caf\xc3")
        feed(b"\xa9")
        self.assertEqual(editor.line, "café")

    def test_pagination_and_column_limits(self):
        game = Game("Pier", {"one": Room()})
        game.say("first", "second", "third", "fourth", "fifth", "界" * 40)
        lines, pos = screen(game, 5, (60, 20), "界" * 90, page=1)
        self.assertIn("fifth", "".join(lines))
        self.assertIn("Space 2/2", lines[0])
        for line in lines:
            self.assertLessEqual(width(re.sub(r"\033\[[0-9;]+m", "", line)), 60)
        self.assertLessEqual(pos[1], 60)
        self.assertEqual(viewport("a界b", 2, 3), ("a界", 3))
        self.assertIsNone(screen(game, 5, (59, 20), "")[1])


class LiveTerminalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.master, self.slave = pty.openpty()
        self.addCleanup(os.close, self.master)
        self.addCleanup(os.close, self.slave)
        self.resize(96, 32)
        self.old = termios.tcgetattr(self.slave)
        self.buffer = b""

    def resize(self, width, height):
        fcntl.ioctl(
            self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", height, width, 0, 0)
        )

    def launch(self, *args):
        self.p = subprocess.Popen(
            [sys.executable, "-m", "hollow_engine", *args],
            stdin=self.slave,
            stdout=self.slave,
            stderr=self.slave,
            env=dict(
                os.environ,
                PYTHONPATH=str(ROOT),
                HOLLOW_SAVE_DIR=str(self.root / "slots"),
            ),
            cwd=self.root,
        )
        self.addCleanup(self.ensure_stopped)
        self.expect(b"\x1b[?1049h")
        self.assertNotEqual(termios.tcgetattr(self.slave), self.old)

    def ensure_stopped(self):
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait(timeout=3)

    def expect(self, needle):
        deadline = time.monotonic() + 5
        while needle not in self.buffer:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.master], [], [], max(0, left))[0]:
                self.fail(
                    f"Did not receive {needle!r}. Last output: {self.buffer[-400:]!r}"
                )
            self.buffer = (self.buffer + os.read(self.master, 65536))[-300000:]
        self.buffer = self.buffer.split(needle, 1)[1]

    def send(self, keys):
        os.write(self.master, keys)

    def check_exit(self):
        self.expect(b"\033[?1049l")
        self.assertEqual(self.p.wait(timeout=3), 0)
        self.assertEqual(termios.tcgetattr(self.slave), self.old)

    def test_detail_edited_command_resize_save_and_exit(self):
        self.launch("play", "the-hollow", "--detail", "4")
        self.expect(b"Twilight")
        self.send(b"5")
        self.expect(b"Moonlight")
        self.send(b" examine belx\177l\r")
        self.expect(b"Two tally marks")
        self.send(b"ring twice\rnorth\rtake key\rsave live\r")
        self.expect(b"Saved as live")
        self.resize(48, 16)
        self.expect(b"Resize to 60")
        self.resize(75, 25)
        self.expect(b"Moonlight")
        self.send(b"replay\rload live\ri\r")
        self.expect(b"You carry brass key")
        self.send(b"quit\r")
        self.check_exit()

    def test_live_preview_recovers_from_typo_during_input(self):
        project = new_project(self.root / "garden", "blank")
        self.launch("preview", "-p", str(project))
        self.expect(b"The trees rustle")
        self.send(b"loo")
        self.expect(b"loo")
        room = project / "rooms/clearing.yaml"
        source = room.read_text()
        room.write_text(source.replace("moon", "mooon"))
        self.expect(b"last good scene")
        room.write_text(source.replace("The trees rustle", "A very small bird sings"))
        self.expect(b"A very small bird sings")
        self.send(b"k\r")
        self.send(b"help\r")
        self.expect(b"EXITS lists routes")
        self.send(b"quit\r")
        self.check_exit()

    def test_sigterm_restores_tty(self):
        self.launch("play", "low-tide")
        self.expect(b"Etching")
        self.p.send_signal(signal.SIGTERM)
        self.check_exit()


class IncrementalDrawingTests(unittest.TestCase):
    def test_one_changed_star_does_not_redraw_a_whole_line(self):
        from hollow_engine import encode
        from hollow_engine.drawing import NIGHT
        from hollow_engine.terminal import changes

        cells = [(".", (90 + x, 120, 200), NIGHT) for x in range(72)]
        before = encode(cells).indented(10)
        cells[23] = ("*", (221, 222, 223), NIGHT)
        after = encode(cells).indented(10)
        patch = "".join(changes([after], [before]))
        self.assertIn("\033[1;34H", patch)
        self.assertIn("*", patch)
        self.assertNotIn(".", patch)
        self.assertLess(len(patch), len(after) // 10)
        self.assertEqual(list(changes([after], [after])), [])
        self.assertIn("\033[2K", "".join(changes([after], [])))
