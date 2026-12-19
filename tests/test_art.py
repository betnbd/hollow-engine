"""Regression shots of the original scene and independent asset checks."""

import hashlib
import re
import unittest

from examples.the_hollow import Clearing
from hollow_engine import Element, Frame, Scene, render, screen
from hollow_engine.art.model import DEPTH, GROUPS

ANSI = re.compile(r"\033\[[;0-9]+m")
# Full screen and cursor hashes from the last Python-only clearing (83efecf).
# Each covers four sizes and seven instants, including the moving bell.
REFERENCE = (
    "42ded7428f680b6a0c1d80a61b7a0214ba8bafbeb18a8985ec6b0c879a8ed9a0",
    "8971aeef416bb4fb042942c68893248638e6aba500f3161ec689a48e19de05fa",
    "8679e89880baefbf2548df36d7adb94b6187854761879914643fe81ef84ad473",
    "836470d4949c6e61369c33c0d369e54b16e8ffe3273f218daaff4c25a9991b64",
    "bdd4f3b1957a7b639d4c1cfdd3772af7d83bb05c6c0321ab2cf5625048f4ee70",
)


def draw(kind, level, t=0, **config):
    scene = Scene((Element(kind, **config),))
    return list(render(scene, Frame(80, 22, t, 12, level)))


class ArtTests(unittest.TestCase):
    def test_original_140_frames(self):
        for level, expected in enumerate(REFERENCE, 1):
            checksum = hashlib.sha256()
            for dims in ((60, 20), (80, 24), (106, 34), (132, 42)):
                game = Clearing(0, level)
                for t in (0, 0.51, 1.3, 2.85, 4.6, 5.22, 7.9):
                    if t == 5.22:
                        game.command("ring twice", 5)
                    checksum.update(str(screen(game, t, dims, "")).encode())
            self.assertEqual(checksum.hexdigest(), expected, f"art level {level}")

    def test_every_asset_renders_in_all_five_styles_and_clips(self):
        self.assertEqual(
            set(DEPTH), {kind for group in GROUPS.values() for kind in group}
        )
        for level in range(1, 6):
            for w, h, pos in (
                (60, 12, "auto"),
                (84, 17, (0, 0)),
                (100, 24, (100, 100)),
            ):
                f = Frame(w, h, 0, 12, level)
                empty = list(render(Scene(()), f))
                for kind in DEPTH:
                    with self.subTest(level=level, position=pos, asset=kind):
                        scene = Scene(
                            (
                                Element(
                                    kind, position=pos, lit=True, opened=pos != (0, 0)
                                ),
                            )
                        )
                        rows = list(render(scene, f))
                        self.assertEqual(len(rows), h)
                        if pos == "auto":
                            self.assertNotEqual(rows, empty)
                        for line in rows:
                            visible = ANSI.sub("", line)
                            self.assertEqual(len(visible), w)
                            if level <= 3:
                                self.assertTrue(visible.isascii())

    def test_freeze_each_asset(self):
        for level in range(1, 6):
            for name in DEPTH:
                with self.subTest(level=level, name=name):
                    self.assertTrue(
                        draw(name, level, 0, animated=False, lit=True)
                        == draw(name, level, 5.75, animated=False, lit=True)
                    )

    def test_motion_is_repeatable(self):
        for level in range(1, 6):
            for name in (
                "rain",
                "snow",
                "fog",
                "fireflies",
                "clouds",
                "spider",
                "river",
                "birds",
                "flame",
            ):
                with self.subTest(level=level, name=name):
                    initial = draw(name, level, 0)
                    later = draw(name, level, 2.1)
                    self.assertNotEqual(initial, later)
                    self.assertEqual(initial, draw(name, level, 0))

    def test_layer_order_applies_to_half_blocks_and_ascii(self):
        for level in range(1, 6):
            f = Frame(90, 20, 5, 8, level)
            cover = Element("wall")
            for kind in ("chair", "chest", "bell", "cottage"):
                hidden = list(render(Scene((Element(kind), cover)), f))
                background = list(render(Scene((cover,)), f))
                shown = list(render(Scene((cover, Element(kind))), f))
                self.assertTrue(hidden == background, kind)
                self.assertTrue(hidden != shown, kind)

    def test_hidden_assets_dont_appear_early(self):
        for level in range(1, 6):
            f = Frame(90, 20, 1, 1, level)
            empty = list(render(Scene(()), f))
            for kind in ("lantern", "table", "key", "spider", "door", "fog"):
                self.assertEqual(
                    list(render(Scene((Element(kind, start=5),)), f)), empty
                )


class CustomArtTests(unittest.TestCase):
    def test_frame_alignment_transparency_palette_and_pixel_pair(self):
        from hollow_engine.art.custom import animation

        clip = animation(
            {
                "frames": ["|o\n|", "|-\n|"],
                "pixels": ["a\nb", "b\na"],
                "fps": 2,
                "palette": {"a": "ff5533", "b": "6699ff", "o": "aa8855"},
            },
            "example",
        )
        scene = Scene((Element("sprite", clip=clip),))

        def sample(t, detail):
            return "".join(render(scene, Frame(80, 16, t, 6, detail)))

        self.assertIn("|o", ANSI.sub("", sample(0, 1)))
        self.assertIn("|-", ANSI.sub("", sample(0.5, 3)))
        self.assertIn("38;2;170;136;85m", sample(0, 3))
        self.assertIn("38;2;255;85;51m", sample(0, 5))
        self.assertIn("48;2;102;153;255m", sample(0, 5))
        for level in range(1, 6):
            self.assertEqual(sample(0, level), sample(1, level))
            self.assertNotEqual(sample(0, level), sample(0.5, level))

    def test_bad_drawing_is_rejected(self):
        from hollow_engine.art.custom import animation
        from hollow_engine.schema import ProjectError

        for fields in (
            {"frames": "☀"},
            {"frames": "word\033[0m"},
            {"frames": []},
            {"fps": 0},
            {"frames": ["a", "b"], "pixels": "c"},
            {"palette": {"ab": "ff00aa"}},
            {"ink": "oops"},
        ):
            with self.subTest(fields=fields), self.assertRaises(ProjectError):
                animation(fields, "drawing")
