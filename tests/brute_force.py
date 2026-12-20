"""Slow but simple reference for the solver: try every order of the pieces and keep what is valid.

Shares no search code with the solver, only the validity check in Course.problems().
"""

import itertools
from collections import Counter

from carrera_planner.course import Course, advance
from carrera_planner.pieces import Inventory
from carrera_planner.solver import Options


def _orders(pool: Counter, p, d, steps):
    """All orders of the pool, as closed sequences starting with the given steps."""
    if not pool:
        if (p, d) == ((0, 0), 0):
            yield steps
        return
    for kind in list(pool):
        rest = pool - Counter([kind])
        for turn in (1, -1) if kind == "C" else (0,):
            step = (kind, turn)
            yield from _orders(rest, *advance(p, d, step), (*steps, step))


def all_courses(have: Inventory, options: Options) -> dict[int, dict]:
    """Every course for every selection of pieces: {number of parts: {canonical form: course}}."""
    found: dict[int, dict] = {}
    keys = list(have.straights)
    for curves, counts, crossing, looping in itertools.product(
        range(have.curves + 1),
        itertools.product(*(range(have.straights[k] + 1) for k in keys)),
        {False, have.crossing},
        {False, have.looping},
    ):
        pool = Counter({"C": curves, **dict(zip(keys, counts))})
        pool.update({"XL": crossing, "XS": crossing})
        pool = +pool
        if looping:
            first = ("O", 1)
        elif crossing:
            first = ("XL", 0)
        elif any(counts):
            first = (next(k for k, n in zip(keys, counts) if n), 0)
        elif curves:
            first = ("C", 1)
        else:
            continue
        if not looping:
            pool -= Counter([first[0]])
        for steps in _orders(pool, *advance((0, 0), 0, first), (first,)):
            course = Course(steps)
            if course.problems():
                continue
            if looping and not _enough_straight(course, options):
                continue
            found.setdefault(course.parts, {})[course.canonical()] = course
    return found


def _enough_straight(course: Course, options: Options) -> bool:
    before, after = course.looping_run
    return before >= options.run_up_mm and after >= options.run_out_mm
