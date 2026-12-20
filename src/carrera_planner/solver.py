"""Search for closed courses that use as many pieces as possible.

What ``solve`` returns, for an inventory of n pieces:

1. All courses with k pieces, where k <= n is the largest number that works. They may leave out different
   pieces. Trivial variants of a course (see Course.canonical) count once.
2. If none of them contains every category of piece: the largest course that does, with m < k pieces.
3. If no such course exists at all: for each category missing in 1, the largest course that contains it.

A crossing is always driven both ways or left out.
"""

from __future__ import annotations

import itertools
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache

from carrera_planner.course import (
    CROSSING,
    LENGTH,
    Course,
    Point,
    Step,
    advance,
    ahead,
    crossing_cells,
    curve_cells,
    looping_cells,
    straight_cells,
)
from carrera_planner.pieces import CROSSING_LONG, CROSSING_SHORT, CURVE_RADIUS, STRAIGHTS, UNIT_MM, Inventory

KEYS = tuple(STRAIGHTS)
OTHER_WAY = {"XL": "XS", "XS": "XL"}
UNPLACED, HALF_DRIVEN, FINISHED = range(3)  # what is still to be done with the crossing


@dataclass(frozen=True)
class Options:
    run_up_mm: int = 342  # plain straight wanted before the looping
    run_out_mm: int = 0  # ... and after it; by default more is preferred (see ranking), but not required
    time_limit: float = 60.0  # seconds for each search


@dataclass
class Result:
    courses: list[Course] = field(default_factory=list)  # all with the most pieces, best first
    complete: Course | None = None  # the largest course with every category, if none of the above has them all
    covering: dict[str, Course] = field(default_factory=dict)  # only if no complete course exists: by category
    uncovered: list[str] = field(default_factory=list)  # categories that fit into no course at all
    timed_out: bool = False


class _OutOfTime(Exception):
    pass


@dataclass(frozen=True)
class _Selection:
    """Which pieces a course has to use."""

    curves: int
    straights: tuple[int, ...]  # in the order of KEYS
    crossing: bool
    looping: bool

    @property
    def parts(self) -> int:
        return self.curves + sum(self.straights) + self.crossing + self.looping

    @property
    def categories(self) -> frozenset[str]:
        others = {"C": self.curves, "X": self.crossing, "O": self.looping}
        return frozenset(k for k, n in (*others.items(), *zip(KEYS, self.straights)) if n)


def _selections(have: Inventory) -> list[_Selection]:
    """All ways to leave pieces out, most parts first."""
    options = itertools.product(
        range(have.curves, 3, -1),  # fewer than four curves never close
        itertools.product(*(range(have.straights.get(k, 0), -1, -1) for k in KEYS)),
        (True, False) if have.crossing else (False,),
        (True, False) if have.looping else (False,),
    )
    return sorted((_Selection(*o) for o in options), key=lambda s: -s.parts)


@lru_cache(None)
def _can_close(x: int, y: int, d: int, curves: int, straights: tuple[int, ...], crossing: int) -> bool:
    """Could the remaining pieces still lead back to (0, 0) heading east, ignoring overlaps?"""
    if not curves and not any(straights) and crossing == FINISHED:
        return x == y == d == 0
    reach = 2 * CURVE_RADIUS * curves + sum(n * LENGTH[k] for k, n in zip(KEYS, straights))
    if crossing != FINISHED:
        reach += CROSSING_LONG + CROSSING_SHORT
    if abs(x) + abs(y) > reach:
        return False
    if curves:
        for turn in (1, -1):
            (nx, ny), nd = advance((x, y), d, ("C", turn))
            if _can_close(nx, ny, nd, curves - 1, straights, crossing):
                return True
    for i, n in enumerate(straights):
        if n:
            nx, ny = ahead((x, y), d, LENGTH[KEYS[i]])
            if _can_close(nx, ny, d, curves, _take(straights, i), crossing):
                return True
    if crossing != FINISHED:
        for length in CROSSING.values():
            nx, ny = ahead((x, y), d, length)
            if _can_close(nx, ny, d, curves, straights, crossing + 1):
                return True
    return False


def _take(straights: tuple[int, ...], i: int) -> tuple[int, ...]:
    return straights[:i] + (straights[i] - 1,) + straights[i + 1 :]


