import unittest

from examples.switchboard import make_game
from hollow_engine import Canvas, Frame, Game, Room, screen


class EngineTests(unittest.TestCase):
    def test_rooms_and_replay(self):
        game = make_game()
        self.assertEqual(game.story(0), ["", ""])
        game.command("TOGGLE", 1)
        game.command("go east", 2)
        self.assertEqual(game.location, "scope")
        self.assertEqual(game.story(2), ["", ""])
        self.assertTrue(game.state["power"])
        self.assertNotEqual(
            screen(game, 4, (80, 24), "")[0], screen(game, 4.3, (80, 24), "")[0]
        )
        game.command("west", 5)
        self.assertIn("TOGGLE", game.story(5)[1])
        self.assertTrue(game.state["power"])
        game.command("replay", 6)
        self.assertEqual(game.state, {})
        self.assertEqual(game.visited, {"panel"})

    def test_invalid_exit(self):
        with self.assertRaises(ValueError):
            Game("Bad route", {"a": Room(exits={"out": "b"})})

    def test_independent_sessions(self):
        rooms = {"one": Room(actions={"take": lambda g, *args: g.inventory.add("key")})}
        first, second = Game("A", rooms), Game("B", rooms)
        first.command("take", 0)
        first.command("inventory", 1)
        self.assertEqual(first.story(2), ("key",))
        self.assertFalse(second.inventory)

    def test_canvas_clips(self):
        canvas = Canvas(Frame(4, 1, 0, 0, 1))
        canvas.text(-1, 0, "abcdef")
        canvas.text(0, 1, "other")
        self.assertTrue(next(iter(canvas)).endswith("bcde"))
