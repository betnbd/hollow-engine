"""Author, preview, play and package an animated terminal adventure."""

from __future__ import annotations

import argparse
import re
import shlex
import sys
from pathlib import Path

from .adventure import Adventure
from .art.model import GROUPS
from .author import (
    EXAMPLES,
    Preview,
    Watcher,
    asset_project,
    check,
    new_project,
    resolve_project,
    room_id,
)
from .build import build
from .drawing import backdrop
from .project import load_project
from .schema import ProjectError
from .terminal import play_options, screen, start


def size(text):
    match = re.fullmatch(r"(\d{1,3})[xX](\d{1,3})", text)
    if not match or int(match[1]) < 60 or int(match[2]) < 20:
        raise argparse.ArgumentTypeError("use COLSxROWS, at least 60x20")
    return int(match[1]), int(match[2])


def parser():
    result = argparse.ArgumentParser(prog="hollow", description=__doc__)
    result.add_argument("--version", action="version", version="Hollow Engine 0.2.0")
    commands = result.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", help="create a playable YAML project")
    new.add_argument("directory", metavar="DIRECTORY")
    new.add_argument(
        "--example",
        choices=(*EXAMPLES, "blank"),
        default="low-tide",
        help="which adventure to copy (default low-tide)",
    )
    play = commands.add_parser("play", help="play a project or the included adventure")
    play.add_argument(
        "project", nargs="?", help="project directory, low-tide or the-hollow"
    )
    play_options(play)
    preview = commands.add_parser("preview", help="preview a room and reload on edits")
    preview.add_argument("room", nargs="?", help="room ID (default starting room)")
    preview.add_argument(
        "--project", "-p", help="project directory (default current game)"
    )
    preview.add_argument("--asset", help="preview one of the built-in assets")
    preview.add_argument(
        "--fresh",
        action="store_true",
        help="ignore the walkthrough and start with an empty inventory",
    )
    preview.add_argument("--detail", "-d", choices=range(1, 6), type=int, default=3)
    preview.add_argument(
        "--watch",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="reload edited files (on by default)",
    )
    preview.add_argument(
        "--once", action="store_true", help="print one ANSI frame and exit"
    )
    preview.add_argument(
        "--size", type=size, default=(100, 32), help="frame size for --once, e.g. 80x24"
    )
    preview.add_argument(
        "--at", type=float, default=None, help="seconds into the discovery for --once"
    )
    commands.add_parser("assets", help="list available artwork and effects")
    validate = commands.add_parser(
        "check", aliases=["validate"], help="validate a game and run its walkthrough"
    )
    validate.add_argument("project", nargs="?", default=".")
    package = commands.add_parser("build", help="create a standalone .pyz player")
    package.add_argument("project", nargs="?", default=".")
    package.add_argument("-o", "--output", type=Path, help="default dist/GAME_ID.pyz")
    package.add_argument(
        "--force", action="store_true", help="replace an existing output"
    )
    return result


def preview(args):
    if args.asset:
        if args.room or args.project:
            raise ProjectError("Choose an asset or a project room.")
        project = asset_project(args.asset)
    else:
        project = load_project(resolve_project(args.project))
    game = Preview(
        project, detail=args.detail, start=room_id(project, args.room), fresh=args.fresh
    )
    if args.once:
        if args.at is not None and not 0 <= args.at <= 3600:
            raise ProjectError("--at must be between 0 and 3600 seconds")
        now = args.at if args.at is not None else game.room.reveal_time + 1
        lines, _ = screen(game, now, args.size, "", preview=True)
        print(backdrop(game.detail) + "\n".join(lines) + "\033[0m")
    else:
        if args.at is not None:
            raise ProjectError("Use --at with --once.")
        watcher = Watcher(project) if args.watch and project.root else None
        start(game, preview=True, watcher=watcher)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "new":
            root = new_project(args.directory, args.example)
            print(
                f"Created {root}\n  cd {shlex.quote(args.directory)}\n  hollow preview\n  hollow play"
            )
        elif args.command == "assets":
            for group, assets in GROUPS.items():
                print(f"{group:20} {'  '.join(assets)}")
        elif args.command == "preview":
            preview(args)
        elif args.command == "play":
            project = load_project(resolve_project(args.project))
            start(
                Adventure(project, detail=args.detail), text=args.text, load=args.load
            )
        else:
            project = load_project(resolve_project(args.project))
            steps = check(project)
            print(
                f"{project.title} passes. {len(project.rooms)} rooms, {len(project.objects)} objects, {steps} walkthrough steps."
            )
            if args.command == "build":
                destination = args.output or Path("dist") / (project.id + ".pyz")
                path = build(project, destination, force=args.force)
                print(f"Built {path}\n  python3 {shlex.quote(str(destination))}")
    except (ProjectError, OSError) as exc:
        print(f"hollow: {exc}", file=sys.stderr)
        return 1
    return 0
