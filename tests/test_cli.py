"""End-to-end console and zipapp checks without network or external tools."""

import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from hollow_engine import load_project
from hollow_engine.author import example_path
from hollow_engine.build import build

ROOT = Path(__file__).resolve().parents[1]


class CommandTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.env = dict(
            os.environ, HOLLOW_SAVE_DIR=str(self.root / "saves"), PYTHONPATH=str(ROOT)
        )

    def cli(self, *args, stdin="", status=0):
        p = subprocess.run(
            [sys.executable, "-m", "hollow_engine", *args],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
            input=stdin,
            timeout=15,
        )
        self.assertEqual(p.returncode, status, p.stderr)
        return p.stdout if status == 0 else p.stderr

    def test_scaffold_preview_check_play_and_build(self):
        self.cli("new", "my-game")
        self.assertTrue((self.root / "my-game/rooms/inlet.yaml").is_file())
        self.assertIn("already exists", self.cli("new", "my-game", status=1))
        self.assertIn("3 walkthrough steps", self.cli("check", "my-game"))
        frame = self.cli(
            "preview",
            "tower",
            "-p",
            "my-game",
            "--detail",
            "5",
            "--once",
            "--size",
            "80x24",
        )
        self.assertIn("tower", frame)
        self.assertIn("Moonlight", frame)
        self.assertEqual(len(frame.splitlines()), 24)
        text = self.cli(
            "play",
            "my-game",
            "--text",
            stdin="take lamp\ne\ntake it\nlight beacon\nq\n",
        )
        self.assertNotIn("\033", text)
        self.assertIn("The End", text)
        self.cli("build", "my-game")
        self.assertTrue((self.root / "dist/my-game.pyz").is_file())

    def test_helpful_cli_errors(self):
        self.assertIn("Unknown room", self.cli("preview", "absent", "--once", status=1))
        self.assertIn(
            "Unknown asset",
            self.cli("preview", "--asset", "nonexistent", "--once", status=1),
        )
        self.assertIn("interactive terminal", self.cli("play", "the-hollow", status=1))
        self.assertIn(
            "No save",
            self.cli("play", "the-hollow", "--text", "--load", "missing", status=1),
        )
        self.assertIn(
            "60x20", self.cli("preview", "--size", "59x12", "--once", status=2)
        )

    def test_preview_demo_and_assets(self):
        self.assertIn("bell", self.cli("assets"))
        self.assertIn("Moonrise", self.cli("preview", "forest_clearing", "--once"))
        self.assertIn(
            "Twilight", self.cli("preview", "--asset", "bell", "-d", "4", "--once")
        )
        self.assertNotIn("Moonrise", self.cli("preview", "--once", "--at", "0"))

    def test_cross_process_slot(self):
        self.cli(
            "play", "--text", stdin="ring twice\nnorth\ntake key\nsave cross\nquit\n"
        )
        text = self.cli("play", "--text", "--load", "cross", stdin="i\nquit\n")
        self.assertIn("brass key", text)
        self.assertIn("door", text)

    def test_build_is_deterministic_and_carries_only_story_and_player(self):
        self.cli("new", "game", "--example", "the-hollow")
        root = self.root / "game"
        (root / "notes.txt").write_text("draft")
        (root / "module.py").write_text("raise RuntimeError()")
        project = load_project(root)
        one = build(project, self.root / "one.pyz")
        two = build(project, self.root / "two.pyz")
        self.assertEqual(one.read_bytes(), two.read_bytes())
        with zipfile.ZipFile(one) as archive:
            self.assertIn("LICENSE", archive.namelist())
            self.assertIn("hollow_engine/story.json", archive.namelist())
            self.assertFalse(
                any(
                    key.endswith((".yaml", "notes.txt", "module.py"))
                    for key in archive.namelist()
                )
            )
        self.assertIn("--force", self.cli("build", "game", "-o", "one.pyz", status=1))
        self.cli("build", "game", "-o", "one.pyz", "--force")

    def test_offline_play_to_end_without_site_packages(self):
        for example in ("low-tide", "the-hollow"):
            p = load_project(example_path(example))
            game = build(p, self.root / (p.id + ".pyz"))
            commands = "\n".join([*p.data["walkthrough"], "quit", ""])
            # Empty PYTHONPATH and no site packages, even when the tests run in a venv.
            result = subprocess.run(
                [sys.executable, "-S", str(game), "--text"],
                cwd=self.root,
                env={**self.env, "PYTHONPATH": ""},
                input=commands,
                text=True,
                capture_output=True,
                check=False,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("The End", result.stdout)

    def test_documented_game_builds_from_guide(self):
        import re

        guide = (ROOT / "docs/guide.md").read_text(encoding="utf-8")
        blocks = re.findall(r"\x60{3}yaml\n(.*?)\x60{3}", guide, re.DOTALL)
        self.assertEqual(len(blocks), 2)
        name = "thirteenth-hour"
        self.cli("new", name, "--example", "blank")
        for path, content in zip(("game.yaml", "rooms/clearing.yaml"), blocks):
            (self.root / name / path).write_text(content, encoding="utf-8")
        self.assertIn("3 walkthrough steps", self.cli("build", name))
        result = self.cli(
            "play",
            name,
            "--text",
            stdin="open chest\ntake winding key\nwind clock with it\nq\n",
        )
        self.assertIn("At last, tomorrow. The End.", result)
