"""Validation, example generation, structural edits and hot reload."""

import json
import tempfile
import unittest
from pathlib import Path

from hollow_engine import Adventure, Frame, ProjectError, compile_project, load_project
from hollow_engine.author import Preview, Watcher, check, example_path, new_project
from hollow_engine.storage import SaveError, restore, snapshot


def one_room(**fields):
    return {
        "id": "trial",
        "title": "Trial",
        "start": "room",
        "rooms": {"room": {"name": "One", **fields}},
    }


class SchemaTests(unittest.TestCase):
    def test_deeply_nested_containers_and_indirect_cycles(self):
        boxes = {
            f"box{i}": {"container": True, "portable": True, "inside": f"box{i+1}"}
            for i in range(1500)
        }
        boxes["box1500"] = {"container": True, "portable": True}
        boxes["other"] = {"inside": "box1"}
        data = one_room(objects=boxes)
        game = Adventure(compile_project(data))
        saved = snapshot(game)
        restore(game, saved, 1)
        self.assertEqual(snapshot(game), saved)

        places = {**saved["places"], "box1500": "in:box1"}
        with self.assertRaisesRegex(SaveError, "container"):
            restore(game, {**saved, "places": places}, 2)
        self.assertEqual(snapshot(game), saved)

        boxes["box1500"]["inside"] = "box1"
        with self.assertRaisesRegex(ProjectError, "containment cycle"):
            compile_project(data)

    def test_invalid_project_fields(self):
        for overrides in (
            {"id": "../up"},
            {"schema": 7},
            {"rooms": {}},
            {"start": "north"},
            {"flags": {"a": "yes"}},
            {"title": "bad\x1b[2J"},
            {"walkthrough": "north"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ProjectError):
                compile_project({**one_room(), **overrides})

    def test_invalid_room_fields(self):
        for fields in (
            {"descripton": "typo"},
            {"scene": ["skies"]},
            {"scene": "moon"},
            {"exits": {"west": "nowhere"}},
            {"exits": {"up": {"to": "room", "when": "unbound"}}},
            {"actions": {"test": {"set": ["missing"], "text": "bar"}}},
            {"actions": {"test": [{"text": "a"}, {"text": "b"}]}},
            {"actions": {"inspect": "test"}},
            {"actions": {"test": {"text": "a", "beats": [0, 0.1]}}},
            {"actions": {"test": {"text": "a", "go": "none"}}},
            {"actions": {"test": {"text": "a", "when": "has key"}}},
            {"objects": {"key": {"key": "lamp"}}},
            {"objects": {"key": {"inside": "box"}, "box": {}}},
            {"objects": {"box": {"inside": "box", "container": True}}},
            {"objects": {"box": {"locked": True, "open": True}}},
            {"objects": {"key": {"weight": 1}}},
            {"scene": [{"type": "lamp", "position": [1, 2]}]},
            {"scene": [{"type": "moon", "min_detail": 4, "max_detail": 3}]},
            {"scene": [{"type": "rain", "density": "blizzard"}]},
            {"scene": [{"type": "bell", "interactive": True}]},
            {"scene": [{"type": "key", "count": -10}]},
            {"scene": [{"type": "key", "position": [101, 50]}]},
            {"scene": [{"type": "key", "offset": [1, 2, 3]}]},
            {"scene": [{"type": "sun", "layer": "unknown"}]},
            {"scene": [{"type": "sun", "object": "sun"}]},
            {"scene": ["moon", "moon"]},
            {"scene": [{"type": "moon", "delay": float("nan")}]},
            {"environment": {"weather": "smog"}},
            {"environment": {"time": "future"}},
            {"discovery": [{"reveal": ["moon"], "text": "Missing."}]},
            {"discovery": [{"text": "A", "at": 2}, {"text": "B", "at": 1}]},
            {"duration": 1, "discovery": [{"text": "Late.", "at": 1}]},
        ):
            with (
                self.subTest(fields=fields),
                self.assertRaisesRegex(ProjectError, r"game\.rooms\.room|cycle"),
            ):
                compile_project(one_room(**fields))

    def test_compile_orders_layers_and_attaches_discovery(self):
        p = compile_project(
            one_room(
                discovery=[
                    {"text": "Dark."},
                    {"text": "Light.", "at": 1, "reveal": ["lamp"]},
                ],
                scene=[
                    {"type": "grass", "layer": 55},
                    {
                        "type": "lantern",
                        "id": "lamp",
                        "layer": "middle",
                        "delay": 0.5,
                        "lit": True,
                        "min_detail": 3,
                        "min_height": 16,
                        "min_width": 80,
                        "position": [20, 70],
                        "offset": [2, -1],
                    },
                    "stars",
                ],
                environment={"weather": "storm"},
            )
        )
        game = Adventure(p)
        scene = game.scene(Frame(100, 21, 10, 10, 3))
        self.assertEqual(
            [e.kind for e in scene.elements],
            ["stars", "lantern", "grass", "rain", "lightning"],
        )
        lamp = scene.find("lantern")
        self.assertTrue(lamp.lit)
        self.assertEqual(lamp.start, 1.5)
        self.assertEqual(lamp.anchor(100, 21, 0, 0), (22, 13))
        for w, h, d in ((100, 21, 2), (70, 21, 4), (100, 12, 4)):
            self.assertIsNone(game.scene(Frame(w, h, 10, 10, d)).find("lantern"))

    def test_walkthrough_requires_a_real_ending(self):
        with self.assertRaisesRegex(ProjectError, "ending"):
            check(compile_project({**one_room(), "walkthrough": ["look"]}))

    def test_conditional_visual_binding(self):
        g = Adventure(
            compile_project(
                one_room(
                    objects={"lantern": {"portable": True, "lit": False}},
                    scene=[
                        {"type": "lantern", "interactive": True},
                        {"type": "flame", "when": "lit lantern"},
                    ],
                )
            )
        )
        f = Frame(80, 16, 8, 8, 5)
        self.assertFalse(g.scene(f).find("lantern").lit)
        self.assertIsNone(g.scene(f).find("flame"))
        g.command("light lamp", 1)
        g.command("light lantern", 2)
        self.assertTrue(g.scene(f).find("lantern").lit)
        self.assertTrue(g.scene(f).find("flame"))
        g.command("take it", 3)
        self.assertIsNone(g.scene(f).find("lantern"))


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_json_and_yaml(self):
        (self.root / "game.json").write_text(json.dumps(one_room()), encoding="utf-8")
        self.assertEqual(load_project(self.root).id, "trial")
        (self.root / "game.yml").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ProjectError, "expected one"):
            load_project(self.root)

    def test_yaml_preserves_english_and_rejects_duplicate_keys(self):
        manifest = self.root / "game.yaml"
        manifest.write_text(
            "id: test\ntitle: No\nstart: room\nrooms:\n  room:\n    name: Yes\n    environment: {wind: still}\n"
        )
        p = load_project(self.root)
        self.assertEqual(p.title, "No")
        self.assertEqual(p.rooms["room"]["name"], "Yes")
        manifest.write_text("id: test\nid: shadow\n")
        with self.assertRaisesRegex(ProjectError, "duplicate key"):
            load_project(self.root)

    def test_yaml_rejects_code_tags_and_malformed_text(self):
        manifest = self.root / "game.yaml"
        for data in (
            "title: !!python/object:datetime.date {}",
            "title: !!bool oops",
            "title: !!timestamp oops",
            "rooms: [",
            "title: {x, y: [",
            "rooms: !!set {a: null}",
        ):
            manifest.write_text(data)
            with self.assertRaisesRegex(ProjectError, "game.yaml"):
                load_project(self.root)

    def test_new_never_replaces_existing_data(self):
        file = self.root / "notes"
        file.write_text("keep")
        with self.assertRaises(ProjectError):
            new_project(self.root)
        self.assertEqual(file.read_text(), "keep")
        for template in ("low-tide", "the-hollow", "blank"):
            root = new_project(self.root / f"Copy of {template}", template)
            project = load_project(root)
            self.assertEqual(project.id, "copy-of-" + template)
            self.assertFalse(list(root.rglob("*.py")))
            check(project)

    def test_errors_name_the_file_and_field(self):
        folder = new_project(self.root / "test", "blank")
        (folder / "rooms/clearing.yaml").write_text("name: Example\nscene: [incorrect]")
        with self.assertRaisesRegex(
            ProjectError, r"rooms/clearing.yaml\.scene\[0\].*incorrect"
        ):
            load_project(folder)

    def test_preview_reaches_room_or_uses_blank_state(self):
        p = load_project(example_path("the-hollow"))
        game = Preview(p, start="cellar")
        self.assertTrue(game.visible("chest"))
        self.assertTrue(game.matches(["lit lantern", "has lantern"]))
        game.command("open chest", 10)
        game.command("replay", 20)
        self.assertNotIn("chest", game.opened)
        self.assertTrue(game.visible("chest"))
        self.assertFalse(Preview(p, start="cellar", fresh=True).visible("chest"))

    def test_watcher_preserves_state_through_bad_edit_and_repair(self):
        folder = new_project(self.root / "copy")
        p = load_project(folder)
        watch = Watcher(p)
        game = Preview(p, start="inlet", detail=5)
        game.command("take lantern", 0)
        before = snapshot(game)
        path = folder / "rooms/inlet.yaml"
        text = path.read_text()
        path.write_text("description: [")
        same, error = watch.poll(game, 1)
        self.assertIs(game, same)
        self.assertIn("line", error)
        self.assertIn("inlet.yaml", error)
        path.write_text(text.replace("Gulls wheel", "Clouds pass"))
        refreshed, warning = watch.poll(game, 2)
        self.assertFalse(warning)
        self.assertEqual(snapshot(refreshed), before)
        self.assertEqual(refreshed.detail, 5)
        self.assertIn("Clouds pass", refreshed.story(2)[0])
        self.assertIs(watch.poll(refreshed, 3)[0], refreshed)
        path.write_text(text)
        again, warning = watch.poll(refreshed, 4)
        self.assertFalse(warning)
        self.assertEqual(snapshot(again), before)
