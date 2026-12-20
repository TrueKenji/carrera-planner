"""Shapes: the curves, crossing and looping of a course in driving order, without the straights.

Many courses differ only in how the straights are spread over the same shape. There are few shapes, so the
solver goes through them one by one instead of through all courses.
"""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache

from carrera_planner.course import CROSSING, DIRECTIONS, LENGTH, Course, Point, Step, advance
from carrera_planner.pieces import LOOP_RUN_OUT_MM, LOOP_RUN_UP_MM, UNIT_MM

MAX_SHAPES = 30_000  # beyond that, look at a random sample of this size

# Left minus right curves. A closed track that never meets itself turns by exactly 360 degrees. The crossing
# splits a course into two such tracks, each with a corner at the crossing: side by side (a figure eight) or
# one inside the other.
PLAIN = ((4, 0),)
CROSSED = ((3, -3), (3, 5), (5, 3))


def _turns(n: int, balance: int) -> Iterator[tuple[Step, ...]]:
    for left in itertools.combinations(range(n), (n + balance) // 2):
        yield tuple(("C", 1 if i in left else -1) for i in range(n))


def _random_turns(n: int, balance: int, rng: random.Random) -> tuple[Step, ...]:
    left = set(rng.sample(range(n), (n + balance) // 2))
    return tuple(("C", 1 if i in left else -1) for i in range(n))


def _ways(n: int, balance: int) -> int:
    return math.comb(n, (n + balance) // 2) if abs(balance) <= n and (n + balance) % 2 == 0 else 0


@lru_cache(None)
def shapes(curves: int, crossing: bool, looping: bool) -> tuple[list[tuple[Step, ...]], bool]:
    """All shapes in random but repeatable order, and whether they really are all."""
    splits = []  # curves and balance before and after the second way through the crossing, number of shapes
    for a, b in CROSSED if crossing else PLAIN:
        for sign in (1, -1) if looping else (1,):  # without a looping, the other sign is just the mirror image
            for n in range(curves + 1) if crossing else (curves,):
                ways = _ways(n, sign * a) * _ways(curves - n, sign * b)
                if ways:
                    splits.append(((n, sign * a, curves - n, sign * b), ways))
    places = curves + 2 * crossing if looping else 1
    rng = random.Random(0)
    complete = places * sum(ways for _, ways in splits) <= MAX_SHAPES

    def candidates():
        if complete:
            for (n, a, m, b), _ in splits:
                yield from itertools.product(_turns(n, a), _turns(m, b), range(places))
        elif splits:
            for n, a, m, b in rng.choices([s for s, _ in splits], [w for _, w in splits], k=MAX_SHAPES):
                yield _random_turns(n, a, rng), _random_turns(m, b, rng), rng.randrange(places)

    found = {}
    for first, second, place in candidates():
        steps = (("XL", 0), *first, ("XS", 0), *second) if crossing else first
        if looping:
            steps = (*steps[: place + 1], ("O", 1), *steps[place + 1 :])
        found[Course(steps).canonical()] = None
    result = list(found)
    if looping:  # needs more straight on one side, so both driving directions count
        result += [tuple((k, -t if k == "C" else t) for k, t in reversed(s)) for s in result]
    rng.shuffle(result)
    return result, complete


@dataclass(frozen=True)
class Frame:
    """What the straights have to achieve in a shape. Gap i is in front of step i."""

    steps: tuple[Step, ...]
    gaps: tuple[tuple[int, int], ...]  # part of the course (0 or 1, divided by the crossing) and heading
    least: tuple[int, ...]  # units of straight needed in each gap
    needs: tuple[Point, ...]  # for each part: what the straights have to add up to, so that it closes
    headings: tuple[tuple[int, ...], ...]  # for each gap and part: headings from that gap on, as bits


@lru_cache(10_000)
def frame(steps: tuple[Step, ...]) -> Frame:
    gaps, needs, part, d = [], [(0, 0), (0, 0)], 0, 0

    def move(q: Point) -> None:
        needs[part] = needs[part][0] - q[0], needs[part][1] - q[1]

    for step in steps:
        gaps.append((part, d))
        if step[0] in CROSSING:  # both parts start and end in its middle
            half = LENGTH[step[0]] // 2
            q = half * DIRECTIONS[d][0], half * DIRECTIONS[d][1]
            move(q)
            part = 1 - part
            move(q)
        else:
            q, d = advance((0, 0), d, step)
            move(q)
    headings = [(0, 0)]
    for part, d in reversed(gaps):
        bits = list(headings[-1])
        bits[part] |= 1 << d
        headings.append(tuple(bits))
    least = [0] * len(steps)
    for i, (kind, _) in enumerate(steps):
        if kind == "O":
            least[i] = -(-LOOP_RUN_UP_MM // UNIT_MM)
            least[(i + 1) % len(steps)] = -(-LOOP_RUN_OUT_MM // UNIT_MM)
    return Frame(steps, tuple(gaps), tuple(least), tuple(needs), tuple(reversed(headings)))
