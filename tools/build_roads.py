"""site/geo/roads.json from the Census TIGER primary and secondary roads file for Texas (public domain).

usage: python3 tools/build_roads.py tl_2024_48_prisecroads.zip
"""
import json
import sys
from pathlib import Path

import shapefile

OUT = Path(__file__).resolve().parents[1] / "site" / "geo" / "roads.json"
TOLERANCE = 0.00018  # about 20 m


def simplify(pts):
    keep, stack = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        length = (dx * dx + dy * dy) ** 0.5
        worst, at = 0.0, None
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * (x - x1) - dx * (y - y1)) / length if length else ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
            if d > worst:
                worst, at = d, i
        if worst > TOLERANCE:
            keep.add(at)
            stack += [(a, at), (at, b)]
    return [[round(pts[i][0], 4), round(pts[i][1], 4)] for i in sorted(keep)]


lines = []
for shape in shapefile.Reader(sys.argv[1]).iterShapes():
    ends = list(shape.parts[1:]) + [len(shape.points)]
    lines += [simplify(shape.points[a:b]) for a, b in zip(shape.parts, ends) if b - a > 1]
OUT.write_text(json.dumps({"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {}, "geometry": {"type": "MultiLineString", "coordinates": lines}}]}, separators=(",", ":")))
print(f"{len(lines)} road segments, {OUT.stat().st_size / 1e6:.1f} MB")
