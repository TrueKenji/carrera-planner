"""Command line: ``carrera-planner pieces.txt``."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from carrera_planner import __version__
from carrera_planner.course import Course
from carrera_planner.pieces import CATEGORY_NAMES, LOOP_RUN_OUT_MM, LOOP_RUN_UP_MM, Inventory, PieceListError, parse_piece_list
from carrera_planner.render import Section, to_overview_svg, to_svg, to_text
from carrera_planner.solver import Result, solve
from carrera_planner.variety import pick_different


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="carrera-planner",
        description="Find closed Carrera GO!!! courses that use as many of your track pieces as possible.",
    )
    parser.add_argument("pieces", type=Path, help="text file with your pieces, one kind per line, e.g. '10x 90 degree curve'")
    parser.add_argument("-o", "--output", type=Path, default=Path("courses"), help="folder for the results (default: ./courses)")
    parser.add_argument("-n", "--max", type=int, default=20, metavar="N",
                        help="save the N most different courses (default: %(default)s), but at least one for each "
                             "set of left-over pieces")  # fmt: skip
    parser.add_argument("--min-difference", type=float, default=10.0, metavar="P",
                        help="leave out courses that are like another one on more than 100 - P percent of the lap "
                             "(default: %(default)g, 0 keeps all)")  # fmt: skip
    parser.add_argument("--time-limit", type=float, default=30.0, metavar="S",
                        help="stop each search after this many seconds (default: %(default)g)")  # fmt: skip
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def _remove_old_results(folder: Path) -> None:
    """Remove files this tool saved earlier, so that plans for different piece lists never get mixed up."""
    for file in folder.glob("course-*"):
        if re.fullmatch(r"course-(\d+|with-[a-z-]+|overview)\.(svg|txt)", file.name):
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


def _why_not(category: str) -> str:
    if category == "O":
        return (
            f"The looping cannot be used: it needs {LOOP_RUN_UP_MM / 10:.0f} cm of straight directly before it and "
            f"{LOOP_RUN_OUT_MM / 10:.0f} cm directly after it, and no closed course with your pieces has that."
        )
    if category == "X":
        return "The crossing cannot be used: no closed course with your pieces drives it both ways."
    return f"The {CATEGORY_NAMES[category]} cannot be used: it does not fit into any closed course with your pieces."


def _missing_kinds(result: Result, have: Inventory) -> list[str]:
    """Explain why there is no course with every kind of piece. Empty if there is one."""
    if result.complete or any(course.inventory().categories == have.categories for course in result.courses):
        return []
    if not result.missing_proven:
        lines = ["PLEASE NOTE: no course with every kind of piece was found before the time limit. There may be one."]
        lines += [f"The {CATEGORY_NAMES[c]} is in none of the courses found so far." for c in result.uncovered]
    else:
        lines = ["PLEASE NOTE: no course can contain every kind of piece you have. All combinations were checked."]
        lines += [_why_not(c) for c in result.uncovered]
    if not result.covering and not result.uncovered:
        lines.append("Each kind is in at least one of the courses above, but never all in the same one.")
    return lines


def _save_all(result: Result, have: Inventory, folder: Path, limit: int, min_difference: float) -> str:
    """Save the most different courses and the overview as drawing and text. Returns the text."""
    folder.mkdir(parents=True, exist_ok=True)
    _remove_old_results(folder)
    groups: dict[str, list[Course]] = {}
    for course in result.courses:
        groups.setdefault(str(have.without(course.inventory())), []).append(course)

    best_of_each = [group[0] for group in groups.values()]
    shown = pick_different(result.courses, best_of_each, limit, min_difference)
    total, parts = len(result.courses), result.courses[0].parts
    lines = [
        f"{parts} of your {have.parts} parts can be used, in {'one course' if total == 1 else f'{total} different courses'}."
    ]
    if not result.all_checked:
        lines = [f"{parts} of your {have.parts} parts can be used. {total} courses were found, and there may be more."]
    if len(shown) < total:
        lines.append(f"Many of them are similar, so you see the {len(shown)} that differ most (see --max and --min-difference).")
    if not result.largest_proven and parts < have.parts:
        lines.append("There may be a course with more parts. A higher --time-limit may find it.")
    note = _missing_kinds(result, have)
    intro, sections = [*lines, *note], []
    number, digits = 0, len(str(len(shown)))
    for left_over, courses in groups.items():
        section = Section(f"Left over: {left_over}", [])
        sections.append(section)
        lines += ["", section.title]
        for course in courses:
            if course in shown:
                number += 1
                section.courses.append((f"course-{number:0{digits}}", course))
                lines.append(_save(course, have, folder, section.courses[-1][0]))

    if note:
        lines += ["", *note]
    extras = {CATEGORY_NAMES[category]: course for category, course in result.covering.items()}
    if result.complete:
        extras["every kind"] = result.complete
    for name, course in extras.items():
        left_over = have.without(course.inventory())
        title = name if result.complete else f"the {name}"
        file_name = f"course-with-{name.replace(' ', '-')}"
        section = Section(f"Largest course with {title}: {course.parts} parts, left over: {left_over}", [(file_name, course)])
        sections.append(section)
        lines += ["", section.title, _save(course, have, folder, file_name)]
    overview = "\n".join(lines) + "\n"
    (folder / "course-overview.svg").write_bytes(to_overview_svg(intro, sections).encode("utf-8"))
    (folder / "course-overview.txt").write_bytes(overview.encode("utf-8"))
    return overview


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
    result = solve(have, args.time_limit)
    if not result.courses:
        reason = "with these pieces" if result.largest_proven else "within the time limit"
        print(f"No closed course found {reason}.", file=sys.stderr)
        return 1
    print(_save_all(result, have, args.output, args.max, args.min_difference / 100))
    print(f"All courses at a glance: {args.output / 'course-overview.svg'}")
    print("Each course also has its own drawing (.svg) and build list (.txt) in the same folder.")
    return 0
