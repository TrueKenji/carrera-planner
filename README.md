# carrera-planner

[![tests](https://github.com/TrueKenji/carrera-planner/actions/workflows/tests.yml/badge.svg)](https://github.com/TrueKenji/carrera-planner/actions/workflows/tests.yml)

You have a box of Carrera GO!!! track pieces. This tool finds closed courses that use as many of them as
possible, and draws a numbered plan for building the best ones. It never asks for pieces you don't have: if
not everything fits, it leaves pieces out and tells you which.

<img src="examples/01-crossing/result/course-1.svg" width="70%" alt="Course with crossing">

## Installation

You need [Python](https://www.python.org/downloads/) 3.10 or newer. There are no other dependencies.

```
git clone https://github.com/TrueKenji/carrera-planner.git
cd carrera-planner
python -m pip install .
```

On macOS and many Linux systems the command is `python3`. If pip refuses with "externally managed
environment", create a virtual environment first: `python3 -m venv .venv` and then `source .venv/bin/activate`.

## Usage

Write your pieces into a text file, for example `pieces.txt`:

```
1x long straight
1x two third straight
1x one third
1x crossing
10x 90 degree curves
1x looping
```

Then run:

```
python -m carrera_planner pieces.txt
```

It prints an overview and saves the results in the folder `courses`:

- `course-overview.svg` shows all courses at a glance. Open it in a browser; a click on a course opens its own
  drawing.
- `course-1.svg`, `course-2.svg` and so on are the single drawings, with sizes and the pieces you need.
- The `.txt` files with the same names are the build lists and the overview as text.

### Which courses you get

1. If all your pieces fit into one course: courses that use them all.
2. Otherwise, pieces are left out until it works. You get courses with that highest possible number of pieces,
   grouped by what is left over.
3. If none of these contains every kind of piece you have, you also get the largest course that does, as
   `course-with-every-kind`.
4. Sometimes no course can contain every kind of piece. Then the overview clearly says so. For each kind that
   is missing in step 2, you get the largest course with it, for example `course-with-looping`, or the reason
   why it cannot be used.

Each line of your list is one kind of piece. Courses that are basically the same are shown once: rotated,
mirrored, driven the other way round, or with neighbouring straights swapped.

A big box can have a huge number of courses, and most of them look almost the same. So you see a choice of up
to 20: the best one for each set of left-over pieces, and then always the one that differs most from those
already chosen. Two courses that head in the same direction on about 90 % of the lap or more count as too similar,
and only one of them is shown. Both numbers can be changed, see [Customization](#customization).

### Pieces it knows

| Write | Piece |
|---|---|
| `long straight` | 342 mm |
| `two-third straight` | 228 mm |
| `half straight` | 171 mm |
| `one-third straight` | 114 mm |
| `90 degree curve` | the tight curve, printed 1/90 |
| `crossing` | 90° crossing 61616, at most one |
| `looping` | looping set 61613 or 61661, at most one |

Upper and lower case, plurals and hyphens don't matter, and `1/3` or `114 mm` work too. Everything after a
`#` is ignored.

**Count the piece your power supply plugs into as well.** In newer sets it is as long as a one-third straight.

## Examples

Each folder has the piece list and the result.

| | Pieces | Result |
|---|---|---|
| [01-crossing](examples/01-crossing) | 10 curves, 3 straights, crossing | 7 courses with all 14 parts |
| [02-looping](examples/02-looping) | the same plus a looping | 7 courses with 14 parts, and [a note](examples/02-looping/result/course-overview.txt) why the looping cannot be used |

This is the overview of the second example:

<img src="examples/02-looping/result/course-overview.svg" width="80%" alt="Overview of seven courses">

## Rules

- Only pieces from your list are used. What does not fit is left out and listed as "left over".
- A crossing is always driven both ways, or left out.
- A looping has at least 342 mm of straight track directly before it (one long straight, or shorter ones that
  add up to it) and at least 114 mm directly after it.
- The course has to close exactly, and no pieces may overlap.

These rules are never relaxed, even if that means using fewer pieces.

## Customization

| Option | Meaning | Default |
|---|---|---|
| `-o`, `--output` | folder for the results; results of an earlier run in it are replaced | `courses` |
| `-n`, `--max` | number of courses to save, but at least one for each set of left-over pieces | 20 |
| `--min-difference` | how different the courses have to be, roughly in percent of the lap; 0 shows similar ones too | 10 |
| `--time-limit` | stop each search after this many seconds | 30 |

With many pieces, not every possible course can be checked. The overview says so, and also if there might be a
course with more pieces. In that case a higher time limit may find it.

In the code:

- **Other straights:** add a line to `STRAIGHTS` in [pieces.py](src/carrera_planner/pieces.py). The length
  has to be a multiple of 57 mm.
- **Straight around the looping:** `LOOP_RUN_UP_MM` and `LOOP_RUN_OUT_MM` in the same file. Raise the first one
  if your cars don't make it through.
- **What counts as the best course:** change the order in `ranking` in
  [solver.py](src/carrera_planner/solver.py). At the moment it is: most parts, room around the
  looping, equally long lanes, longest straight, compact size.
- **Colours:** the straights in `pieces.py`, everything else in [render.py](src/carrera_planner/render.py).

## Limits

- Only Carrera GO!!! and the Digital 143 pieces that share its track. The 1:32 and 1:24 systems have
  different sizes.
- No wide curves (2/45, 3/45), lane changers, ramps or bridges.
- The courses are calculated and have not been built with real track. Sizes and sources are in
  [docs/geometry.md](docs/geometry.md). Allow a few centimetres of spare room.

## Development

```
python -m pip install -e ".[dev]"
pytest
ruff check . && ruff format .
```

The tests also compare the published examples with a fresh run. After a change that affects the results,
regenerate them, for example with
`python -m carrera_planner examples/01-crossing/pieces.txt -o examples/01-crossing/result`.

## License

[MIT](LICENSE). This is a private hobby project and is not affiliated with Carrera. Carrera and Carrera GO!!!
are trademarks of their owners.
