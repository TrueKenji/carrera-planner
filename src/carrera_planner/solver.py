"""Search for closed courses that use as many pieces as possible.

What ``solve`` returns, for an inventory of n pieces:

1. Courses with k pieces, where k <= n is the largest number that works. They may leave out different
   pieces. Trivial variants of a course (see Course.canonical) count once. For a shape (see shapes.py) with
   up to MAX_PER_SHAPE courses these are all of them, otherwise a varied choice.
2. If none of them contains every category of piece: the largest course that does, with m < k pieces.
3. If no such course exists at all: for each category missing in 1, the largest course that contains it.

Fixed rules, never relaxed to fit in more pieces: a crossing is driven both ways, and a looping has
LOOP_RUN_UP_MM of straight before it and LOOP_RUN_OUT_MM after it.
"""

from __future__ import annotations

import itertools
import random
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from operator import mul

from carrera_planner.course import CROSSING, DIRECTIONS, LENGTH, Course, Point, Step, advance, ahead, step_cells, straight_cells
from carrera_planner.pieces import STRAIGHTS, Inventory
from carrera_planner.shapes import Frame, frame, shapes

KEYS = tuple(STRAIGHTS)
LENGTHS = tuple(LENGTH[k] for k in KEYS)
MAX_PER_SHAPE = 50
ENOUGH_SHAPES = 300  # stop when courses with this many shapes are found
EFFORT = 1000  # placements to try when listing all courses of a shape ...
EFFORT_PER_GAP = 50  # ... and when looking for a single one. Both grow while nothing is found.


@dataclass
class Result:
    courses: list[Course] = field(default_factory=list)  # with the most pieces, best first
    complete: Course | None = None  # the largest course with every category, if none of the above has them all
    covering: dict[str, Course] = field(default_factory=dict)  # only if no complete course exists: by category
    uncovered: list[str] = field(default_factory=list)  # categories that were found in no course at all
    all_checked: bool = True  # False: there are or may be more courses with that many pieces
    largest_proven: bool = True  # False: there may be courses with more pieces
    missing_proven: bool = True  # False: a course with every category may exist although none was found


class _TooHard(Exception):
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


def _can_close(needs: tuple[Point, ...], headings: tuple[int, ...], straights: tuple[int, ...]) -> bool:
    """Could these straights, put in any of the headings, add up to what is needed? Ignores overlaps."""
    total = sum(map(mul, straights, LENGTHS))
    distance = sum([abs(x) + abs(y) for x, y in needs])
    if distance > total or (total - distance) % 2:
        return False
    if not total:
        return True
    # Where both directions of an axis are available, only the distance matters. This makes the cache smaller.
    alike = [(abs(x) if h & 5 == 5 else x, abs(y) if h & 10 == 10 else y) for (x, y), h in zip(needs, headings)]
    return _can_add_up(tuple(alike), headings, straights)


@lru_cache(None)
def _can_add_up(needs: tuple[Point, ...], headings: tuple[int, ...], straights: tuple[int, ...]) -> bool:
    i = next(i for i, n in enumerate(straights) if n)
    rest = (*straights[:i], straights[i] - 1, *straights[i + 1 :])
    options = []
    for part, (x, y) in enumerate(needs):
        for d in range(4):
            if headings[part] >> d & 1:
                towards = x * DIRECTIONS[d][0] + y * DIRECTIONS[d][1]
                options.append((abs(towards - LENGTHS[i]) - abs(towards), part, d))
    return any(_can_close(_less(needs, part, d, LENGTHS[i]), headings, rest) for _, part, d in sorted(options))


def _less(needs: tuple[Point, ...], part: int, d: int, length: int) -> tuple[Point, ...]:
    """What is still needed after driving straight on in one part of the course."""
    (x, y), (dx, dy) = needs[part], DIRECTIONS[d]
    return (*needs[:part], (x - dx * length, y - dy * length), *needs[part + 1 :])


@lru_cache(10_000)
def _runs(straights: tuple[int, ...]) -> list[tuple[int, list[tuple[tuple[int, ...], tuple[Step, ...]]]]]:
    """All ways to take some of the straights for one gap, by length, longest first: what is left, and the steps."""
    runs: dict[int, list] = {}
    for taken in itertools.product(*(range(n + 1) for n in straights)):
        left = tuple(n - t for n, t in zip(straights, taken))
        steps = tuple((k, 0) for k, t in zip(KEYS, taken) for _ in range(t))
        runs.setdefault(sum(map(mul, taken, LENGTHS)), []).append((left, steps))
    return [(length, sorted(runs[length], key=lambda run: len(run[1]))) for length in sorted(runs, reverse=True)]


