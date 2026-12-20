import pytest

from carrera_planner.pieces import Inventory, PieceListError, parse_piece_list


def test_reads_the_list_format_people_actually_type():
    text = """
    # my box
    1x long straight
    1x two third straight
    1x one third
    1x crossing
    10x 90 degree curves   # tight ones
    """
    assert parse_piece_list(text) == Inventory(10, {"S342": 1, "S228": 1, "S114": 1}, crossing=True)


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("2x Long Straights", Inventory(straights={"S342": 2})),
        ("2 342mm", Inventory(straights={"S342": 2})),
        ("1x 1/3 straight", Inventory(straights={"S114": 1})),
        ("3x half straight", Inventory(straights={"S171": 3})),
        ("4x 90° curve", Inventory(curves=4)),
        ("1x loop", Inventory(looping=True)),
        ("1x junction", Inventory(crossing=True)),
    ],
)
def test_spellings(line, expected):
    assert parse_piece_list(line) == expected


def test_same_piece_on_two_lines_is_added_up():
    assert parse_piece_list("1x one third\n2x 1/3").straights == {"S114": 3}


def test_left_over():
    have = parse_piece_list("5x curve\n3x long\n1x looping\n1x crossing")
    left = have.without(Inventory(4, {"S342": 2}, crossing=True))
    assert str(left) == "1x looping, 1x curve, 1x long straight"
    assert str(have.without(have)) == "nothing"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("1x curve\n2x banana", "line 2: unknown piece 'banana'"),
        ("long straight", "line 1: expected"),
        ("2x crossing", "at most one crossing"),
        ("1x looping\n1x loop", "at most one looping"),
    ],
)
def test_mistakes_are_explained(text, message):
    with pytest.raises(PieceListError, match=message):
        parse_piece_list(text)
