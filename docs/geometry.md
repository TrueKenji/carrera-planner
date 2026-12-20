# Track geometry

All pieces fit on a grid of 57 mm, half a track width. The code calls this one *unit*.

| Piece | Size | Units | Where the number comes from |
|---|---|---|---|
| Track width | 114 mm | 2 | measured in the drawing of manual [1] |
| Long straight | 342 mm | 6 | shop listings, e.g. [2] |
| Two-third straight | 228 mm | 4 | calculated from its name |
| Half straight | 171 mm | 3 | shop listing [2] |
| One-third straight | 114 mm | 2 | looping instructions [3] |
| 90° curve (1/90) | radius 171 mm to the middle of the track | 3 | outside diameter of about 457 mm [4], and measured in [1] |
| Crossing 61616 | 342 × 114 mm | 6 × 2 | length from [5], width from its photo and from [1] |
| Looping 61613 / 61661 | adds no length, shifts the track 114 mm sideways | 0 × 2 | measured in [1], shown in [3] |
| Looping ring | 342 mm across, 1136 mm driven | | measured in [1], driven length from [3] |

## The looping

Each lane has its own ring. The track leaves the rings right beside the point where it entered them, one
track width further left or right. The ring reaches 171 mm ahead of and behind that point. The planner keeps
this area free, plus 57 mm at each end for the supports.

## How the search works

Curves, crossing and looping give a course its shape, and there are far fewer shapes than courses: 48 for ten
curves and a crossing. So the planner goes through the shapes and spreads the straights over each of them. Most
shapes are ruled out in advance, because a track that closes without meeting itself turns by exactly 360°. A
crossing splits the course into two such tracks. With very many curves, a random sample of the shapes is used.

If a shape has up to 50 courses that are quick to find, all are listed. Otherwise the planner takes two for each
gap between the curves: one with the longest straight it finds there, and one with the straights spread at random.
The long straights alone would give only long and narrow courses.

Two courses are compared by the share of the lap on which they head in different directions, after turning,
mirroring and shifting them until they match as well as possible. If the crossing divides the laps differently,
half of that difference is added: a small loop at the end catches the eye, but is only a short part of the lap.

## How well does it match reality?

Carrera's manual [1] shows a layout with a looping and a crossing. Rebuilt with the sizes above, it closes
exactly. This is one of the tests. Its calculated size, 182 × 125 cm, matches the drawing but is 3–4 % larger
than the 175 × 122 cm printed beside it. Allow a few centimetres of spare room.

The courses are checked by calculation. They have not been built with real track.

## Sources

1. [Carrera GO!!! manual 20062595](https://www.carreraslots.com/Merchant5/graphics/00000001/manual%2062595.pdf)
2. [Rennbahnshop, GO!!! track pieces](https://www.rennbahnshop.ch/en/carrera-go/carrera-go-rails/carrera-go-intersection.html)
3. [Looping instructions, Slotcardatenbank](https://slotcardatenbank.de/set/61613_616.html)
4. [1/90 curve, Hobbyco](https://hobbyco.com.au/products/curve-track-1-90-2-pieces)
5. [Crossing 61616, Slot Car-Union](https://www.slotcar-union.com/en/straights/624-carrera-go-61616-junction-4007486616165.html)
