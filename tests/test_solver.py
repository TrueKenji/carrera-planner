from dataclasses import replace

import pytest
from brute_force import all_courses

from carrera_planner.course import Course
from carrera_planner.pieces import Inventory
from carrera_planner.shapes import shapes
from carrera_planner.solver import solve

BOX = Inventory(10, {"S342": 1, "S228": 1, "S114": 1}, crossing=True)


@pytest.mark.parametrize(
    ("have", "parts", "courses", "known"),
    [
        (BOX, 14, 7, "XL L L L S114 XS R L R R S342 S228 R R L"),
        (
            replace(BOX, looping=True, straights={"S342": 1, "S228": 1, "S114": 2}),
            16,
            31,
            "O S228 L XS S114 R R R XL R L L R L L S114 S342",
        ),
    ],
)
def test_examples(have, parts, courses, known):
    result = solve(have)
    assert result.all_checked
    assert len(result.courses) == courses
    assert Course.from_text(known).canonical() in {c.canonical() for c in result.courses}
    for course in result.courses:
        assert course.problems() == []
        assert course.parts == parts
        assert course.inventory() == have


def test_oval_from_curves_and_straights():
    result = solve(Inventory(4, {"S342": 2}))
    assert [c.canonical() for c in result.courses] == [Course.from_text("S342 L L S342 L L").canonical()]


def test_curves_only_circle():
    assert [c.canonical() for c in solve(Inventory(4)).courses] == [Course.from_text("L L L L").canonical()]


def test_pieces_that_do_not_fit_are_left_out():
    best = solve(Inventory(5, {"S342": 3})).courses[0]
    assert best.inventory() == Inventory(4, {"S342": 2})


def test_crossing_is_driven_both_ways_or_left_out():
    """With the crossing as a plain straight, this would be an oval of six parts."""
    best = solve(Inventory(4, {"S342": 1}, crossing=True)).courses[0]
    assert best.inventory() == Inventory(4)


def test_looping_rules_are_never_relaxed():
    """This box has courses with the looping, but none with enough straight on both sides of it."""
    have = replace(BOX, looping=True)
    result = solve(have)
    assert result.largest_proven and result.missing_proven
    assert all(c.inventory() == BOX for c in result.courses)
    assert (result.complete, result.covering, result.uncovered) == (None, {}, ["O"])


def test_run_up_may_consist_of_shorter_straights():
    have = Inventory(4, {"S342": 1, "S228": 2, "S114": 3}, looping=True)
    runs = {c.looping_run for c in solve(have).courses if c.looping_run}
    assert runs
    assert all(before >= 342 and after >= 114 for before, after in runs)


def test_smaller_course_with_every_category():
    """Ten parts work only without the crossing, so a course with nine parts and the crossing is added."""
    have = Inventory(8, {"S114": 2}, crossing=True)
    result = solve(have)
    assert {str(have.without(c.inventory())) for c in result.courses} == {"1x crossing"}
    assert (result.courses[0].parts, result.complete.parts) == (10, 9)
    assert result.complete.inventory().categories == have.categories
    assert not result.covering


def test_courses_may_leave_out_different_pieces():
    have = Inventory(4, {"S342": 1, "S228": 1, "S114": 2})
    left_over = {str(have.without(c.inventory())) for c in solve(have).courses}
    assert left_over == {"1x long straight", "1x one-third straight"}


def test_category_that_never_fits_is_reported():
    """A single half straight cannot be balanced by anything."""
    assert solve(Inventory(6, {"S342": 2, "S171": 1})).uncovered == ["S171"]


@pytest.mark.parametrize(
    "have",
    [
        Inventory(8, {"S114": 2}, crossing=True),
        Inventory(6, {"S342": 1, "S228": 1, "S114": 1}, crossing=True),
        Inventory(8, {"S342": 1, "S228": 1, "S114": 1}, looping=True),
        Inventory(4, {"S342": 1, "S228": 2, "S114": 2}, looping=True),
        Inventory(8, {"S342": 1, "S171": 2}),
        Inventory(6, {"S342": 2, "S171": 1}),
    ],
    ids=str,
)
def test_same_result_as_brute_force(have):
    expected = all_courses(have)
    result = solve(have)
    k = max(expected)
    assert result.all_checked and result.largest_proven
    assert {c.canonical() for c in result.courses} == set(expected[k])

    with_all = [n for n, courses in expected.items() for c in courses.values() if c.inventory().categories == have.categories]
    found = [c.parts for c in [*result.courses, result.complete] if c and c.inventory().categories == have.categories]
    assert max(found, default=None) == max(with_all, default=None)


def test_impossible():
    assert solve(Inventory(3)).courses == []


def test_time_limit():
    result = solve(Inventory(16, {"S342": 8}, crossing=True), time_limit=0)
    assert not result.all_checked and not result.largest_proven
    assert result.courses == []


def test_large_box_gives_many_shapes_quickly():
    """Far too many courses to list, so this is a choice. Going through them one by one found nothing within a minute."""
    have = Inventory(10, {"S342": 9, "S228": 3, "S114": 5}, crossing=True)
    result = solve(have, time_limit=60)
    assert not result.all_checked
    assert all(c.problems() == [] and c.inventory() == have for c in result.courses)
    assert len({tuple(s for s in c.canonical() if s[0] not in have.straights) for c in result.courses}) >= 30


def test_random_sample_of_shapes_for_very_many_curves():
    found, complete = shapes(20, True, False)
    assert not complete
    assert (found, complete) == shapes.__wrapped__(20, True, False)  # the same on every run
    assert all(sum(kind == "C" for kind, _ in shape) == 20 for shape in found)
