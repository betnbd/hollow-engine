"""Parser, world semantics and both complete sample adventures."""

import tempfile
import unittest
from pathlib import Path

from examples.the_hollow import ENDING, PROJECT, Clearing
from hollow_engine import Adventure, Frame, compile_project, load_project
from hollow_engine.author import check, example_path
from hollow_engine.parser import Intent, parse
from hollow_engine.storage import snapshot


class ParserTests(unittest.TestCase):
    def test_natural_phrases(self):
        for phrase, expected in {
            "Please, PICK up the brass key!": Intent("take", "brass key"),
            "pick it up": Intent("take", "it"),
            "put the book down": Intent("drop", "book"),
            "turn the lamp off": Intent("extinguish", "lamp"),
            "switch on the lantern": Intent("light", "lantern"),
            "look into the chest": Intent("search", "chest"),
            "listen to it": Intent("listen", "it"),
            "look at the old bell": Intent("examine", "old bell"),
            "pull on the rope two times": Intent("pull", "rope", twice=True),
            "please ring the brass bell twice": Intent(
                "ring", "brass bell", twice=True
            ),
            "speak into the shell": Intent("speak", "shell"),
            "head to the north": Intent("go", "north"),
            "go NE": Intent("go", "northeast"),
            "cross the bridge": Intent("go", "bridge"),
            "n": Intent("go", "north"),
            "x key": Intent("examine", "key"),
            "unlock door using the key": Intent("unlock", "door", "using", "key"),
            "put the coin in a box": Intent("put", "coin", "in", "box"),
            "get the key from the chest": Intent("take", "key", "from", "chest"),
            "save a_1": Intent("save", "a_1"),
            "restore My-Slot": Intent("load", "my-slot"),
        }.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase), expected)


class StoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.game = Clearing(save_dir=self.folder)
        self.now = 0

    def play(self, *commands):
        for command in commands:
            self.now += 6
            self.assertTrue(self.game.command(command, self.now))
        return " ".join(self.game.story(self.now + 5))

    def visit(self, room):
        for cmd in PROJECT.data["walkthrough"]:
            if self.game.location == room:
                return
            self.play(cmd)
        self.fail(f"Didn't reach {room}")

    def test_both_adventures_reach_the_end(self):
        self.assertEqual(check(PROJECT), 16)
        self.assertEqual(check(load_project(example_path("low-tide"))), 3)

    def test_graphics_never_change_story(self):
        for n in range(1, 6):
            self.game = Clearing(detail=n, save_dir=self.folder)
            for command in PROJECT.data["walkthrough"]:
                self.play(command)
                before = snapshot(self.game)
                self.play(f"detail {n % 5 + 1}")
                self.assertEqual(before, snapshot(self.game))
                self.assertEqual(len(list(self.game.art(80, 16, self.now))), 16)
            self.assertTrue(self.game.finished)

    def test_timed_effect_and_room_revisit(self):
        self.assertIn("No path", self.play("go to the cottage"))
        self.play("strike the bell twice")

        def current(t):
            return self.game.scene(Frame(100, 24, t, 6, 4))

        self.assertFalse(current(self.now + 0.55).find("cottage").lit)
        self.assertIsNone(current(self.now + 0.55).find("path"))
        self.assertTrue(current(self.now + 1.2).find("cottage").lit)
        self.assertTrue(current(self.now + 1.2).find("path"))
        self.assertEqual(self.game.rings, [self.now, self.now + 0.49])
        self.play("follow the path", "back")
        self.assertEqual(self.game.story(self.now), ENDING)
        self.assertIn("north", self.play("exits"))

    def test_keys_and_unreachable_references(self):
        self.assertIn("cannot see", self.play("take key"))
        self.visit("porch")
        self.assertIn("locked", self.play("open door"))
        self.assertIn("Take", self.play("unlock door with key"))
        self.play("pick up the brass key", "unlock the door with it")
        self.assertNotIn("door", self.game.locked)
        self.play("lock door", "use key on door", "open door", "enter the cottage")
        self.assertEqual(self.game.location, "workshop")
        self.assertIn("cannot see", self.play("close it"))
        self.assertIn("light in hand", self.play("down"))
        self.play("take oil lantern", "d")
        self.assertEqual(self.game.location, "workshop")
        self.play("turn on lamp", "down")
        self.assertEqual(self.game.location, "cellar")

    def test_hidden_items_and_darkness(self):
        self.visit("cellar")
        self.assertNotIn("shell", self.play("things"))
        self.assertIn("closed", self.play("look inside chest"))
        self.assertIn("spiral shell", self.play("open it"))
        self.play("get shell from the cedar chest")
        self.assertIn("shell", self.game.inventory)
        self.play("put shell in chest", "extinguish lamp")
        self.assertFalse(self.game.visible("shell"))
        self.assertFalse(self.game.visible("chest"))
        self.assertIn("lit lantern", self.play("east"))
        self.play("light lamp", "search stones")
        self.assertTrue(self.game.state["found_glass"])
        self.assertIn("spiral shell", self.play("search chest"))

    def test_optional_ending_and_restart(self):
        self.visit("lake")
        self.assertNotIn("The End", self.play("use key"))
        self.assertIn("The End", self.play("sing into the shell"))
        self.assertTrue(self.game.finished)
        self.play("undo")
        self.assertFalse(self.game.finished)
        self.assertIn("The End", self.play("use shell"))
        self.play("replay")
        self.assertEqual(snapshot(self.game), snapshot(Clearing()))
        self.assertEqual(self.game.rings, [])

    def test_drops_move_between_rooms(self):
        self.visit("workshop")
        self.play("drop key", "south", "north")
        self.assertIn("brass key", self.play("look"))
        self.assertTrue(self.game.here("key"))
        self.play("take it")
        self.assertNotIn("key", self.game.inventory)
        self.play("get key", "south")
        self.assertIn("brass key", self.play("inventory"))

    def test_tool_on_target_and_backtracking(self):
        self.game = Adventure(
            load_project(example_path("low-tide")), save_dir=self.folder
        )
        self.play("cross bridge", "light beacon")
        self.assertFalse(self.game.finished)
        self.play("back", "take lamp", "east", "use lamp on beacon")
        self.assertTrue(self.game.finished)
        self.assertIn("Smoke", self.play("look"))

    def test_new_objects_are_independent_per_session(self):
        self.visit("lake")
        other = Clearing()
        self.assertEqual(other.visited, {"clearing"})
        self.assertFalse(other.inventory)
        self.assertEqual(other.locked, {"door"})
        self.assertFalse(other.lit)
        self.assertFalse(other.state["answered"])


