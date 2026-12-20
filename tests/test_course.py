from carrera_planner.course import Course

BASIC = "XL L L L S114 XS R L R R S342 S228 R R L"


def test_carreras_own_looping_layout_closes():
    """The layout printed in manual 20062595 (DTM Supercars), rebuilt piece by piece.

    The manual's drawing scales to about 183 x 126 cm. All 114 mm parts (connection section, lap
    counter, short straights, ramp pieces) count as one-third straights here.
    """
    layout = Course.from_text("O> S342 XS S342 R R S114 S114 R XL S342 S114 L L R S342 S114 L L S114 S342 S114")
    assert layout.problems() == []
    assert layout.size_mm == (1824, 1254)


def test_valid_course():
    course = Course.from_text(BASIC)
    assert course.problems() == []
    assert (course.parts, course.crossing_passes, course.lane_balance) == (14, 2, 0)
    assert course.size_mm == (1140, 1026)
    assert course.longest_straight_mm == 570


def test_problems_are_detected():
    assert Course.from_text("L L L").problems() == ["the course does not close"]
    assert Course.from_text("L L L L L L L L").problems() == ["pieces overlap"]
    assert "the crossing is used in two different places" in Course.from_text("XL L L XL L L").problems()


def test_crossing_has_to_be_driven_both_ways():
    one_way = Course.from_text("O S114 L S228 L L R R L XS L L R L S342")
    assert one_way.looping_run == (342, 114)
    assert one_way.problems() == ["the crossing is not driven exactly once each way"]


def test_canonical_ignores_trivial_variants():
    course = Course.from_text(BASIC)
    rotated = Course(course.steps[4:] + course.steps[:4])
    mirrored = Course.from_text(BASIC.replace("L", "l").replace("R", "L").replace("l", "R").replace("XR", "XL"))
    backwards = Course(tuple((kind, -turn) for kind, turn in reversed(course.steps)))
    swapped = Course.from_text(BASIC.replace("S342 S228", "S228 S342"))
    other = Course.from_text("XL L L L S114 XS S342 R R L R S228 R R L")
    assert len({c.canonical() for c in (course, rotated, mirrored, backwards, swapped)}) == 1
    assert other.canonical() != course.canonical()


def test_looping_needs_straight_on_both_sides():
    message = "not enough straight before or after the looping"
    assert Course.from_text("O L S228 L R L L R L L R L S342").problems() == [message]  # nothing after it
    assert Course.from_text("O S342 R L R R L R R S228 L R R").problems() == [message]  # nothing before it


def test_looping_run():
    course = Course.from_text("O S228 L XS S114 R R R XL R L L R L L S114 S342")
    assert course.problems() == []
    assert course.looping_run == (456, 228)
