"""Command line: update, build, evaluate."""
import argparse
import sys
from pathlib import Path

from . import evaluate, history, site
from .update import run_update

ROOT = Path(__file__).resolve().parent.parent
BOARDS, DB, CACHE, SITE = ROOT / "boards.txt", ROOT / "data" / "history.sqlite", ROOT / "cache", ROOT / "site"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="remote_from_india", description="Can I apply from India?")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("update", help="fetch the boards, judge every posting, record history")
    build = commands.add_parser("build", help="write the static site to site/")
    build.add_argument("--base-url", default="", help="public address of the site, used in the RSS feed")
    commands.add_parser("evaluate", help="score the verdicts against a labels file").add_argument("labels", type=Path)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # posting text has curly quotes; Windows consoles do not

    if args.command == "update":
        counts = run_update(BOARDS, DB, CACHE)
        print(counts)
        if counts["failed_boards"]:
            print(f"WARNING: {counts['failed_boards']} of {counts['boards']} boards failed; their jobs are kept, and show as unclear after 7 days unseen")
        return 1 if counts["failed_boards"] == counts["boards"] else 0
    if args.command == "build":
        print(site.build(history.connect(DB), SITE, args.base_url))
        return 0
    return evaluate.report(history.connect(DB), args.labels)


if __name__ == "__main__":
    sys.exit(main())