class AuthorRuleTests(unittest.TestCase):
    def game(self, objects, **room):
        return Adventure(
            compile_project(
                {
                    "id": "trial",
                    "title": "Trial",
                    "start": "one",
                    "flags": {"won": False},
                    "rooms": {
                        "one": {"name": "One", "objects": objects, **room},
                        "two": {"name": "Two", "exits": {"west": "one"}},
                    },
                }
            )
        )

    def test_disambiguation_and_pronouns(self):
        g = self.game({"red_key": {"portable": True}, "blue_key": {"portable": True}})
        g.command("take key", 1)
        self.assertIn("Which one", g.story(1)[0])
        g.command("red", 2)
        self.assertEqual(g.inventory, {"red_key"})
        g.command("drop it", 3)
        self.assertFalse(g.inventory)

    def test_hidden_exits_and_multiple_conditions(self):
        g = self.game(
            {"lever": {"actions": {"pull": {"text": "It opens.", "set": "won"}}}},
            exits={
                "east": {"to": "two", "when": ["won", "not finished"], "hidden": True}
            },
        )
        g.command("exits", 1)
        self.assertNotIn("east", g.story(1)[0])
        g.command("east", 2)
        self.assertEqual(g.location, "one")
        g.command("pull lever", 3)
        g.command("east", 4)
        self.assertEqual(g.location, "two")
        self.assertTrue(g.matches(["visited one", "in two", "not in one"]))

    def test_containers_cannot_form_cycles(self):
        g = self.game(
            {
                "satchel": {"container": True, "portable": True, "open": True},
                "box": {
                    "container": True,
                    "portable": True,
                    "inside": "satchel",
                    "open": True,
                },
            }
        )
        g.command("take satchel", 1)
        g.command("put satchel in box", 2)
        self.assertIn("itself", g.story(2)[0])
        self.assertEqual(g.inventory, {"satchel"})
        g.command("put satchel in satchel", 3)
        self.assertIn("itself", g.story(3)[0])

    def test_rule_effects_and_undo(self):
        g = self.game(
            {
                "coin": {"portable": True},
                "door": {"locked": True},
                "lamp": {"lit": False},
            },
            actions={
                "wish": {
                    "give": "coin",
                    "set": "won",
                    "open": "door",
                    "light": "lamp",
                    "text": "Wish granted.",
                },
                "forget": {
                    "remove": "coin",
                    "clear": "won",
                    "lock": "door",
                    "extinguish": "lamp",
                    "go": "two",
                },
            },
        )
        g.command("wish", 1)
        before = snapshot(g)
        self.assertTrue(
            g.matches(["open door", "not locked door", "has coin", "lit lamp", "won"])
        )
        g.command("forget", 2)
        self.assertTrue(
            g.matches(
                [
                    "not open door",
                    "locked door",
                    "not has coin",
                    "not lit lamp",
                    "not won",
                ]
            )
        )
        self.assertEqual(g.location, "two")
        g.command("undo", 3)
        self.assertEqual(before, snapshot(g))

    def test_use_respects_authored_actions_and_implicit_keys(self):
        g = self.game(
            {
                "key": {"portable": True},
                "door": {"key": "key", "locked": True},
                "lamp": {"lit": False, "actions": {"light": "The wick is soaked."}},
            }
        )
        g.command("take key", 1)
        g.command("use it", 2)
        self.assertNotIn("door", g.locked)
        g.command("use lamp", 3)
        self.assertEqual(g.story(3), ("The wick is soaked.",))
        self.assertNotIn("lamp", g.lit)

    def test_multiline_prose_and_named_exit(self):
        g = Adventure(
            compile_project(
                {
                    "id": "demo",
                    "title": "Demo",
                    "start": "here",
                    "rooms": {
                        "here": {
                            "name": "Here",
                            "exits": {"north": "pier"},
                            "description": "First.\nThen.\n",
                        },
                        "pier": {
                            "name": "The Quiet Pier",
                            "actions": {
                                "listen": {"text": "One.\nTwo.\n", "beats": [0, 1]}
                            },
                        },
                    },
                }
            )
        )
        self.assertEqual(g.story(3), ["First.", "Then."])
        g.command("walk to the quiet pier", 4)
        self.assertEqual(g.location, "pier")
        g.command("listen", 5)
        self.assertEqual(g.story(5), ("One.",))
        self.assertEqual(g.story(6), ("One.", "Two."))
