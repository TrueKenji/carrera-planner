"""Draw a course as a standalone SVG and describe it as a build list."""

from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass
from html import escape

from carrera_planner.course import CROSSING, DIRECTIONS, LENGTH, Course, Point, Step, advance, ahead, step_cells
from carrera_planner.pieces import CURVE_RADIUS, STRAIGHTS, UNIT_MM, Inventory

COLOR = {"C": "#4f86b8", "X": "#2b2d33", "O": "#2f8f5b", **{k: s.color for k, s in STRAIGHTS.items()}}
NAME = {
    "C": "90° curve",
    "X": "Crossing, 342 x 114 mm",
    "O": "Looping, both lanes",
    **{k: f"{s.name.capitalize()}, {s.length * UNIT_MM} mm" for k, s in STRAIGHTS.items()},
}
EDGE, SLOT = 56, 28  # distance from the middle of the track in mm


def _at(p: Point, d: int, left: float) -> str:
    """SVG coordinates of a point beside the middle of the track (SVG's y axis points down)."""
    lx, ly = DIRECTIONS[(d + 1) % 4]
    return f"{p[0] * UNIT_MM + lx * left:g} {-(p[1] * UNIT_MM + ly * left):g}"


def _line(p: Point, d: int, step: Step, left: float, back: bool = False) -> str:
    """Line or arc parallel to the middle of the track, up to its far (or near) end."""
    q, nd = advance(p, d, step)
    target = _at(p, d, left) if back else _at(q, nd, left)
    if step[0] != "C":
        return f"L{target}"
    radius = CURVE_RADIUS * UNIT_MM - step[1] * left
    sweep = int((step[1] < 0) != back)
    return f"A{radius:g} {radius:g} 0 0 {sweep} {target}"


def _piece(p: Point, d: int, step: Step, color: str) -> str:
    q, nd = advance(p, d, step)
    body = f"M{_at(p, d, -EDGE)}{_line(p, d, step, -EDGE)}L{_at(q, nd, EDGE)}{_line(p, d, step, EDGE, back=True)}Z"
    slots = "".join(f"M{_at(p, d, o)}{_line(p, d, step, o)}" for o in (-SLOT, SLOT))
    return (
        f'<path d="{body}" fill="{color}" stroke="#fff" stroke-width="4"/>'
        f'<path d="{slots}" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="4"/>\n'
    )


def _local(p: Point, d: int, content: str, mirror: bool = False) -> str:
    """Place something drawn as if the track started at 0,0 and headed right."""
    flip = " scale(1 -1)" if mirror else ""
    return f'<g transform="translate({_at(p, d, 0)}) rotate({-90 * d}){flip}">{content}</g>\n'


def _ring() -> str:
    """The looping from above: up ahead of the joint, back over the top, down one track to the left."""
    out, turns = [], 48
    for lane in (-SLOT, SLOT):
        points = [
            (171 * math.sin(a), lane - 114 * a / (2 * math.pi)) for a in (2 * math.pi * i / turns for i in range(turns + 1))
        ]
        quarter = turns // 4
        for part, color in (
            (points[: quarter + 1], "#1f6b43"),
            (points[3 * quarter :], "#1f6b43"),
            (points[quarter : 3 * quarter + 1], COLOR["O"]),
        ):
            outline = [(x, y - 26) for x, y in part] + [(x, y + 26) for x, y in reversed(part)]
            d = "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in outline) + "Z"
            out.append(f'<path d="{d}" fill="{color}" fill-opacity=".9" stroke="#fff" stroke-width="3"/>')
    return "".join(out)


def _label_position(p: Point, d: int, step: Step) -> tuple[float, float]:
    kind, turn = step
    (dx, dy), (x, y) = DIRECTIONS[d], p
    along, left = LENGTH.get(kind, 0) / 2, 0.0
    if kind == "C":
        along = CURVE_RADIUS * math.sin(math.pi / 4)
        left = turn * CURVE_RADIUS * (1 - math.cos(math.pi / 4))
    elif kind == "O":
        left = turn
    elif kind == "XL":
        along = 5
    elif kind == "XS":
        left = -2
    return (x + along * dx - left * dy) * UNIT_MM, -(y + along * dy + left * dx) * UNIT_MM


