"""Command line: `photo2character build | read | web | player | settings | doctor`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, spec


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="photo2character", description=__doc__.splitlines()[0].replace("Command line: ", ""))
    p.add_argument("--version", action="version", version=f"photo2character {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def source(name: str, text: str):
        s = sub.add_parser(name, help=text)
        s.add_argument("source", type=Path, metavar="photo", help="a photo of one person, or a recipe.json")
        s.add_argument("--set", action="append", default=[], metavar="SETTING=VALUE", dest="changes",
                       help="change something the photo was read as, e.g. hair.length=long (see `settings`)")
        return s

    b = source("build", "photo to character.glb")
    b.add_argument("-o", "--out", type=Path, help="folder for the results (default: out/<photo>)")
    r = source("read", "photo to recipe, without building")
    r.add_argument("-o", "--out", type=Path, help="write the recipe to this file")
    w = sub.add_parser("web", help="the same in the browser: photo, editor, motions, speech")
    w.add_argument("-o", "--out", type=Path, default=Path("out"), help="folder for the results (default: out)")
    w.add_argument("--port", type=int, default=8017)
    w.add_argument("--no-browser", action="store_true", help="only print the address")
    c = sub.add_parser("player", help="copy the JavaScript player into your web project")
    c.add_argument("folder", type=Path)
    sub.add_parser("settings", help="list every setting of a recipe and its values")
    sub.add_parser("doctor", help="check that this machine can build characters")
    return p


def settings() -> str:
    def values(path: str) -> str:
        if path in spec.CHOICES:
            return " | ".join(spec.CHOICES[path])
        default = spec.get(spec.DEFAULT, path)
        return "0 .. 1" if isinstance(default, float) else "text" if path == "name" else "#rrggbb"

    return "\n".join(f"{path:18} {values(path)}" for path in spec.leaves())


def say(text: str) -> None:
    print(f"photo2character: {text}", file=sys.stderr, flush=True)


def run(args: argparse.Namespace) -> int:
    from . import build

    if args.command == "settings":
        print(settings())
    elif args.command == "doctor":
        from . import doctor

        return doctor.report()
    elif args.command == "player":
        print("\n".join(map(str, build.give_player(args.folder))))
    elif args.command == "web":
        from . import web

        web.run(args.out, args.port, not args.no_browser)
    else:
        recipe, notes = build.understand(args.source, args.changes)
        for note in notes:
            say(note)
        if args.command == "build":
            name = args.source.stem if args.source.stem != "recipe" else args.source.resolve().parent.name
            say("building in Blender, about 20 seconds")
            print(build.build(recipe, args.out or Path("out") / name))
        elif args.out:
            spec.save(recipe, args.out)
            print(args.out)
        else:
            print(json.dumps(recipe, indent=2, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except (ValueError, OSError, RuntimeError) as error:
        say(str(error))
        return 1
