"""Writes example_map.geojson: a made-up map for the made-up vote in example_results.csv, for trying the map and the
3D map. It is no real place: it is a rectangle of open sea in the North Atlantic, cut into 590 areas, small ones in two
"towns" and large ones around them. Ten polls (P591 to P600) are left with no area, as advance and mobile polls have none.

Run it again and it writes the same file: the random numbers start from a fixed seed.
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).parent
rng = random.Random(20261204)
POLLS, OFF_MAP = 600, 10
WEST, SOUTH, WIDE, TALL = -30.6, 40.0, 0.6, 0.4                # degrees: about 51 km by 44 km
TOWNS = [(0.34, 0.58, 0.10, 1.0), (0.78, 0.26, 0.06, 0.5)]     # where voters are: x, y, how far it spreads, how big


def crowd(x, y):
    """How many voters live around a spot, so that areas come out small in town and large outside it."""
    return 0.02 + sum(size * 2.718 ** (-((x - tx) ** 2 + (y - ty) ** 2) / (2 * spread ** 2)) for tx, ty, spread, size in TOWNS)


cells = [(0.0, 0.0, 1.0, 1.0)]
while len(cells) < POLLS - OFF_MAP:                            # cut the fullest area in two, across its longer side
    cells.sort(key=lambda c: (c[2] - c[0]) * (c[3] - c[1]) * crowd((c[0] + c[2]) / 2, (c[1] + c[3]) / 2))
    x0, y0, x1, y1 = cells.pop()
    cut = rng.uniform(0.4, 0.6)
    if (x1 - x0) * WIDE >= (y1 - y0) * TALL:
        xm = x0 + (x1 - x0) * cut
        cells += [(x0, y0, xm, y1), (xm, y0, x1, y1)]
    else:
        ym = y0 + (y1 - y0) * cut
        cells += [(x0, y0, x1, ym), (x0, ym, x1, y1)]

cells.sort()
order = list(range(1, POLLS - OFF_MAP + 1))
rng.shuffle(order)                                             # so that neighbouring polls are not neighbouring numbers
features = []
for (x0, y0, x1, y1), p in sorted(zip(cells, order), key=lambda pair: pair[1]):
    w, s, e, n = (round(v, 5) for v in (WEST + x0 * WIDE, SOUTH + y0 * TALL, WEST + x1 * WIDE, SOUTH + y1 * TALL))
    features.append({"type": "Feature", "properties": {"POLL": f"P{p:03d}", "NAME": f"Made-up poll {p}"},
                     "geometry": {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}})

text = json.dumps({"type": "FeatureCollection", "name": "made_up_areas", "features": features}, separators=(",", ":"))
(HERE / "example_map.geojson").write_text(text.replace('{"type":"Feature"', '\n{"type":"Feature"') + "\n", encoding="utf-8")
print(f"wrote example_map.geojson ({len(features)} areas for {POLLS} polls; {OFF_MAP} polls have no area)")
