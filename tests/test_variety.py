import itertools

import pytest

from carrera_planner.course import Course
from carrera_planner.pieces import Inventory
from carrera_planner.solver import solve
from carrera_planner.variety import _split, difference, pick_different

COURSE = "XL L L L S114 XS R L R R S342 S228 R R L"


@pytest.mark.parametrize(
    "same",
    [
        "S342 S228 R R L XL L L L S114 XS R L R R",  # started elsewhere
        "XL R R R S114 XS L R L L S342 S228 L L R",  # mirrored
        "R L L S228 S342 L L R L XS S114 R R R XL",  # driven backwards
    ],
)
def test_no_difference_between_trivial_variants(same):
    assert Course.from_text(same).canonical() == Course.from_text(COURSE).canonical()
    assert difference(Course.from_text(COURSE), Course.from_text(same)) <= 0.05  # rounding to the compared points


def test_difference_grows_with_the_change():
    long = Course.from_text("S342 S342 S342 S342 L L S342 S342 S342 S342 L L")
    nearly = Course.from_text("S342 S342 S342 S228 L S114 L S342 S342 S342 S228 L S114 L")
    square = Course.from_text("S342 S342 L S342 S342 L S342 S342 L S342 S342 L")
    assert 0 < difference(long, nearly) < 0.15 < difference(long, square)
    assert difference(long, square) == pytest.approx(difference(square, long), abs=0.02)


def test_picked_courses_differ_from_each_other():
    courses = solve(Inventory(10, {"S342": 1, "S228": 1, "S114": 2}, crossing=True, looping=True)).courses
    picked = pick_different(courses, courses[:1], limit=20, threshold=0.1)
    assert picked[0] is courses[0]
    assert all(difference(b, a) >= 0.1 for a, b in itertools.combinations(picked, 2))
    assert all(min(difference(c, p) for p in picked) < 0.1 for c in courses if c not in picked)
    assert len(pick_different(courses, courses[:1], limit=3, threshold=0.1)) == 3
    assert pick_different(courses, courses[:1], limit=99, threshold=0) == courses


def test_size_of_the_loop_at_the_crossing_counts():
    small = Course.from_text("XL L L L S114 XS R S342 R S342 R")
    large = Course.from_text("XL S342 L S342 L S342 L S342 S114 XS R S342 R S342 R")
    plain = Course.from_text("S342 S342 L L S342 S342 L L")
    assert _split(plain) == 0 < _split(small) < _split(large) <= 0.5


def test_large_box_gives_clearly_different_courses():
    have = Inventory(10, {"S342": 9, "S228": 3, "S114": 3}, crossing=True)
    courses = solve(have).courses
    picked = pick_different(courses, courses[:1], limit=20, threshold=0.1)
    assert len(picked) == 20
    assert all(c.parts == have.parts and not c.problems() for c in picked)
    assert all(difference(a, b) > 0.25 for a, b in itertools.combinations(picked, 2))
    # Not only long and narrow ones: some are nearly square.
    proportions = [min(c.size_mm) / max(c.size_mm) for c in picked]
    assert min(proportions) < 0.5 and max(proportions) > 0.8
