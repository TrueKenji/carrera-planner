"""The track pieces: their sizes, and reading a piece list such as ``10x 90 degree curve``.

All sizes are whole multiples of UNIT_MM (half a track width). To add another straight, add one
line to STRAIGHTS; everything else picks it up from there. See docs/geometry.md for the sources.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

UNIT_MM = 57
TRACK_WIDTH = 2  # 114 mm
CURVE_RADIUS = 3  # 171 mm to the middle of the track
CROSSING_LONG, CROSSING_SHORT = 6, 2  # 342 x 114 mm
LOOP_REACH = 3  # the ring reaches 171 mm either way from its joint
LOOP_SUPPORT = 1  # 57 mm kept free beyond each end of the ring for its feet
LOOP_DRIVEN_MM = 1136  # distance driven inside the ring
LOOP_RUN_UP_MM = 342  # plain straight required directly before the looping: one long straight or shorter ones
LOOP_RUN_OUT_MM = 114  # ... and directly after it


@dataclass(frozen=True)
class Straight:
    key: str
    name: str
    length: int  # in units of UNIT_MM
    color: str
    aliases: tuple[str, ...] = ()


STRAIGHTS = {
    s.key: s
    for s in (
        Straight("S342", "long straight", 6, "#d1495b", ("long", "full", "standard", "342 mm")),
        Straight("S228", "two-third straight", 4, "#e08a2e", ("two third", "2/3", "228 mm")),
        Straight("S171", "half straight", 3, "#9b6bb3", ("half", "1/2", "171 mm")),
        Straight("S114", "one-third straight", 2, "#e6c229", ("one third", "1/3", "114 mm")),
    )
}

_OTHER_ALIASES = {
    "curves": ("curve", "90 degree curve", "90 curve", "1/90 curve", "90 degree"),
    "crossing": ("crossing", "junction", "intersection"),
    "looping": ("looping", "loop"),
}


CATEGORY_NAMES = {"C": "curve", "X": "crossing", "O": "looping", **{k: s.name for k, s in STRAIGHTS.items()}}


class PieceListError(ValueError):
    """The piece list contains something that cannot be used."""


@dataclass(frozen=True)
class Inventory:
    curves: int = 0
    straights: dict[str, int] = field(default_factory=dict)
    crossing: bool = False
    looping: bool = False

    @property
    def parts(self) -> int:
        return self.curves + sum(self.straights.values()) + self.crossing + self.looping

    @property
    def categories(self) -> frozenset[str]:
        """The kinds of pieces in here, one per line of a piece list: ``C``, ``X``, ``O`` and keys of STRAIGHTS."""
        others = {"C": self.curves, "X": self.crossing, "O": self.looping}
        return frozenset(k for k, n in {**others, **self.straights}.items() if n)

    def without(self, used: Inventory) -> Inventory:
        """What is left over after building something from these pieces."""
        return Inventory(
            self.curves - used.curves,
            {k: n - used.straights.get(k, 0) for k, n in self.straights.items() if n > used.straights.get(k, 0)},
            self.crossing and not used.crossing,
            self.looping and not used.looping,
        )

    def __str__(self) -> str:
        counts = [(self.looping, "looping"), (self.crossing, "crossing"), (self.curves, "curve")]
        counts += [(n, STRAIGHTS[k].name) for k, n in self.straights.items()]
        return ", ".join(f"{int(n)}x {name}" for n, name in counts if n) or "nothing"


def _normalise(name: str) -> str:
    name = name.lower().replace("°", " degree ").replace("-", " ")
    name = re.sub(r"(\d)\s*mm\b", r"\1 mm", name)
    words = [w.rstrip("s") for w in name.split()]
    return " ".join(w for w in words if w not in ("straight", "piece", "track", "set"))


_LOOKUP = {_normalise(a): s.key for s in STRAIGHTS.values() for a in (s.name, *s.aliases)}
_LOOKUP |= {_normalise(a): kind for kind, aliases in _OTHER_ALIASES.items() for a in aliases}


def parse_piece_list(text: str) -> Inventory:
    """Read lines like ``10x 90 degree curves``. Blank lines and ``# comments`` are ignored."""
    count: dict[str, int] = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"(\d+)\s*[x×*]?\s+(.+)", line, re.IGNORECASE)
        if not match:
            raise PieceListError(f"line {number}: expected e.g. '2x long straight', got '{line}'")
        key = _LOOKUP.get(_normalise(match[2]))
        if key is None:
            known = ", ".join([s.name for s in STRAIGHTS.values()] + ["90 degree curve", "crossing", "looping"])
            raise PieceListError(f"line {number}: unknown piece '{match[2]}'. Known pieces: {known}")
        count[key] = count.get(key, 0) + int(match[1])
    for single in ("crossing", "looping"):
        if count.get(single, 0) > 1:
            raise PieceListError(f"at most one {single} is supported")
    return Inventory(
        curves=count.get("curves", 0),
        straights={k: count[k] for k in STRAIGHTS if count.get(k)},
        crossing=bool(count.get("crossing")),
        looping=bool(count.get("looping")),
    )