def _other_arms(p: Point, d: int, kind: str) -> dict[tuple[Point, int], str]:
    """Where, and with which heading, the not yet driven way through the crossing can be entered."""
    side, other = (d + 1) % 4, OTHER_WAY[kind]
    middle = ahead(p, d, CROSSING[kind] // 2)
    half = CROSSING[other] // 2
    return {(ahead(middle, side, -half), side): other, (ahead(middle, side, half), (side + 2) % 4): other}


def _search(sel: _Selection, options: Options, deadline: float) -> Iterator[Course]:
    """All closed courses using exactly the selected pieces.

    The first piece is fixed at the origin heading east. Any piece of a closed course can be the
    first one, so take the rarest kind. Mirror images are skipped where that is easy to do.
    """
    run_out, run_up = -(-options.run_out_mm // UNIT_MM), options.run_up_mm
    ticks = itertools.count()

    def extend(p, d, used, curves, straights, crossing, arms, steps, owed):
        """owed: straight still required directly after the looping."""
        if next(ticks) % 1024 == 0 and time.monotonic() > deadline:
            raise _OutOfTime
        if not curves and not any(straights) and crossing == FINISHED:
            if p == (0, 0) and d == 0:
                course = Course(steps)
                if not sel.looping or course.looping_run[0] >= run_up:
                    yield course
            return
        if not _can_close(*p, d, curves, straights, crossing):
            return
        if crossing == HALF_DRIVEN and (p, d) in arms:
            if owed <= 0:
                step = (arms[p, d], 0)
                q, _ = advance(p, d, step)
                yield from extend(q, d, used, curves, straights, FINISHED, None, steps + (step,), 0)
            return  # anything else would run into the crossing
        for i, n in enumerate(straights):
            if n:
                length = LENGTH[KEYS[i]]
                cells = straight_cells(p, d, length)
                if not cells & used:
                    yield from extend(
                        ahead(p, d, length), d, used | cells, curves, _take(straights, i), crossing, arms,
                        steps + ((KEYS[i], 0),), owed - length,
                    )  # fmt: skip
        if owed > 0:
            return
        if curves:
            for turn in (1, -1):
                cells = curve_cells(p, d, turn)
                if not cells & used:
                    step = ("C", turn)
                    q, nd = advance(p, d, step)
                    yield from extend(q, nd, used | cells, curves - 1, straights, crossing, arms, steps + (step,), 0)
        if crossing == UNPLACED:
            for kind in CROSSING:
                cells = crossing_cells(p, d, kind)
                if not cells & used:
                    yield from place_crossing(p, d, used | cells, curves, straights, kind, steps)

    def place_crossing(p, d, used, curves, straights, kind, steps):
        q = ahead(p, d, CROSSING[kind])
        yield from extend(q, d, used, curves, straights, HALF_DRIVEN, _other_arms(p, d, kind), steps + ((kind, 0),), 0)

    origin, crossing = (0, 0), UNPLACED if sel.crossing else FINISHED
    if sel.looping:
        step: Step = ("O", 1)
        q, _ = advance(origin, 0, step)
        yield from extend(q, 0, looping_cells(origin, 0, 1), sel.curves, sel.straights, crossing, None, (step,), run_out)
    elif sel.crossing:
        yield from place_crossing(origin, 0, crossing_cells(origin, 0, "XL"), sel.curves, sel.straights, "XL", ())
    elif any(sel.straights):
        i = min((i for i, n in enumerate(sel.straights) if n), key=lambda i: sel.straights[i])
        length = LENGTH[KEYS[i]]
        yield from extend(
            ahead(origin, 0, length), 0, straight_cells(origin, 0, length), sel.curves, _take(sel.straights, i),
            crossing, None, ((KEYS[i], 0),), 0,
        )  # fmt: skip
    else:
        step = ("C", 1)
        q, d = advance(origin, 0, step)
        yield from extend(q, d, curve_cells(origin, 0, 1), sel.curves - 1, sel.straights, crossing, None, (step,), 0)


def ranking(course: Course) -> tuple:
    """Sort key, best first. Change the order here to prefer something else."""
    before, after = course.looping_run or (0, 0)
    width, depth = course.size_mm
    return (
        -course.parts,
        -min(before, 2 * after),  # room to speed up before the looping and to brake after it
        abs(course.lane_balance),  # fair lanes
        -course.longest_straight_mm,
        width + depth,  # compact
        depth,  # shallow: easier to reach across a table
        tuple(-LENGTH.get(kind, 0) for kind, _ in course.steps),  # only to get the same order on every run
        str(course),
    )


def _largest(have: Inventory, options: Options, required: frozenset[str] = frozenset()) -> tuple[list[Course], bool]:
    """All courses with the most pieces that contain the required categories, and whether time ran out."""
    deadline = time.monotonic() + options.time_limit
    best: dict[tuple[Step, ...], Course] = {}
    timed_out = False
    selections = [s for s in _selections(have) if required <= s.categories]
    try:
        for _, group in itertools.groupby(selections, key=lambda s: s.parts):
            for selection in group:
                for course in _search(selection, options, deadline):
                    key = course.canonical()
                    if key not in best or ranking(course) < ranking(best[key]):
                        best[key] = course
            if best:
                break
    except _OutOfTime:
        timed_out = True
    finally:
        _can_close.cache_clear()
    return sorted(best.values(), key=ranking), timed_out


def solve(have: Inventory, options: Options = Options()) -> Result:
    """See the top of this file for what is returned."""
    courses, timed_out = _largest(have, options)
    result = Result(courses, timed_out=timed_out)
    every = have.categories
    if not courses or any(c.inventory().categories == every for c in courses):
        return result

    def best_with(required: frozenset[str]) -> Course | None:
        found, out_of_time = _largest(have, options, required)
        result.timed_out |= out_of_time
        return found[0] if found else None

    result.complete = best_with(every)
    if not result.complete:
        present = frozenset().union(*(c.inventory().categories for c in courses))
        for category in sorted(every - present):
            course = best_with(frozenset({category}))
            if course:
                result.covering[category] = course
            else:
                result.uncovered.append(category)
    return result
