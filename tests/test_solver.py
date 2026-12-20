from dataclasses import replace

import pytest

from carrera_planner.course import Course
from carrera_planner.pieces import Inventory
from carrera_planner.solver import Options, solve, solve_keeping

BOX = Inventory(10, {"S342": 1, "S228": 1, "S114": 1}, crossing=True)


@pytest.mark.parametrize(
    ("have", "parts", "courses", "known"),
    [
        (BOX, 14, 9, "XL L L L S114 XS R L R R S342 S228 R R L"),
        (
            replace(BOX, looping=True, straights={"S342": 1, "S228": 1, "S114": 2}),
            16,
            46,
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


def test_smaller_course_that_keeps_the_looping():
    have = replace(BOX, looping=True)
    course = solve_keeping("looping", have)
    assert course.problems() == []
    assert course.parts == 13
    assert course.looping_run == (342, 0)
    assert have.without(course.inventory()) == Inventory(0, {"S114": 1}, crossing=True)


def test_keeping_the_looping_never_gives_up_the_run_up():
    assert solve_keeping("looping", Inventory(10, {"S228": 1, "S114": 1}, looping=True)) is None


@pytest.mark.parametrize("curves", [4, 7, 9])
@pytest.mark.parametrize("straights", [{"S342": 1}, {"S228": 3, "S114": 1}, {"S342": 2, "S171": 1}])
def test_never_uses_more_than_the_inventory(curves, straights):
    have = Inventory(curves, straights, crossing=True, looping=True)
    for course in solve(have).courses + [c for p in ("looping", "crossing") if (c := solve_keeping(p, have))]:
        assert course.problems() == []
        used = course.inventory()
        assert used.curves <= curves
        assert all(n <= straights.get(k, 0) for k, n in used.straights.items())


def test_run_up_and_run_out_are_respected():
    have = replace(BOX, looping=True, straights={"S342": 1, "S228": 1, "S114": 2})
    assert {c.looping_run for c in solve(have, Options(run_up_mm=456, run_out_mm=228)).courses} == {(456, 228)}


def test_impossible_and_time_limit():
    assert solve(Inventory(3)).courses == []
    assert solve(Inventory(16, {"S342": 8}, crossing=True), Options(time_limit=0)).timed_out
