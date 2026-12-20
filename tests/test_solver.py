from dataclasses import replace

import pytest

from carrera_planner.course import Course
from carrera_planner.pieces import Inventory
from carrera_planner.solver import Options, solve

BOX = Inventory(10, {"S342": 1, "S228": 1, "S114": 1}, crossing=True)


@pytest.mark.parametrize(
    ("have", "parts", "courses", "known"),
    [
        (BOX, 14, 9, "XL L L L S114 XS R L R R S342 S228 R R L"),
        (replace(BOX, looping=True), 15, 13, "O S114 L S228 L L R R L XS L L R L S342"),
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


def test_run_up_and_run_out_are_respected():
    have = replace(BOX, looping=True)
    for course in solve(have, Options(run_up_mm=228, run_out_mm=228)).courses:
        if course.looping_run:
            assert min(course.looping_run) >= 228


def test_impossible_and_time_limit():
    assert solve(Inventory(3)).courses == []
    assert solve(Inventory(16, {"S342": 8}, crossing=True), Options(time_limit=0)).timed_out