def _arrow_index(course: Course) -> int:
    """Step that gets the driving direction arrow: start of the run-up to the looping, else of the longest straight."""
    kinds = [kind for kind, _ in course.steps]
    if "O" in kinds:
        i = kinds.index("O")
    else:
        i = max(range(len(kinds)), key=lambda i: LENGTH[kinds[i]] if kinds[i] in STRAIGHTS else 0)
    for _ in kinds:
        if kinds[i - 1] not in STRAIGHTS:
            break
        i -= 1
    return i % len(kinds)


def _drawing(course: Course) -> str:
    """The numbered track itself, without sizes and legend."""
    tracks, rings, labels = [], [], []
    for number, step, p, d in course.placed:
        kind = step[0]
        if kind == "O":
            rings.append(_local(p, d, _ring(), mirror=step[1] < 0))
        elif kind in CROSSING:
            other = "XS" if kind == "XL" else "XL"
            side = (d + 1) % 4
            start = ahead(ahead(p, d, CROSSING[kind] // 2), side, -CROSSING[other] // 2)
            tracks += [_piece(p, d, step, COLOR["X"]), _piece(start, side, (other, 0), COLOR["X"])]
        else:
            tracks.append(_piece(p, d, step, COLOR[kind]))
        x, y = _label_position(p, d, step)
        labels.append(
            f'<circle cx="{x:.0f}" cy="{y:.0f}" r="25" fill="#fff"/>'
            f'<text x="{x:.0f}" y="{y + 11:.0f}" text-anchor="middle" font-size="31" font-weight="700">{number}</text>\n'
        )
    _, p, d = list(course.walk())[_arrow_index(course)]
    arrow = _local(p, d, '<path d="M8-16L28 0L8 16Z" fill="#fff"/>')
    return "".join([*tracks, *rings, arrow, *labels])


def _document(box: tuple[int, int, int, int], title: str, content: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(map(str, box))}" '
        'font-family="Segoe UI, Arial, sans-serif" fill="#222">\n'
        f"<title>{escape(title)}</title>\n"
        f'<rect x="{box[0]}" y="{box[1]}" width="{box[2]}" height="{box[3]}" fill="#fff"/>\n{content}</svg>\n'
    )


def to_svg(course: Course) -> str:
    x0, y0 = _top_left(course)
    width, depth = course.size_mm
    x1, y1 = x0 + width, y0 + depth
    below = y1 + (60 if course.looping_run else 0)
    sizes = (
        f'<path d="M{x0} {below + 50}H{x1}M{x0} {below + 35}v30M{x1} {below + 35}v30'
        f'M{x1 + 50} {y0}V{y1}M{x1 + 35} {y0}h30M{x1 + 35} {y1}h30" stroke="#777" stroke-width="3"/>'
        f'<text x="{(x0 + x1) // 2}" y="{below + 100}" text-anchor="middle" font-size="34">{width / 10:.0f} cm</text>'
        f'<text x="{x1 + 72}" y="{(y0 + y1) // 2}" font-size="34">{depth / 10:.0f} cm</text>\n'
    )
    legend = []
    for i, (kind, count) in enumerate(_part_counts(course)):
        x, y = x0 + i % 2 * 600, below + 145 + i // 2 * 55
        legend.append(
            f'<rect x="{x}" y="{y}" width="36" height="36" fill="{COLOR[kind]}"/>'
            f'<text x="{x + 52}" y="{y + 29}" font-size="30">{count} x {NAME[kind]}</text>\n'
        )
    box = (x0 - 60, y0 - 60, max(width, 1140) + 270, below - y0 + 230 + 55 * ((len(legend) + 1) // 2))
    return _document(box, f"Carrera GO!!! course with {course.parts} parts", _drawing(course) + sizes + "".join(legend))


@dataclass
class Section:
    """A group of courses in the overview, each with the name of its file."""

    title: str
    courses: list[tuple[str, Course]]


def to_overview_svg(intro: list[str], sections: list[Section]) -> str:
    """All courses in one drawing, at the same scale. A click on a course opens its own drawing."""
    courses = [course for section in sections for _, course in section.courses]
    gap, caption = 150, 180
    cell_width = max(700, *(course.size_mm[0] for course in courses)) + gap
    cell_height = max(course.size_mm[1] for course in courses) + gap + caption
    columns = min(max(len(s.courses) for s in sections), max(2, math.ceil(math.sqrt(len(courses)))))
    width = max(columns * cell_width, 1800)
    out, y = [], 0

    def text(line: str, size: int, weight: int = 400) -> None:
        nonlocal y
        for part in textwrap.wrap(line, int(width / size / 0.55)):
            y += int(size * 1.4)
            out.append(f'<text x="0" y="{y}" font-size="{size}" font-weight="{weight}">{escape(part)}</text>\n')

    for i, line in enumerate(intro):
        text(line, 60 if i == 0 else 50, 700 if i == 0 else 400)
    for section in sections:
        y += 80
        text(section.title, 52, 700)
        y += 80
        for i, (name, course) in enumerate(section.courses):
            x, top = i % columns * cell_width, y + i // columns * cell_height
            x0, y0 = _top_left(course)
            size, middle = course.size_mm, x + (cell_width - gap) // 2
            details = (
                f"{size[0] / 10:.0f} x {size[1] / 10:.0f} cm, longest straight {course.longest_straight_mm / 10:.0f} cm",
                "both lanes equally long" if course.lane_balance == 0 else "outer lane longer",
            )
            bottom = top + cell_height - gap - caption + 100
            out.append(
                f'<a href="{name}.svg">\n'
                f'<g transform="translate({middle - size[0] // 2 - x0} {top - y0})">\n{_drawing(course)}</g>\n'
                f'<text x="{middle}" y="{bottom}" text-anchor="middle" font-size="52" font-weight="700">{name}</text>\n'
                + "".join(
                    f'<text x="{middle}" y="{bottom + 50 * n}" text-anchor="middle" font-size="42">{line}</text>\n'
                    for n, line in enumerate(details, 1)
                )
                + "</a>\n"
            )
        y += -(-len(section.courses) // columns) * cell_height
    y += 40
    for i, kind in enumerate(k for k in COLOR if any(k == used for c in courses for used, _ in _part_counts(c))):
        x, line = i % 3 * 600, y + i // 3 * 60
        out.append(
            f'<rect x="{x}" y="{line}" width="36" height="36" fill="{COLOR[kind]}"/>'
            f'<text x="{x + 52}" y="{line + 29}" font-size="32">{NAME[kind]}</text>\n'
        )
    return _document((-80, -40, width + 160, y + 240), "Carrera GO!!! courses", "".join(out))


def _top_left(course: Course) -> tuple[int, int]:
    cells = [c for _, step, p, d in course.placed if step[0] != "O" for c in step_cells(p, d, step)]
    return min(x for x, _ in cells) * UNIT_MM, -(max(y for _, y in cells) + 1) * UNIT_MM


def _part_counts(course: Course) -> list[tuple[str, int]]:
    have = course.inventory()
    counts = [("O", int(have.looping)), ("C", have.curves), ("X", int(have.crossing)), *have.straights.items()]
    return [(kind, n) for kind, n in counts if n]


def to_text(course: Course, have: Inventory) -> str:
    """Build list in driving order. Plain ASCII, so it prints on every console."""
    width, depth = course.size_mm
    lines = [
        f"{course.parts} parts, {width / 10:.0f} x {depth / 10:.0f} cm, "
        f"lap about {course.lap_mm / 1000:.1f} m, longest straight {course.longest_straight_mm / 10:.0f} cm",
        f"left over: {have.without(course.inventory())}",
        "both lanes are equally long" if course.lane_balance == 0 else "the outer lane is longer: swap lanes between races",
    ]
    if course.looping_run:
        before, after = course.looping_run
        lines.append(f"looping: {before / 10:.0f} cm straight before it, {after / 10:.0f} cm after it")
    lines.append("")
    numbers = {(p, d): number for number, _, p, d in course.placed}
    crossing_number = next((n for n, (kind, _), _, _ in course.placed if kind in CROSSING), None)
    for (kind, turn), p, d in course.walk():
        side = {1: "left", -1: "right", 0: ""}[turn]
        if kind == "C":
            text = f"curve {side}"
        elif kind == "O":
            text = f"looping, track continues one track width to the {side}"
        elif kind in CROSSING:
            text = f"crossing, along its {'long' if kind == 'XL' else 'short'} side"
        else:
            text = f"{STRAIGHTS[kind].name} ({STRAIGHTS[kind].length * UNIT_MM} mm)"
        number = numbers.get((p, d))
        if number is None:
            number, text = crossing_number, text + " (second pass)"
        lines.append(f"{number:>3}  {text}")
    return "\n".join(lines) + "\n"
