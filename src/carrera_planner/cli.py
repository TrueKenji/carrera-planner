"""Command line: ``carrera-planner pieces.txt``."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from carrera_planner import __version__
from carrera_planner.course import Course
from carrera_planner.pieces import CATEGORY_NAMES, Inventory, PieceListError, parse_piece_list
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
    parser.add_argument("-n", "--max", type=int, default=100, metavar="N",
                        help="save at most N courses for each set of left-over pieces (default: %(default)s)")  # fmt: skip
    parser.add_argument("--run-up", type=int, default=defaults.run_up_mm, metavar="MM",
                        help="straight needed before the looping (default: %(default)s)")  # fmt: skip
    parser.add_argument("--run-out", type=int, default=defaults.run_out_mm, metavar="MM",
                        help="straight needed after the looping (default: %(default)s)")  # fmt: skip
    parser.add_argument("--time-limit", type=float, default=defaults.time_limit, metavar="S",
                        help="stop each search after this many seconds (default: %(default)g)")  # fmt: skip
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def _remove_old_results(folder: Path) -> None:
    """Remove files this tool saved earlier, so that plans for different piece lists never get mixed up."""
    for file in folder.glob("course-*"):
        if re.fullmatch(r"course-(\d+|with-[a-z-]+)\.(svg|txt)", file.name):
            file.unlink()


def _save(course: Course, have: Inventory, folder: Path, name: str) -> str:
    """Save drawing and build list, return a line for the overview."""
    (folder / f"{name}.svg").write_bytes(to_svg(course).encode("utf-8"))
    (folder / f"{name}.txt").write_bytes(to_text(course, have).encode("utf-8"))
    width, depth = course.size_mm
    lanes = "equal lanes" if course.lane_balance == 0 else "outer lane longer"
    return (
        f"  {name}: {width / 10:.0f} x {depth / 10:.0f} cm, lap {course.lap_mm / 1000:.1f} m, "
        f"longest straight {course.longest_straight_mm / 10:.0f} cm, {lanes}"
    )


def _report(result: Result, have: Inventory, folder: Path, limit: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    _remove_old_results(folder)
    groups: dict[str, list[Course]] = {}
    for course in result.courses:
        groups.setdefault(str(have.without(course.inventory())), []).append(course)

    print(f"{result.courses[0].parts} of your {have.parts} parts can be used, in {len(result.courses)} different courses.")
    if result.timed_out:
        print("The time limit stopped the search, so there may be more or better ones (see --time-limit).")
    number, digits = 0, len(str(sum(min(len(g), limit) for g in groups.values())))
    for left_over, courses in groups.items():
        print(f"\nLeft over: {left_over}")
        for course in courses[:limit]:
            number += 1
            print(_save(course, have, folder, f"course-{number:0{digits}}"))
        if len(courses) > limit:
            print(f"  ... and {len(courses) - limit} more that were not saved (see --max)")

    def extra(title: str, course: Course, name: str) -> None:
        print(f"\n{title}: {course.parts} parts, left over: {have.without(course.inventory())}")
        print(_save(course, have, folder, name))

    if result.complete:
        extra("Largest course with every kind of piece", result.complete, "course-with-every-kind")
    elif all(course.inventory().categories != have.categories for course in result.courses):
        print("\nNo course with every kind of piece was found.")
    for category, course in result.covering.items():
        name = CATEGORY_NAMES[category]
        extra(f"Largest course with the {name}", course, f"course-with-{name.replace(' ', '-')}")
    for category in result.uncovered:
        print(f"\nNo course found with the {CATEGORY_NAMES[category]}.")
    print(f"\nDrawings (.svg) and build lists (.txt) are in {folder}")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # never fail on consoles that cannot show a folder name
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if args.max < 1:
        parser.error("--max must be at least 1")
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
    _report(result, have, args.output, args.max)
    return 0
