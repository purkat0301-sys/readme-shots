from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .runner import Shot, ShotError, build_svg, check_shot, load_config, write_shot

DEFAULT_CONFIG = "readme-shots.json"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="readme-shots", description="Real command output as an SVG screenshot, with a drift check for CI.")
    p.add_argument("--version", action="version", version=f"readme-shots {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run one command and write its output as an SVG", usage="readme-shots run -o OUT.svg [options] -- COMMAND [ARGS...]")
    r.add_argument("-o", "--output", required=True)
    r.add_argument("--title", default="")
    r.add_argument("--cols", type=int, default=100)
    r.add_argument("--max-lines", type=int, default=40)
    r.add_argument("--theme", choices=["dark", "light"], default="dark")
    r.add_argument("--no-color", action="store_true", help="do not ask the command for colour output")
    r.add_argument("--expect-exit", type=int, default=0)
    r.add_argument("--cwd", default=".")
    r.add_argument("--show", default="", help="text shown after the prompt (default: the command)")
    r.add_argument("command", nargs=argparse.REMAINDER)

    s = sub.add_parser("render", help="draw text you already have (stdin or --file)")
    s.add_argument("-o", "--output", required=True)
    s.add_argument("--show", required=True, help="the command to show after the prompt")
    s.add_argument("--file", help="read the text from a file instead of stdin")
    s.add_argument("--title", default="")
    s.add_argument("--cols", type=int, default=100)
    s.add_argument("--max-lines", type=int, default=40)
    s.add_argument("--theme", choices=["dark", "light"], default="dark")

    for name, hlp in (("build", "re-run every shot in the config and rewrite the SVGs"),
                      ("check", "fail if any SVG no longer matches what its command prints")):
        c = sub.add_parser(name, help=hlp)
        c.add_argument("config", nargs="?", default=DEFAULT_CONFIG)
        if name == "check":
            c.add_argument("--diff", action="store_true", help="print a text diff for every screenshot whose output changed")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "run":
            cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
            if not cmd:
                print("error: give a command after --", file=sys.stderr)
                return 2
            shot = Shot(output=args.output, command=cmd, show=args.show, cwd=args.cwd, title=args.title, cols=args.cols,
                        max_lines=args.max_lines, theme=args.theme, color=not args.no_color, expect_exit=args.expect_exit)
            out = write_shot(shot, Path.cwd())
            print(f"wrote {out}")
            return 0
        if args.cmd == "render":
            text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
            shot = Shot(output=args.output, command=args.show, show=args.show, title=args.title, cols=args.cols,
                        max_lines=args.max_lines, theme=args.theme)
            svg, _ = build_svg(shot, Path.cwd(), text=text)
            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output).write_text(svg, encoding="utf-8")
            print(f"wrote {args.output}")
            return 0
        config = Path(args.config)
        shots = load_config(config)
        base = config.resolve().parent
        if args.cmd == "build":
            for shot in shots:
                print(f"wrote {write_shot(shot, base).relative_to(base)}")
            return 0
        bad = 0
        for shot in shots:
            status, detail = check_shot(shot, base, diff=args.diff)
            if status == "ok":
                print(f"ok     {shot.output}")
            else:
                bad += 1
                print(f"{status.upper():<6} {detail}")
        if bad:
            print(f"{bad} of {len(shots)} screenshot(s) out of date. Run: readme-shots build {args.config}")
            return 1
        return 0
    except ShotError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
