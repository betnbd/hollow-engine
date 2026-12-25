"""Persistence round trips and failure isolation."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from examples.the_hollow import Clearing
from hollow_engine.storage import SaveError, restore, save_directory, snapshot


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = Clearing(save_dir=self.root)
        for i, cmd in enumerate(self.game.project.data["walkthrough"]):
            if cmd == "east":
                break
            self.game.command(cmd, i * 3)
        self.game.command("drop key", 55)

    def test_named_save_round_trip_in_fresh_session(self):
        g = self.game
        g.command("examine stones", 60)
        g.command("save first_trip", 61)
        g.command("light lantern", 62)
        g.command("save", 63)
        self.assertEqual(g.saves.list(), ["first_trip", "quick"])
        other = Clearing(save_dir=self.root, detail=4)
        other.command("restore first_trip", 1)
        self.assertEqual(snapshot(g), snapshot(other))
        self.assertEqual(other.detail, 4)
        self.assertFalse(other.cues)
        self.assertFalse(other.undo_stack)
        self.assertTrue(other.state["found_glass"])
        other.command("take key", 2)
        other.command("east", 3)
        other.command("answer", 4)
        self.assertTrue(other.finished)
        self.assertFalse(g.finished)

    def test_corrupt_save_does_not_change_world(self):
        g = self.game
        g.command("save", 70)
        original = snapshot(g)
        for data in ("{", "null", "{}", "[1,2]", "1" * 5000, "A" * 1_000_001):
            with self.subTest(data=data[:6]):
                g.saves.path("quick").write_text(data)
                g.command("load", 80)
                self.assertEqual(original, snapshot(g))
                self.assertNotIn("Restored", g.story(80)[0])
        g.command("load missing", 81)
        self.assertIn("No save", g.story(81)[0])

    def test_foreign_or_impossible_state_rejected_before_mutation(self):
        g = self.game
        original = snapshot(g)
        for change in (
            {"location": "missing"},
            {"game": "another"},
            {"visited": None},
            {"schema": 2},
            {"schema": True},
            {"schema": 1.0},
            {"visited": ["cellar", "cellar"]},
            {"flags": {"new": True}},
            {"flags": []},
            {"inventory": ["door"]},
            {"open": ["bell"]},
            {"locked": ["chest"]},
            {"lit": ["lamp"]},
            {"inventory": [{}]},
            {"visited": [[]]},
            {"places": {**g.places, "key": "in:key"}},
            {"places": {**g.places, "key": "in:unknown"}},
            {"places": {**g.places, "door": None}},
        ):
            with self.subTest(change=change):
                with self.assertRaises(SaveError):
                    restore(g, {**original, **change}, 99)
                self.assertEqual(original, snapshot(g))

    def test_path_traversal_and_slot_names(self):
        for slot in (
            "../slot",
            "a/b",
            "..",
            "a " * 30,
            "f" * 33,
            "/var/tmp/path",
            ".bad",
        ):
            with self.assertRaises(SaveError):
                self.game.saves.path(slot)
        self.game.command("save ../oops", 80)
        self.assertFalse((self.root / "oops.json").exists())

    def test_oversized_save_keeps_the_previous_slot(self):
        g = self.game
        g.command("save", 60)
        path = g.saves.path("quick")
        before = path.read_bytes()
        with patch("hollow_engine.storage.SAVE_LIMIT", len(before)):
            self.assertEqual(g.saves.read("quick"), snapshot(g))
            with self.assertRaisesRegex(SaveError, "too large"):
                g.saves.write("quick", {**snapshot(g), "extra": True})
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_failed_replace_keeps_last_good_file(self):
        g = self.game
        g.command("save", 60)
        path = g.saves.path("quick")
        before = path.read_bytes()
        g.command("east", 61)
        with patch(
            "hollow_engine.storage.os.replace", side_effect=OSError("disk full")
        ):
            g.command("save", 62)
        self.assertIn("disk full", g.story(63)[0])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(json.loads(before)["location"], "cellar")
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_save_mid_animation_restores_completed_action(self):
        g = Clearing(save_dir=self.root)
        g.command("ring twice", 1)
        g.command("save echo", 1.1)
        g.command("replay", 1.2)
        g.command("load echo", 1.3)
        self.assertTrue(g.matches("answered", now=1.3))
        self.assertEqual(g.rings, [])
        g.command("north", 1.4)
        self.assertEqual(g.location, "porch")

    def test_save_location_environment(self):
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(self.root)}, clear=True):
            self.assertEqual(save_directory(), self.root / "hollow-engine/saves")
            os.environ["HOLLOW_SAVE_DIR"] = str(self.root / "custom")
            self.assertEqual(save_directory(), self.root / "custom")
