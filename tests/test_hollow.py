import re
import unittest

from examples.the_hollow import ECHO, ENDING, INTRO, Clearing
from examples.the_hollow.moonlight import landscape
from examples.the_hollow.scene import paint
from hollow_engine import screen


class Playtest(unittest.TestCase):
    def test_story(self):
        game = Clearing(0)
        self.assertEqual(game.story(0), [""] * 3)
        self.assertEqual(game.story(5), [line for _, line in INTRO])
        game.command("pull the cord", 6)
        self.assertEqual(game.story(8), ECHO)
        game.command("ring again", 9)
        self.assertEqual(game.story(12)[-1], ENDING[-1])
        game.command("look", 13)
        self.assertEqual(game.story(13), ENDING)
        game.command("replay", 14)
        self.assertIsNone(game.light_at)
        self.assertFalse(game.command("quit", 15))

    def test_switching_art_keeps_story_and_replay_keeps_art(self):
        g = Clearing(0)
        self.assertEqual(g.detail, 3)
        g.command("ring twice", 6)
        for i in range(1, 6):
            g.command(f"detail {i}", 9)
            self.assertEqual(g.detail, i)
            self.assertEqual(g.story(9), ENDING)
            self.assertEqual(g.rings, [6, 6.49])
        g.command("replay", 10)
        self.assertEqual(g.detail, 5)
        self.assertIsNone(g.light_at)

    def test_styles(self):
        frames = []
        for i in range(1, 6):
            g = Clearing(0, i)
            lines, _ = screen(g, 5, (100, 32), "")
            art = "\n".join(lines[2:-6])
            frames.append(art)
            visible = re.sub(r"\x1b\[[;0-9]+m", "", art)
            if i <= 3:
                self.assertTrue(visible.isascii())
            if i == 1:
                self.assertEqual(
                    set(re.findall(r"\x1b\[[;0-9]+m", art)), {"\x1b[38;2;255;255;255m"}
                )
            self.assertEqual("▀" in visible, i >= 4)
            if i == 4:
                self.assertIn("▒", visible)
                self.assertIn("//", visible)
                self.assertIn("[O]", visible)
            g.command("ring twice", 4.8)
            moving, _ = screen(g, 5, (100, 32), "")
            self.assertNotEqual(lines[2:-6], moving[2:-6])
        self.assertEqual(len(set(frames)), 5)

    def test_same_camera(self):
        for w, h in ((60, 12), (80, 16), (84, 17), (100, 24), (132, 34)):
            with self.subTest(width=w, height=h):
                layers = [["sky"] * w for _ in range(h)]
                paint(w, h, 6, 6, [], False, 4, layers=layers)
                scene = landscape(w, 2 * h, False)
                # Compare the actual brass silhouette, not the framing parameters.
                ascii_bell = {
                    (x, y)
                    for y, row in enumerate(layers)
                    for x, label in enumerate(row)
                    if label == "bell"
                }
                pic = [row.copy() for row in scene.pic]
                scene.bell(pic, 6, 6, [])
                lip = max(y for _, y in ascii_bell)
                pixel_bell = {
                    (x, y // 2)
                    for y, row in enumerate(pic)
                    for x, c in enumerate(row)
                    if c != scene.pic[y][x] and y // 2 <= lip
                }

                def bounds(points):
                    xs, ys = zip(*points)
                    return min(xs), max(xs), min(ys), max(ys)

                self.assertEqual(bounds(ascii_bell), bounds(pixel_bell))
                self.assertEqual(layers[scene.base // 2][scene.cx], "cord")
                self.assertEqual(layers[scene.top // 2][scene.cx], "wood")
                self.assertEqual(
                    layers[scene.chimney[1] // 2][scene.chimney[0]], "house"
                )

    def test_large_terminal_keeps_prompt_and_frame_fixed(self):
        screens = [screen(Clearing(0, i), 5, (190, 62), "look") for i in range(1, 6)]
        lines, cursor = screens[0]
        for other, pos in screens[1:]:
            self.assertEqual(pos, cursor)
            self.assertEqual(len(other), len(lines))
            self.assertEqual(
                [i for i, line in enumerate(other) if "-" * 60 in line],
                [i for i, line in enumerate(lines) if "-" * 60 in line][:2],
            )

    def test_layout(self):
        game = Clearing(0)
        for command, now in [
            ("examine bell", 1),
            ("ring the bell twice", 3),
            ("look", 7),
        ]:
            game.command(command, now)
            for w, h in ((60, 20), (80, 24), (124, 40), (180, 50)):
                for game.detail in range(1, 6):
                    lines, (row, col) = screen(game, now + 2.5, (w, h), "x" * 300)
                    self.assertLessEqual(row, h)
                    self.assertLessEqual(col, w)
                    for line in lines:
                        self.assertLessEqual(
                            len(re.sub(r"\x1b\[[;0-9]+m", "", line)), w
                        )
        self.assertEqual(game.story(10), ENDING)


if __name__ == "__main__":
    unittest.main()
