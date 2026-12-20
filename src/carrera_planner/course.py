"""A course: a sequence of driven pieces, where they end up on the floor, and whether it is valid.

A step is ``(kind, turn)``. Kinds: the keys of STRAIGHTS, ``C`` (curve), ``XL`` / ``XS`` (crossing
driven along its long / short way) and ``O`` (looping). ``turn`` is +1 for left, -1 for right, 0 for
neither. Positions are in units of UNIT_MM, headings are 0 = east, 1 = north, 2 = west, 3 = south.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter
from collections.abc import Iterator
from functools import cached_property, lru_cache

from carrera_planner.pieces import (
    CROSSING_LONG,
    CROSSING_SHORT,
    CURVE_RADIUS,
    LOOP_DRIVEN_MM,
    LOOP_REACH,
    LOOP_RUN_OUT_MM,
    LOOP_RUN_UP_MM,
    LOOP_SUPPORT,
    STRAIGHTS,
    TRACK_WIDTH,
    UNIT_MM,
    Inventory,
)

Point = tuple[int, int]
Step = tuple[str, int]
Cells = frozenset[Point]

DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))
CROSSING = {"XL": CROSSING_LONG, "XS": CROSSING_SHORT}
LENGTH = {**{k: s.length for k, s in STRAIGHTS.items()}, **CROSSING}


def ahead(p: Point, d: int, n: int) -> Point:
    return p[0] + n * DIRECTIONS[d][0], p[1] + n * DIRECTIONS[d][1]


def advance(p: Point, d: int, step: Step) -> tuple[Point, int]:
    """Position and heading after driving one step."""
    kind, turn = step
    if kind == "C":
        new = (d + turn) % 4
        return ahead(ahead(p, d, CURVE_RADIUS), new, CURVE_RADIUS), new
    if kind == "O":
        return ahead(p, (d + turn) % 4, TRACK_WIDTH), d
    return ahead(p, d, LENGTH[kind]), d


# --- squares of the floor grid covered by each piece -------------------------------------------


@lru_cache(None)
def straight_cells(p: Point, d: int, n: int) -> Cells:
    (dx, dy), (x, y) = DIRECTIONS[d], p
    return frozenset(
        (math.floor(x + dx * (i + 0.5) - dy * side), math.floor(y + dy * (i + 0.5) + dx * side))
        for i in range(n)
        for side in (-0.5, 0.5)
    )


def _left_curve_from_origin() -> set[Point]:
    inner, outer, fine = CURVE_RADIUS - 1, CURVE_RADIUS + 1, 20
    cells = set()
    for cx, cy in itertools.product(range(outer), range(-1, CURVE_RADIUS)):
        for i, j in itertools.product(range(fine), repeat=2):
            x, y = cx + (i + 0.5) / fine, cy + (j + 0.5) / fine
            if y < CURVE_RADIUS and inner < math.hypot(x, y - CURVE_RADIUS) < outer:
                cells.add((cx, cy))
                break
    return cells


_CURVE = _left_curve_from_origin()


@lru_cache(None)
def curve_cells(p: Point, d: int, turn: int) -> Cells:
    dx, dy = DIRECTIONS[d]
    cells = set()
    for cx, cy in _CURVE:
        u, v = cx + 0.5, (cy + 0.5) * turn
        cells.add((math.floor(p[0] + u * dx - v * dy), math.floor(p[1] + u * dy + v * dx)))
    return frozenset(cells)


@lru_cache(None)
def crossing_cells(p: Point, d: int, kind: str) -> Cells:
    """The whole crossing, including the strand that is not being driven."""
    here, other = CROSSING[kind], CROSSING_LONG + CROSSING_SHORT - CROSSING[kind]
    side = (d + 1) % 4
    start = ahead(ahead(p, d, here // 2), side, -other // 2)
    return straight_cells(p, d, here) | straight_cells(start, side, other)


@lru_cache(None)
def looping_cells(p: Point, d: int, turn: int) -> Cells:
    """Where ring and supports are near the floor: ahead of the entry and behind the exit."""
    reach = LOOP_REACH + LOOP_SUPPORT
    exit_joint, _ = advance(p, d, ("O", turn))
    return straight_cells(p, d, reach) | straight_cells(exit_joint, (d + 2) % 4, reach)


def step_cells(p: Point, d: int, step: Step) -> Cells:
    kind, turn = step
    if kind == "C":
        return curve_cells(p, d, turn)
    if kind == "O":
        return looping_cells(p, d, turn)
    if kind in CROSSING:
        return crossing_cells(p, d, kind)
    return straight_cells(p, d, LENGTH[kind])


# --- the course itself -------------------------------------------------------------------------


class Course:
    def __init__(self, steps: tuple[Step, ...]):
        self.steps = tuple(steps)

    @classmethod
    def from_text(cls, text: str) -> Course:
        """Build from shorthand, e.g. ``XL L L L S114 XS R``; ``O`` is a looping with exit to the left."""
        short = {"L": ("C", 1), "R": ("C", -1), "O": ("O", 1), "O>": ("O", -1)}
        return cls(tuple(short.get(t, (t, 0)) for t in text.split()))

    def __str__(self) -> str:
        short = {("C", 1): "L", ("C", -1): "R", ("O", 1): "O", ("O", -1): "O>"}
        return " ".join(short.get(s, s[0]) for s in self.steps)

    def walk(self) -> Iterator[tuple[Step, Point, int]]:
        """Each step with the position and heading where it starts."""
        p, d = (0, 0), 0
        for step in self.steps:
            yield step, p, d
            p, d = advance(p, d, step)

    @cached_property
    def placed(self) -> list[tuple[int, Step, Point, int]]:
        """Like walk(), but each physical part once, with its number in driving order."""
        parts, seen_crossing = [], False
        for step, p, d in self.walk():
            if step[0] in CROSSING:
                if seen_crossing:
                    continue
                seen_crossing = True
            parts.append((len(parts) + 1, step, p, d))
        return parts

    @property
    def parts(self) -> int:
        return len(self.placed)

    @property
    def crossing_passes(self) -> int:
        return sum(kind in CROSSING for kind, _ in self.steps)

    @property
    def lane_balance(self) -> int:
        """Left minus right curves. 0 means both lanes are equally long."""
        return sum(turn for kind, turn in self.steps if kind == "C")

    @cached_property
    def size_mm(self) -> tuple[int, int]:
        cells = set()
        for _, step, p, d in self.placed:
            if step[0] != "O":
                cells |= step_cells(p, d, step)
        xs, ys = [x for x, _ in cells], [y for _, y in cells]
        return (max(xs) - min(xs) + 1) * UNIT_MM, (max(ys) - min(ys) + 1) * UNIT_MM

    @property
    def lap_mm(self) -> float:
        """Lap length along the middle of the track, including the ring."""
        units = sum(math.pi / 2 * CURVE_RADIUS if k == "C" else LENGTH.get(k, 0) for k, _ in self.steps)
        return units * UNIT_MM + LOOP_DRIVEN_MM * sum(k == "O" for k, _ in self.steps)

    def straight_beside(self, index: int, direction: int) -> int:
        """Plain straight in mm directly before (-1) or after (+1) a step."""
        total, n = 0, len(self.steps)
        for offset in range(1, n):
            kind = self.steps[(index + direction * offset) % n][0]
            if kind not in STRAIGHTS:
                break
            total += LENGTH[kind]
        return total * UNIT_MM

    @property
    def looping_run(self) -> tuple[int, int] | None:
        """Straight before and after the looping in mm."""
        for i, (kind, _) in enumerate(self.steps):
            if kind == "O":
                return self.straight_beside(i, -1), self.straight_beside(i, 1)
        return None

    @cached_property
    def longest_straight_mm(self) -> int:
        return max(
            (LENGTH[k] * UNIT_MM + self.straight_beside(i, 1) for i, (k, _) in enumerate(self.steps) if k in STRAIGHTS),
            default=0,
        )

    def inventory(self) -> Inventory:
        count = Counter(step[0] for _, step, _, _ in self.placed)
        return Inventory(
            curves=count["C"],
            straights={k: count[k] for k in STRAIGHTS if count[k]},
            crossing=self.crossing_passes > 0,
            looping=count["O"] > 0,
        )

    def problems(self) -> list[str]:
        """Independent check of a finished course. Empty list = it can be built."""
        found = []
        p, d = (0, 0), 0
        for step in self.steps:
            p, d = advance(p, d, step)
        if (p, d) != ((0, 0), 0):
            found.append("the course does not close")
        crossings = {crossing_cells(p, d, step[0]) for step, p, d in self.walk() if step[0] in CROSSING}
        if len(crossings) > 1:
            found.append("the crossing is used in two different places")
        if sorted(k for k, _ in self.steps if k in CROSSING) not in ([], ["XL", "XS"]):
            found.append("the crossing is not driven exactly once each way")
        if self.looping_run and (self.looping_run[0] < LOOP_RUN_UP_MM or self.looping_run[1] < LOOP_RUN_OUT_MM):
            found.append("not enough straight before or after the looping")
        covered: Counter[Point] = Counter()
        for _, step, p, d in self.placed:
            covered.update(step_cells(p, d, step))
        if covered and max(covered.values()) > 1:
            found.append("pieces overlap")
        return found

    def canonical(self) -> tuple[Step, ...]:
        """The same for all trivial variants of a course.

        These are rotations, mirror images, the other driving direction, and the order of straights that
        directly follow each other.
        """
        mirrored = tuple((k, -t) for k, t in self.steps)
        variants = []
        for steps in (self.steps, mirrored):
            # Driven backwards, left curves become right ones; a looping still exits to the same side.
            backwards = tuple((k, -t if k == "C" else t) for k, t in reversed(steps))
            for s in map(_sort_straight_runs, (steps, backwards)):
                variants += [s[i:] + s[:i] for i in range(len(s))]
        return min(variants)


def _sort_straight_runs(steps: tuple[Step, ...]) -> tuple[Step, ...]:
    start = next((i for i, (kind, _) in enumerate(steps) if kind not in STRAIGHTS), 0)  # not inside a run
    runs = itertools.groupby(steps[start:] + steps[:start], key=lambda step: step[0] in STRAIGHTS)
    return tuple(step for straight, run in runs for step in (sorted(run) if straight else run))
