"""Command line: ``carrera-planner pieces.txt``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from carrera_planner import __version__
from carrera_planner.pieces import Inventory, PieceListError, parse_piece_list
from carrera_planner.render import to_svg, to_text
from carrera_planner.solver import Options, Result, solve


def _parser() -> argparse.ArgumentParser:
    defaults = Options()
    parser = argparse.ArgumentParser(
        prog="carrera-planner",
        description="Find closed Carrera GO!!! courses that use as many of your track pieces as possible.",
    )
    parser.add_argument("pieces", type=Path, help="text file with your pieces, one kind per line, e.g. '10x 90 degree curve'")
    parser.add_argument("-o", "--output", type=Path, default=Path("courses"), help="folder for the results (default: ./courses)")
    parser.add_argument("-n", "--top", type=int, default=3, help="number of courses to save (default: 3)")
    parser.add_argument("--run-up", type=int, default=defaults.run_up_mm, metavar="MM",
                        help="straight needed before the looping (default: %(default)s)")  # fmt: skip
    parser.add_argument("--run-out", type=int, default=defaults.run_out_mm, metavar="MM",
                        help="straight needed after the looping (default: %(default)s)")  # fmt: skip
    parser.add_argument("--time-limit", type=float, default=defaults.time_limit, metavar="S",
                        help="stop searching after this many seconds (default: %(default)g)")  # fmt: skip
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def _save(result: Result, folder: Path, top: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for i, course in enumerate(result.courses[:top], 1):
        (folder / f"course-{i}.svg").write_bytes(to_svg(course).encode("utf-8"))
        (folder / f"course-{i}.txt").write_bytes(to_text(course).encode("utf-8"))


def _summary(have: Inventory, result: Result, saved: int, folder: Path) -> str:
    best = result.courses[0]
    lines = [f"Found {len(result.courses)} different courses with {best.parts} of your {have.parts} parts."]
    if result.timed_out:
        lines.append("The time limit stopped the search, so there may be better ones (see --time-limit).")
    if have.looping and not best.looping_run:
        lines.append("The looping is left out: it did not fit with enough straight around it (see --run-up, --run-out).")
    if have.crossing and not best.crossing_passes:
        lines.append("The crossing is left out: there is no course with this many parts that drives it both ways.")
    lines += ["", "Best course, in driving order:", "", to_text(best)]
    lines.append(f"Saved {saved} course(s) as .svg and .txt in {folder}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # never fail on consoles that cannot show a folder name
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if args.top < 1:
        parser.error("--top must be at least 1")
    try:
        have = parse_piece_list(args.pieces.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, PieceListError) as error:
        print(f"error: {args.pieces}: {error}", file=sys.stderr)
        return 2
    result = solve(have, Options(args.run_up, args.run_out, args.time_limit))
    if not result.courses:
        reason = "within the time limit" if result.timed_out else "with these pieces"
        print(f"No closed course found {reason}.", file=sys.stderr)
        return 1
    _save(result, args.output, args.top)
    print(_summary(have, result, min(args.top, len(result.courses)), args.output))
    return 0
