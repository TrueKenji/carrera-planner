# carrera-planner

[![tests](https://github.com/TrueKenji/carrera-planner/actions/workflows/tests.yml/badge.svg)](https://github.com/TrueKenji/carrera-planner/actions/workflows/tests.yml)

You have a box of Carrera GO!!! track pieces. This tool finds closed courses that use as many of them as
possible, and draws a numbered plan for building the best ones. It never asks for pieces you don't have: if
not everything fits, it leaves pieces out and tells you which.

<img src="examples/02-looping/result/course-with-looping.svg" width="70%" alt="Course with looping">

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

It prints an overview and saves each course in the folder `courses`: a drawing (`.svg`, opens in any
browser) and the build list (`.txt`).

### Which courses you get

1. If all your pieces fit into one course: every course that uses them all.
2. Otherwise, pieces are left out until it works. You get every course with that highest possible number of
   pieces, grouped by what is left over.
3. If none of these contains every kind of piece you have, you also get the largest course that does, as
   `course-with-every-kind`.
4. If there is no such course at all, you get the largest course for each missing kind, for example
   `course-with-looping`.

Each line of your list is one kind of piece. Courses that are basically the same are shown once: rotated,
mirrored, driven the other way round, or with neighbouring straights swapped.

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
| [02-looping](examples/02-looping) | the same plus a looping | 7 courses with 14 parts without the looping, and one with 13 parts that has it |

<img src="examples/01-crossing/result/course-1.svg" width="60%" alt="Course with crossing">

## Rules

- Only pieces from your list are used. What does not fit is left out and listed as "left over".
- A crossing is always driven both ways, or left out.
- A looping needs 342 mm of straight track before it, otherwise cars are too slow (see `--run-up`). Courses
  with straight track after it are preferred. If a curve follows directly, the build list warns you.
- The course has to close exactly, and no pieces may overlap.

## Customization

| Option | Meaning | Default |
|---|---|---|
| `-o`, `--output` | folder for the results; results of an earlier run in it are replaced | `courses` |
| `-n`, `--max` | number of courses to save for each set of left-over pieces | 100 |
| `--run-up` | plain straight needed before the looping, in mm | 342 |
| `--run-out` | plain straight needed after the looping, in mm | 0 |
| `--time-limit` | stop each search after this many seconds | 60 |

If cars don't make it through the looping, raise `--run-up`. With many pieces the search can hit the time
limit. It then shows the best courses found so far, and a higher limit may find better ones.

In the code:

- **Other straights:** add a line to `STRAIGHTS` in [pieces.py](src/carrera_planner/pieces.py). The length
  has to be a multiple of 57 mm.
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
