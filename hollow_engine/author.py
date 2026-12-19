"""Project scaffolding, walkthroughs and last-good live preview."""

from __future__ import annotations

import re
import shutil
import tempfile
from contextlib import suppress
from pathlib import Path

from .adventure import Adventure
from .art.model import ALIASES, DEPTH
from .project import compile_project, load_project, project_files
from .schema import ProjectError, identifier
from .storage import SaveError, restore, snapshot

EXAMPLES = ("low-tide", "the-hollow")
BLANK = """name: The Clearing
description: The trees rustle in the breeze.
scene: [stars, moon, pines, grass, fireflies]
"""


def example_path(name):
    parent = Path(__file__).resolve().parent
    bundled = parent / "examples"
    if not bundled.is_dir():
        bundled = parent.parent / "examples"
    return bundled / name.replace("-", "_")


def resolve_project(directory=None):
    if directory is None:
        return (
            Path.cwd() if project_files(Path.cwd())[0] else example_path("the-hollow")
        )
    if str(directory) in EXAMPLES and not Path(directory).exists():
        return example_path(str(directory))
    return Path(directory).expanduser()


def new_project(destination, example="low-tide"):
    root = Path(destination).expanduser().absolute()
    slug = re.sub("[^a-z0-9]+", "-", root.name.lower()).strip("-")
    identifier(slug, "project folder")
    if root.exists():
        raise ProjectError(f"{root} already exists. Choose a new directory.")
    if example not in (*EXAMPLES, "blank"):
        raise ProjectError(f"Unknown example {example!r}.")
    root.mkdir(parents=True)
    try:
        (root / "rooms").mkdir()
        title = slug.replace("-", " ").title()
        if example == "blank":
            source = "schema: 1\nstart: clearing\n"
            (root / "rooms/clearing.yaml").write_text(BLANK, encoding="utf-8")
        else:
            template = example_path(example)
            source = (template / "game.yaml").read_text(encoding="utf-8")
            source = re.sub(r"^(id|title):.*\n", "", source, flags=re.MULTILINE)
            for room in (template / "rooms").glob("*.yaml"):
                shutil.copyfile(room, root / "rooms" / room.name)
        manifest = f'id: {slug}\ntitle: "{title}"\n' + source
        (root / "game.yaml").write_text(manifest, encoding="utf-8")
        load_project(root)
    except BaseException:
        # Only clean up this newly created scaffold, never an existing project.
        shutil.rmtree(root)
        raise
    return root


def check(project):
    """Exercise the full authored route without touching real player saves."""
    commands = project.data.get("walkthrough", [])
    if not commands:
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        game = Adventure(project, save_dir=tmp)
        for i, command in enumerate(commands, 1):
            if not game.command(command, i * 5):
                raise ProjectError(f"walkthrough[{i - 1}] quit before the ending")
        if not game.finished:
            message = " ".join(game.story(len(commands) * 5 + 3601))
            raise ProjectError(
                f"walkthrough did not reach an ending in {game.location}. Last reply: {message}"
            )
    return len(commands)


def room_id(project, name):
    if not name:
        return project.start
    if name in project.rooms:
        return name
    for key, room in project.rooms.items():
        if re.sub(r"\W+", "_", room["name"].lower()) == name.lower():
            return key
    raise ProjectError(
        f"Unknown room {name!r}. Available rooms: {', '.join(project.rooms)}"
    )


def asset_project(name):
    kind = ALIASES.get(name, name)
    if kind not in DEPTH:
        raise ProjectError(
            f"Unknown asset {name!r}. Run 'hollow assets' to see available names."
        )
    item = {"type": kind, "lit": True}
    if kind == "lightning":
        item["animated"] = False
    return compile_project(
        {
            "id": "asset-preview",
            "title": "Asset preview",
            "start": kind,
            "rooms": {
                kind: {
                    "name": kind,
                    "description": f"{kind}   /   Press 1-5 to change style.",
                    "scene": [item],
                }
            },
        }
    )


def signature(root):
    files = []
    for paths in project_files(root):
        for path in paths:
            st = path.stat()
            files.append((path, st.st_ino, st.st_mtime_ns, st.st_size))
    return tuple(files)


def arrival(project, key):
    """Reproduce the first visit without writing to the player's save folder."""
    commands = project.data.get("walkthrough", [])
    if commands and key != project.start:
        with tempfile.TemporaryDirectory() as tmp:
            game = Adventure(project, save_dir=tmp)
            for i, command in enumerate(commands, 1):
                if not game.command(command, i * 5):
                    break
                if game.location == key:
                    return snapshot(game)
    return None


class Preview(Adventure):
    def __init__(self, project, *, start, fresh=False, **kwargs):
        self.fresh = fresh
        self.initial = None if fresh else arrival(project, start)
        super().__init__(project, start=start, **kwargs)

    def restart(self, now):
        super().restart(now)
        if self.initial:
            restore(self, self.initial, now)
            self.start = now
        self.baseline = snapshot(self)


class Watcher:
    """Poll for edits including atomic replacements, additions and deletions."""

    def __init__(self, project):
        self.root = project.root
        self.previous = signature(self.root)
        self.next_poll = 0
        self.message = ""

    def poll(self, game, now):
        if now < self.next_poll:
            return game, self.message
        self.next_poll = now + 0.25
        try:
            current = signature(self.root)
            if current == self.previous:
                return game, self.message
            self.previous = current
            project = load_project(self.root)
            key = game.location if game.location in project.rooms else project.start
            new = Preview(
                project,
                start=key,
                fresh=getattr(game, "fresh", False),
                now=now,
                detail=game.detail,
                save_dir=game.saves.folder.parent,
            )
            progress = snapshot(game)
            if project.id == game.project.id and progress != getattr(
                game, "baseline", None
            ):
                # Structural edits may invalidate the old inventory or flags.
                with suppress(SaveError):
                    restore(new, progress, now)
            new.skip(now)
        except (ProjectError, OSError) as exc:
            self.message = "Showing last good scene. " + str(exc).replace(
                str(self.root) + "/", ""
            )
            return game, self.message
        self.message = ""
        return new, ""
