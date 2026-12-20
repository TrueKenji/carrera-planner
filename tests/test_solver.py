from dataclasses import replace

import pytest
from brute_force import all_courses

from carrera_planner.course import Course
from carrera_planner.pieces import Inventory
from carrera_planner.solver import Options, solve

BOX = Inventory(10, {"S342": 1, "S228": 1, "S114": 1}, crossing=True)


@pytest.mark.parametrize(
    ("have", "parts", "courses", "known"),
    [
        (BOX, 14, 7, "XL L L L S114 XS R L R R S342 S228 R R L"),
        (
            replace(BOX, looping=True, straights={"S342": 1, "S228": 1, "S114": 2}),
            16,
            81,
            "O S228 L XS S114 R R R XL R L L R L L S114 S342",
        ),
    ],
)
def test_examples(have, parts, courses, known):
    result = solve(have)
    assert not result.timed_out
    assert len(result.courses) == courses
    assert Course.from_text(known).canonical() in {c.canonical() for c in result.courses}
    for course in result.courses:
        assert course.problems() == []
        assert course.parts == parts
        assert course.inventory() == have


def test_oval_from_curves_and_straights():
    result = solve(Inventory(4, {"S342": 2}))
    assert [str(c) for c in result.courses] == ["S342 L L S342 L L"]


def test_curves_only_circle():
    assert [str(c) for c in solve(Inventory(4)).courses] == ["L L L L"]


def test_pieces_that_do_not_fit_are_left_out():
    best = solve(Inventory(5, {"S342": 3})).courses[0]
    assert best.inventory() == Inventory(4, {"S342": 2})


def test_crossing_is_driven_both_ways_or_left_out():
    """With the crossing as a plain straight, this would be an oval of six parts."""
    best = solve(Inventory(4, {"S342": 1}, crossing=True)).courses[0]
    assert best.inventory() == Inventory(4)


def test_looping_is_left_out_without_enough_straight():
    have = replace(BOX, looping=True)
    assert solve(have).courses[0].inventory() == BOX


def test_no_course_with_every_category_then_each_one_is_covered():
    have = replace(BOX, looping=True)
    result = solve(have)
    assert {c.parts for c in result.courses} == {14}
    assert result.complete is None
    assert list(result.covering) == ["O"]
    course = result.covering["O"]
    assert course.problems() == []
    assert course.looping_run == (342, 0)
    assert have.without(course.inventory()) == Inventory(0, {"S114": 1}, crossing=True)


def test_smaller_course_with_every_category():
    """Ten parts work only without the crossing, so a course with nine parts and the crossing is added."""
    have = Inventory(8, {"S114": 2}, crossing=True)
    result = solve(have)
    assert {str(have.without(c.inventory())) for c in result.courses} == {"1x crossing"}
    assert (result.courses[0].parts, result.complete.parts) == (10, 9)
    assert result.complete.inventory().categories == have.categories
    assert not result.covering


def test_courses_may_leave_out_different_pieces():
    have = replace(BOX, looping=True)
    courses = solve(have, Options(run_up_mm=0)).courses
    assert {str(have.without(c.inventory())) for c in courses} == {"1x looping", "1x long straight"}


def test_category_that_never_fits_is_reported():
    """A single half straight cannot be balanced by anything."""
    assert solve(Inventory(6, {"S342": 2, "S171": 1})).uncovered == ["S171"]


@pytest.mark.parametrize(
    "have",
    [
        Inventory(8, {"S114": 2}, crossing=True),
        Inventory(6, {"S342": 1, "S228": 1, "S114": 1}, crossing=True),
        Inventory(8, {"S342": 1, "S228": 1, "S114": 1}, looping=True),
        Inventory(8, {"S342": 1, "S171": 2}),
        Inventory(6, {"S342": 2, "S171": 1}),
    ],
    ids=str,
)
def test_same_result_as_brute_force(have):
    expected = all_courses(have, Options())
    result = solve(have)
    k = max(expected)
    assert {c.canonical() for c in result.courses} == set(expected[k])

    with_all = [n for n, courses in expected.items() for c in courses.values() if c.inventory().categories == have.categories]
    found = [c.parts for c in [*result.courses, result.complete] if c and c.inventory().categories == have.categories]
    assert max(found, default=None) == max(with_all, default=None)
