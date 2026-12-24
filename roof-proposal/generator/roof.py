"""Roof geometry over plan v18, centimetres: faces, hips, valleys, ridges and quantities for each variant in config.yaml."""
import math
from pathlib import Path

import yaml
from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, unary_union

C = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text())
R = C["roof"]
S, Z0 = R["slope"], R["eave_level"]
COVERED = Polygon(C["covered"])
SIDES = {"W": (-1, 0), "E": (1, 0), "S": (0, -1), "N": (0, 1)}
parts = lambda g, kind="Polygon": [p for p in getattr(g, "geoms", [g]) if p.geom_type == kind and not p.is_empty]
mitre = lambda g, d: g.buffer(d, join_style="mitre", mitre_limit=10)


def slopes(outline):
    """One plane per outline edge, all rising at the same rate: {(side, edge coordinate): area}. Exact between the depths where the shrinking outline changes shape."""
    xs, ys = ({round(p[i], 3) for p in outline.exterior.coords} for i in (0, 1))
    depths = sorted({0.0} | {abs(a - b) / 2 for v in (xs, ys) for a in v for b in v})
    faces = {}

    def edges(d):
        out = []
        for p in parts(mitre(outline, -d)):
            c = list(p.simplify(1e-7).exterior.coords)[:-1]
            c = c if Polygon(c).exterior.is_ccw else c[::-1]
            for a, b in zip(c, c[1:] + c[:1]):
                side = ("S" if b[0] > a[0] else "N") if abs(a[1] - b[1]) < abs(a[0] - b[0]) else ("E" if b[1] > a[1] else "W")
                i = 1 if side in "SN" else 0
                out.append(((side, round(a[i] + SIDES[side][i] * d, 1)), a, b))
        return out
    for d0, d1 in zip(depths, depths[1:]):
        # GEOS drops corners next to a collapse, so sample at a quarter and three quarters and extend to both ends
        low, high = edges(d0 + (d1 - d0) / 4), edges(d1 - (d1 - d0) / 4)
        at = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        for key, a, b in low:
            for k, q, r in high:
                if k == key and Polygon([a, b, r, q]).buffer(.1).contains(LineString([q, r])) and abs(abs(a[0] - q[0]) - abs(a[1] - q[1])) < .01:
                    faces.setdefault(key, []).append(Polygon([at(a, q, -.5), at(b, r, -.5), at(b, r, 1.5), at(a, q, 1.5)]))
    return {k: set_precision(mitre(unary_union([mitre(q, .01) for q in v]), -.01), .1) for k, v in faces.items()}


def plane(key, z0=Z0):
    side, c = key
    i = 1 if side in "SN" else 0
    return lambda x, y: z0 + S * (c - (x, y)[i]) * SIDES[side][i]


def build(eave, shape, fill=(), gable=None, level=Z0, bare=(), **_):
    plane = lambda key: globals()["plane"](key, level)
    covered = COVERED.difference(unary_union([box(*b) for b in bare])) if bare else COVERED
    follow = mitre(unary_union([covered] + [box(*b) for b in fill]), eave)
    outline = box(*follow.bounds) if shape == "straight" else follow
    faces = slopes(box(*follow.bounds) if shape in ("cut", "straight") else follow)
    keys = list(faces)
    lines = {"ridges": [], "hips": [], "valleys": []}
    for i, k in enumerate(keys):
        for m in keys[i + 1:]:
            shared = mitre(faces[k], .3).intersection(mitre(faces[m], .3))
            for g in parts(shared):
                x0, y0, x1, y1 = g.bounds
                if max(x1 - x0, y1 - y0) < 5: continue
                w, h = x1 - x0, y1 - y0
                if min(w, h) < 2:
                    ln = LineString([(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)] if w > h else [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)])
                    kind = "ridges"
                else:
                    diagonals = [LineString([(x0, y0), (x1, y1)]), LineString([(x0, y1), (x1, y0)])]
                    ln = min(diagonals, key=lambda q: q.hausdorff_distance(g))
                    mid = ln.interpolate(.5, normalized=True)
                    inside = next(p for p in (mid.x - 3, mid.x + 3) if faces[k].contains(Point(p, mid.y)) or faces[m].contains(Point(p, mid.y)))
                    own, other = (k, m) if faces[k].contains(Point(inside, mid.y)) else (m, k)
                    kind = "hips" if plane(own)(inside, mid.y) < plane(other)(inside, mid.y) else "valleys"
                corners = [v for f in (faces[k], faces[m]) for v in f.exterior.coords]
                ln = LineString([min(corners, key=lambda v: math.dist(v, p)) for p in ln.coords]).intersection(outline)
                if ln.length > 1: lines[kind].append(ln)
    ridges = lines["ridges"]
    cut = [(k, p) for k, f in faces.items() for p in parts(f.intersection(outline))]
    if gable:
        lo, hi = gable
        x, mid = outline.bounds[2], (lo + hi) / 2
        apex, crown = (x - (hi - lo) / 2, mid), (x, mid)
        wing = {("S", lo): Polygon([(x, lo), crown, apex]), ("N", hi): Polygon([(x, hi), apex, crown])}
        cut = [(k, q) for k, p in cut for q in parts(p.difference(unary_union(list(wing.values()))))] + list(wing.items())
        ridges.append(LineString([apex, crown])); lines["valleys"] += [LineString([(x, lo), apex]), LineString([(x, hi), apex])]
    top = max(plane(k)(x, y) for k, p in cut for x, y in p.exterior.coords)
    rim = []
    for k, p in cut:
        c = list(p.exterior.coords)
        for a, b in zip(c, c[1:]):
            if math.dist(a, b) > 1 and outline.exterior.buffer(.2).contains(LineString([a, b])): rim.append((a, b, plane(k)(*a), plane(k)(*b)))
    slant = lambda ls: sum(g.length for g in ls) * math.hypot(1, S / math.sqrt(2)) / 100
    q = dict(ridge=sum(g.length for g in ridges) / 100, ridges=len(ridges), hips=slant(lines["hips"]), valleys=slant(lines["valleys"]), top=top / 100,
             plan_area=outline.area / 1e4, tile_area=outline.area / 1e4 * math.hypot(1, S),
             gutter=sum(math.dist(a, b) for a, b, h, j in rim if abs(h - j) < .5) / 100,
             rake=sum(math.hypot(math.dist(a, b), h - j) for a, b, h, j in rim if abs(h - j) >= .5) / 100)
    assert abs(sum(p.area for _, p in cut) - outline.area) < 60, "faces do not cover the roof"
    assert abs(sum(math.dist(a, b) for a, b, *_ in rim) - outline.length) < 40
    return dict(eave=eave, shape=shape, covered=covered, eaves=outline, faces=cut, z0=level, ridges=ridges, hips=lines["hips"], valleys=lines["valleys"], top=top, rim=rim, q=q)


VARIANTS = {n: {**v, **build(**v)} for n, v in C["variants"].items()}

if __name__ == "__main__":
    for n, v in VARIANTS.items():
        print(n, {k: round(x, 2) for k, x in v["q"].items()})
        for kind in ("ridges", "valleys", "hips"): print("  ", kind, [[tuple(p) for p in g.coords] for g in v[kind]])
        print("   rim", sorted({(round(a), round(b)) for *_, a, b in v["rim"]}))
