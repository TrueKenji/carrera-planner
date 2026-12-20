"""How different are two courses, and which ones to show when there are many similar ones."""

from __future__ import annotations

import heapq
import itertools
from collections.abc import Iterator

from carrera_planner.course import CURVE_RADIUS, LENGTH, Course

POINTS = 120  # at which headings are compared, spread evenly over the lap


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


def _nearest(course: tuple[int, int], views: list[tuple[int, int]]) -> float:
    low, high = course
    return min([((low ^ x) | (high ^ y)).bit_count() for x, y in views]) / POINTS


def difference(a: Course, b: Course) -> float:
    """Share of the lap on which the courses head in different directions, when laid out as alike as possible."""
    return _nearest(_as_bits(_headings(a)), list(_views(b)))


def pick_different(courses: list[Course], keep: list[Course], limit: int, threshold: float) -> list[Course]:
    """Start with the courses to keep, then always add the one that differs most from all picked so far.

    Stops at the limit, or when every other course differs from a picked one by less than the threshold.
    Returns the picked courses in their original order.
    """
    bits = [_as_bits(_headings(c)) for c in courses]
    picked = [i for i, c in enumerate(courses) if c in keep]
    views = [list(_views(courses[i])) for i in picked]
    # For each other course: difference to the nearest of the first n picked ones. With more of them it can only
    # get smaller, so it is enough to bring the top of the heap up to date.
    heap = [(-1.0, i, 0) for i in range(len(courses)) if i not in picked]
    while heap and len(picked) < limit:
        negative, i, n = heapq.heappop(heap)
        if n < len(views):
            nearest = min(-negative, *(_nearest(bits[i], v) for v in views[n:]))
            heapq.heappush(heap, (-nearest, i, len(views)))
        elif -negative < threshold:
            break
        else:
            picked.append(i)
            views.append(list(_views(courses[i])))
    return [courses[i] for i in sorted(picked)]
