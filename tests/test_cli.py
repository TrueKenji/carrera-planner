import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from carrera_planner.cli import main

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
        "pieces.txt", "course-1.svg", "course-1.txt", "course-notes.txt", "holiday.svg",
    }  # fmt: skip


def test_limit_per_group(tmp_path, capsys):
    assert main([str(EXAMPLES[0] / "pieces.txt"), "-o", str(tmp_path), "-n", "2"]) == 0
    assert len(list(tmp_path.glob("*.svg"))) == 2
    assert "and 5 more that were not saved" in capsys.readouterr().out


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
