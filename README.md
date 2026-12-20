# carrera-planner

[![tests](https://github.com/TrueKenji/carrera-planner/actions/workflows/tests.yml/badge.svg)](https://github.com/TrueKenji/carrera-planner/actions/workflows/tests.yml)

You have a box of Carrera GO!!! track pieces. This tool finds closed courses that use as many of them as
possible, and draws a numbered plan for building the best ones.

![Course with looping and crossing](examples/02-looping-and-crossing/result/course-1.svg)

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
2x one third
1x crossing
10x 90 degree curves
1x looping
```

Then run:

```
python -m carrera_planner pieces.txt
```

It prints the build list of the best course and saves the best three in the folder `courses`: a drawing
(`.svg`, opens in any browser) and the build list (`.txt`).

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
| [01-crossing](examples/01-crossing) | 10 curves, 3 straights, crossing | all 14 parts, both lanes equally long |
| [02-looping-and-crossing](examples/02-looping-and-crossing) | the same plus a looping and a second one-third straight | all 16 parts, both lanes equally long |

<img src="examples/01-crossing/result/course-1.svg" width="60%" alt="Course with crossing">

## Rules

- A crossing is always driven both ways. If that is not possible, it is left out.
- A looping needs straight track before and after it (see `--run-up` and `--run-out`). If there is not enough,
  it is left out. One more straight often helps: without the second one-third straight, the looping in the
  second example does not fit.
- The course has to close exactly, and no pieces may overlap.

## Customization

| Option | Meaning | Default |
|---|---|---|
| `-o`, `--output` | folder for the results; files from an earlier run are overwritten | `courses` |
| `-n`, `--top` | number of courses to save | 3 |
| `--run-up` | plain straight needed before the looping, in mm | 342 |
| `--run-out` | plain straight needed after the looping, in mm | 114 |
| `--time-limit` | stop searching after this many seconds | 60 |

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
`python -m carrera_planner examples/01-crossing/pieces.txt -o examples/01-crossing/result -n 1`.

## License

[MIT](LICENSE). This is a private hobby project and is not affiliated with Carrera. Carrera and Carrera GO!!!
are trademarks of their owners.