def _fill(frame: Frame, straights: tuple[int, ...], effort: float, rng: random.Random | None = None) -> Iterator[Course]:
    """All courses with this shape and exactly these straights: longest first gap first, or in random order."""
    used: set[Point] = set()
    tried = 0

    def extend(i: int, p: Point, needs, straights, steps: tuple[Step, ...], crossed: bool) -> Iterator[Course]:
        nonlocal tried
        if i == len(frame.steps):
            yield Course(steps)
            return
        (part, d), step = frame.gaps[i], frame.steps[i]
        again = crossed and step[0] in CROSSING
        total = sum(map(mul, straights, LENGTHS))
        all_runs = _runs(straights)
        for length, runs in rng.sample(all_runs, len(all_runs)) if rng else all_runs:
            if length < frame.least[i]:
                continue
            still_needed = _less(needs, part, d, length)
            if sum([abs(x) + abs(y) for x, y in still_needed]) > total - length:
                continue
            cells = straight_cells(p, d, length)
            if not used.isdisjoint(cells):
                continue
            q = ahead(p, d, length)
            own = frozenset() if again else step_cells(q, d, step)
            if not used.isdisjoint(own) or not cells.isdisjoint(own):
                continue
            after, _ = advance(q, d, step)
            used.update(cells, own)
            for left, run in runs:
                if _can_close(still_needed, frame.headings[i + 1], left):
                    tried += 1
                    if tried > effort:
                        raise _TooHard
                    crossing = crossed or step[0] in CROSSING
                    yield from extend(i + 1, after, still_needed, left, (*steps, *run, step), crossing)
            used.difference_update(cells, own)

    if _can_close(frame.needs, frame.headings[0], straights):
        yield from extend(0, (0, 0), frame.needs, straights, (), False)


def _courses(shape: tuple[Step, ...], straights: tuple[int, ...], factor: int) -> tuple[list[Course], bool]:
    """Courses with this shape: all of them (then the second value is True), or a choice if there are many."""
    found = []
    try:
        for course in _fill(frame(shape), straights, EFFORT * factor):
            found.append(course)
            if len(found) > MAX_PER_SHAPE:
                break
        else:
            return found, True
    except _TooHard:
        pass
    # For each gap: a course with the longest straight that is possible there. These alone would all look alike
    # (long and narrow), so also one with randomly spread straights.
    choice, rng = [], random.Random(0)
    for i in range(len(shape)):
        for order in (None, rng):
            try:
                choice += itertools.islice(_fill(frame(shape[i:] + shape[:i]), straights, EFFORT_PER_GAP * factor, order), 1)
            except _TooHard:
                pass
    return choice + found[:1], False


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


def _with_parts(selections: list[_Selection], deadline: float) -> tuple[list[Course], bool]:
    """Courses that use one of these selections completely, and whether these are all."""
    waiting, all_checked = [], True
    for selection in selections:
        candidates, complete = shapes(selection.curves, selection.crossing, selection.looping)
        all_checked &= complete
        waiting.append((selection, candidates))
    found: dict[tuple[Step, ...], Course] = {}
    factor = 1
    while waiting:
        later = []
        for i, (selection, candidates) in enumerate(waiting):
            now = time.monotonic()
            share_ends = now + (deadline - now) / (len(waiting) - i)  # so that each selection gets its turn
            unsettled, hits = [], 0
            for shape in candidates:
                if time.monotonic() > share_ends or hits == ENOUGH_SHAPES:
                    all_checked = False
                    break
                if _can_add_up.cache_info().currsize > 500_000:
                    _can_add_up.cache_clear()  # limits the memory used
                courses, settled = _courses(shape, selection.straights, factor)
                hits += bool(courses)
                for course in courses:
                    key = course.canonical()
                    if key not in found or ranking(course) < ranking(found[key]):
                        found[key] = course
                if not settled:
                    unsettled.append(shape)
            if unsettled:
                later.append((selection, unsettled))
        if found or time.monotonic() > deadline:
            return list(found.values()), all_checked and not later
        waiting, factor = later, factor * 10
    return [], all_checked


def _largest(have: Inventory, time_limit: float, required: frozenset[str] = frozenset()) -> tuple[list[Course], bool, bool]:
    """Courses with the most pieces that contain the required categories.

    Also whether these are all of them, and whether it is certain that none has more pieces.
    """
    deadline = time.monotonic() + time_limit
    selections = [s for s in _selections(have) if required <= s.categories]
    none_larger = True
    for _, group in itertools.groupby(selections, key=lambda s: s.parts):
        now = time.monotonic()
        if now > deadline:
            return [], False, False
        # If nothing is found with this many parts, leave time to try with fewer.
        courses, checked = _with_parts(list(group), now + (deadline - now) / 3)
        if courses:
            return sorted(courses, key=ranking), checked, none_larger
        none_larger &= checked
    return [], none_larger, none_larger


def solve(have: Inventory, time_limit: float = 30.0) -> Result:
    """See the top of this file for what is returned. The time limit in seconds applies to each search."""
    courses, all_checked, largest_proven = _largest(have, time_limit)
    result = Result(courses, all_checked=all_checked, largest_proven=largest_proven)
    every = have.categories
    if not courses or any(c.inventory().categories == every for c in courses):
        return result

    def best_with(required: frozenset[str]) -> Course | None:
        found, _, proven = _largest(have, time_limit, required)
        result.missing_proven &= proven or bool(found)
        return found[0] if found else None

    result.complete = best_with(every)
    if result.complete and result.complete.parts >= courses[0].parts:  # only if the first search was cut short
        return Result([result.complete], all_checked=False, largest_proven=result.complete.parts == have.parts)
    if not result.complete:
        present = frozenset().union(*(c.inventory().categories for c in courses))
        for category in sorted(every - present):
            course = best_with(frozenset({category}))
            if course:
                result.covering[category] = course
            else:
                result.uncovered.append(category)
    return result
