"""How different are two courses, and which ones to show when there are many similar ones."""

from __future__ import annotations

import heapq
import itertools
import math
from collections.abc import Iterator
from functools import cached_property

from carrera_planner.course import CROSSING, CURVE_RADIUS, LENGTH, Course

POINTS = 120  # at which headings are compared, spread evenly over the lap
SPLIT_WEIGHT = 0.5  # how much it counts that the crossing divides the laps differently


def _headings(course: Course) -> list[int]:
    track, d = [], 0  # heading of every unit of track
    for kind, turn in course.steps:
        if kind == "C":
            track += [d] * CURVE_RADIUS
            d = (d + turn) % 4
            track += [d] * CURVE_RADIUS
        else:
            track += [d] * LENGTH.get(kind, 0)
    return [track[i * len(track) // POINTS] for i in range(POINTS)]


def _as_bits(headings: list[int]) -> tuple[int, int]:
    low = sum((h & 1) << i for i, h in enumerate(headings))
    high = sum((h >> 1) << i for i, h in enumerate(headings))
    return low, high


def _views(course: Course) -> Iterator[tuple[int, int]]:
    """The headings for every way to look at the course: turned, mirrored, driven backwards, started elsewhere."""
    forwards = _headings(course)
    backwards = [(h + 2) % 4 for h in reversed(forwards)]
    everything = (1 << POINTS) - 1
    for lap, mirror, turn in itertools.product((forwards, backwards), (1, -1), range(4)):
        low, high = _as_bits([(h * mirror + turn) % 4 for h in lap])
        low, high = low | low << POINTS, high | high << POINTS
        for start in range(POINTS):
            yield low >> start & everything, high >> start & everything


def _split(course: Course) -> float:
    """Share of the lap in the smaller of the two loops made by the crossing. 0 without a crossing.

    A small loop at the end of a long course catches the eye, but hardly changes the headings.
    """
    first, lap, crossed = 0, 0, False
    for kind, _ in course.steps:
        length = 2 * CURVE_RADIUS if kind == "C" else LENGTH.get(kind, 0)
        lap += length
        if kind in CROSSING:
            first += length / 2
            crossed = not crossed
        elif crossed:
            first += length
    return min(first, lap - first) / lap


class _Look:
    """What is compared of a course."""

    def __init__(self, course: Course):
        self.course = course
        self.low, self.high = _as_bits(_headings(course))
        self.split = _split(course)

    @cached_property
    def views(self) -> list[tuple[int, int]]:
        return list(_views(self.course))

    def difference(self, other: _Look) -> float:
        low, high = self.low, self.high
        turned = min([((low ^ x) | (high ^ y)).bit_count() for x, y in other.views]) / POINTS
        return turned + SPLIT_WEIGHT * abs(self.split - other.split)


def difference(a: Course, b: Course) -> float:
    """Share of the lap on which the courses head in different directions, when laid out as alike as possible.

    Courses with a crossing differ more if it divides their laps differently (see SPLIT_WEIGHT).
    """
    return _Look(a).difference(_Look(b))


def pick_different(courses: list[Course], keep: list[Course], limit: int, threshold: float) -> list[Course]:
    """Start with the courses to keep, then always add the one that differs most from all picked so far.

    Stops at the limit, or when every other course differs from a picked one by less than the threshold.
    Returns the picked courses in their original order.
    """
    looks = [_Look(c) for c in courses]
    picked = [i for i, c in enumerate(courses) if c in keep]
    # For each other course: difference to the nearest of the first n picked ones. With more of them it can only
    # get smaller, so it is enough to bring the top of the heap up to date.
    heap = [(-math.inf, i, 0) for i in range(len(courses)) if i not in picked]
    while heap and len(picked) < limit:
        negative, i, n = heapq.heappop(heap)
        if n < len(picked):
            nearest = min(-negative, *(looks[i].difference(looks[p]) for p in picked[n:]))
            heapq.heappush(heap, (-nearest, i, len(picked)))
        elif -negative < threshold:
            break
        else:
            picked.append(i)
    return [courses[i] for i in sorted(picked)]
