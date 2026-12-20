import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from carrera_planner.cli import main
from carrera_planner.course import Course
from carrera_planner.render import to_svg

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").iterdir())


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.name)
def test_published_examples_are_up_to_date(example, tmp_path):
    assert main([str(example / "pieces.txt"), "-o", str(tmp_path)]) == 0
    published = {f.name: f.read_text("utf-8") for f in (example / "result").iterdir()}
    assert {f.name: f.read_text("utf-8") for f in tmp_path.iterdir()} == published


def test_runs_from_any_folder_and_with_notepad_files(tmp_path):
    """Spaces and umlauts in the path, a byte order mark, Windows line ends, an ASCII-only console."""
    folder = tmp_path / "Müllers Rennbahn"
    folder.mkdir()
    (folder / "my pieces.txt").write_bytes("4x 90° curve\r\n2x long straight\r\n".encode("utf-8-sig"))
    run = subprocess.run(
        [sys.executable, "-m", "carrera_planner", "my pieces.txt"],
        cwd=folder, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "ascii"},
    )  # fmt: skip
    assert run.returncode == 0, run.stderr
    assert b"6 of your 6 parts can be used" in run.stdout
    ET.parse(folder / "courses" / "course-1.svg")


def test_old_results_are_removed_but_nothing_else(tmp_path):
    pieces = tmp_path / "pieces.txt"
    pieces.write_text("4x curve", "utf-8")
    for name in ("course-7.svg", "course-with-looping.txt", "course-notes.txt", "holiday.svg"):
        (tmp_path / name).write_text("old", "utf-8")
    assert main([str(pieces), "-o", str(tmp_path)]) == 0
    assert {f.name for f in tmp_path.iterdir()} == {
        "pieces.txt", "course-notes.txt", "holiday.svg",
        "course-overview.svg", "course-overview.txt", "course-1.svg", "course-1.txt",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("pieces", "expected"),
    [
        ("10x curve\n1x long\n1x 2/3\n1x 1/3\n1x crossing\n1x looping", "The looping cannot be used: it needs 34 cm"),
        ("4x curve\n1x crossing", "The crossing cannot be used"),
        ("6x curve\n2x long\n1x half", "The half straight cannot be used"),
    ],
)
def test_says_clearly_when_a_kind_of_piece_cannot_be_used(pieces, expected, tmp_path, capsys):
    file = tmp_path / "pieces.txt"
    file.write_text(pieces, "utf-8")
    assert main([str(file), "-o", str(tmp_path)]) == 0
    shown = capsys.readouterr().out
    assert "PLEASE NOTE: no course can contain every kind of piece you have." in shown
    assert expected in shown
    assert (tmp_path / "course-overview.txt").read_text("utf-8") in shown


def test_no_note_when_every_kind_is_used(tmp_path, capsys):
    file = tmp_path / "pieces.txt"
    file.write_text("8x curve\n2x 1/3\n1x crossing", "utf-8")
    assert main([str(file), "-o", str(tmp_path)]) == 0
    shown = capsys.readouterr().out
    assert "PLEASE NOTE" not in shown
    assert "Largest course with every kind: 9 parts, left over: 2x curve" in shown
    ET.parse(tmp_path / "course-with-every-kind.svg")


@pytest.mark.parametrize("exit_side", ["O", "O>"])
def test_looping_drawing_is_valid_svg(exit_side):
    ET.fromstring(to_svg(Course.from_text(f"{exit_side} S228 L XS S114 R R R XL R L L R L L S114 S342")))


def test_overview_drawing_links_to_every_course(tmp_path):
    file = tmp_path / "pieces.txt"
    file.write_text("8x curve\n2x 1/3\n1x crossing", "utf-8")
    assert main([str(file), "-o", str(tmp_path)]) == 0
    drawing = ET.parse(tmp_path / "course-overview.svg")
    links = [a.get("href") for a in drawing.iter("{http://www.w3.org/2000/svg}a")]
    drawings = {f.name for f in tmp_path.glob("course-*.svg")} - {"course-overview.svg"}
    assert len(links) == len(drawings)
    assert set(links) == drawings


def test_limit(tmp_path, capsys):
    assert main([str(EXAMPLES[0] / "pieces.txt"), "-o", str(tmp_path), "-n", "2"]) == 0
    assert len(list(tmp_path.glob("course-[0-9].svg"))) == 2
    assert "in 7 different courses.\nMany of them are similar, so you see the 2" in capsys.readouterr().out


def test_limit_keeps_one_course_for_each_set_of_left_over_pieces(tmp_path, capsys):
    file = tmp_path / "pieces.txt"
    file.write_text("4x curve\n1x long\n1x 2/3\n2x 1/3", "utf-8")
    assert main([str(file), "-o", str(tmp_path), "-n", "1"]) == 0
    assert len(list(tmp_path.glob("course-[0-9].svg"))) == 2
    shown = capsys.readouterr().out
    assert "Left over: 1x long straight" in shown
    assert "Left over: 1x one-third straight" in shown


def test_errors(tmp_path, capsys):
    assert main([str(tmp_path / "missing.txt")]) == 2
    bad = tmp_path / "bad.txt"
    bad.write_text("3x banana", "utf-8")
    assert main([str(bad)]) == 2
    assert "unknown piece 'banana'" in capsys.readouterr().err
    few = tmp_path / "few.txt"
    few.write_text("3x curve", "utf-8")
    assert main([str(few), "-o", str(tmp_path / "out")]) == 1
    assert not (tmp_path / "out").exists()
