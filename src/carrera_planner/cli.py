"""Command line: ``carrera-planner pieces.txt``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from carrera_planner import __version__
from carrera_planner.course import Course
from carrera_planner.pieces import Inventory, PieceListError, parse_piece_list
from carrera_planner.render import to_svg, to_text
from carrera_planner.solver import Options, solve, solve_keeping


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
                        help="stop each search after this many seconds (default: %(default)g)")  # fmt: skip
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def _save(course: Course, have: Inventory, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.svg").write_bytes(to_svg(course).encode("utf-8"))
    (folder / f"{name}.txt").write_bytes(to_text(course, have).encode("utf-8"))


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
    options = Options(args.run_up, args.run_out, args.time_limit)
    result = solve(have, options)
    if not result.courses:
        reason = "within the time limit" if result.timed_out else "with these pieces"
        print(f"No closed course found {reason}.", file=sys.stderr)
        return 1

    best = result.courses[0]
    for i, course in enumerate(result.courses[: args.top], 1):
        _save(course, have, args.output, f"course-{i}")
    print(f"Found {len(result.courses)} different courses with {best.parts} of your {have.parts} parts.")
    if result.timed_out:
        print("The time limit stopped the search, so there may be better ones (see --time-limit).")
    print(f"\nBest course (course-1), in driving order:\n\n{to_text(best, have)}")

    left_over = have.without(best.inventory())
    for piece in ("looping", "crossing"):
        if getattr(left_over, piece):
            course = solve_keeping(piece, have, options)
            if course is None:
                print(f"No course with the {piece} found for these pieces.\n")
                continue
            _save(course, have, args.output, f"course-with-{piece}")
            print(f"Best course that keeps the {piece} (course-with-{piece}):\n\n{to_text(course, have)}")
    print(f"Saved as .svg and .txt in {args.output}")
    return 0
