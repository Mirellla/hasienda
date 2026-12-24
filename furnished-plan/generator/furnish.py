"""Draws the furniture from layout.yaml on a house plan DXF and checks that it fits.

furnish.py PLAN.dxf OUT_DIR    writes PLAN-furnished.dxf, .pdf (A3, 1:100) and .png
"""
import math, sys
from pathlib import Path

import ezdxf, pymupdf as fitz, yaml
from ezdxf import bbox
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, pymupdf
from ezdxf.enums import TextEntityAlignment as TA
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
L = yaml.safe_load(Path(__file__).with_name("layout.yaml").read_text())
NAME = f"{SRC.stem}-furnished"
WIDTH = L["passage"]
OUTLINE = {"parapet": "TERRACES_STEPS", "post": "FURNITURE"}  # parts of the building, by the layer they are drawn on
doc = ezdxf.readfile(SRC)
m = doc.modelspace()
for name, color, weight in (("FURNITURE", 33, 15), ("WALKING_SPACE", 94, 13), ("TIGHT_PASSAGES", 1, 25)):
    doc.layers.add(name, color=color, lineweight=weight)
doc.layers.get("DIMENSIONS_INSIDE").off()


def polys(layer):
    return [Polygon(e.get_points("xy")) for e in m.query(f'LWPOLYLINE[layer=="{layer}"]') if e.closed]


def text(s, x, y, h, layer, rot=0):
    return m.add_text(s, height=h, rotation=rot, dxfattribs={"layer": layer, "style": "PLAN"}).set_placement((x, y), align=TA.MIDDLE_CENTER)


def rect(x0, y0, x1, y1):
    m.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": "FURNITURE"})


def line(a, b, layer="FURNITURE"):
    m.add_line(a, b, dxfattribs={"layer": layer})


def symbol(kind, b, face, named):
    """Draws a piece in its own frame: u along the front, v from the back (0) to the front (d)."""
    x0, y0, x1, y1 = b
    w, d = (x1 - x0, y1 - y0) if face in "NS" else (y1 - y0, x1 - x0)
    at = {"S": lambda u, v: (x0 + u, y1 - v), "N": lambda u, v: (x0 + u, y0 + v),
          "E": lambda u, v: (x0 + v, y0 + u), "W": lambda u, v: (x1 - v, y0 + u)}[face]
    part = lambda u0, v0, u1, v1: rect(*[f(p) for f in (min, max) for p in zip(at(u0, v0), at(u1, v1))])
    if kind in ("round", "stool"):
        m.add_circle(((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0) / 2, dxfattribs={"layer": "FURNITURE"})
        return
    if kind in OUTLINE:
        m.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": OUTLINE[kind]})
        return
    if kind == "fireplace":
        m.add_lwpolyline([at(*q) for q in ((0, 0), (0, d - 10), (15, d), (w - 15, d), (w, d - 10), (w, 0))], close=True, dxfattribs={"layer": "FURNITURE"})
        return
    if kind == "swing":
        for u in (0, w):
            line(at(u, 0), at(u, d))
        line(at(0, d / 2), at(w, d / 2))
        part(15, 30, w - 15, 95)
        part(15, 30, w - 15, 42)
        return
    rect(*b)
    if kind == "bed":
        n = 1 if w < 140 else 2
        for i in range(n):
            part(w / n * i + 10, 12, w / n * (i + 1) - 10, 52)
        line(at(0, 65), at(w, 65))
    elif kind == "chair":
        part(0, 0, w, 6)
    elif kind in ("sofa", "armchair"):
        part(0, 0, w, 20)
        part(0, 20, 15, d)
        part(w - 15, 20, w, d)
        if kind == "sofa" and not named:
            line(at(w / 2, 20), at(w / 2, d))
    elif kind == "hob":
        for u in (.27, .73):
            for v in (.26, .74):
                m.add_circle(at(w * u, d * v), 8, dxfattribs={"layer": "FURNITURE"})
    elif kind == "sink":
        wide = x1 - x0 > y1 - y0
        rect(x0 + 5, y0 + 5, *((x0 + 40, y1 - 5) if wide else (x1 - 5, y0 + 40)))
        m.add_circle((x0 + 58, (y0 + y1) / 2) if wide else ((x0 + x1) / 2, y0 + 58), 3, dxfattribs={"layer": "FURNITURE"})
    elif kind == "car":
        line((x0 + 15, y0 + 125), (x1 - 15, y0 + 125))
        line((x0 + 5, y0 + 105), (x1 - 5, y0 + 105))
        rect(x0 + 15, y0 + 165, x1 - 15, y1 - 60)


def hangers(b, gap):
    """Rail and hangers along the wardrobe, broken where its label stands."""
    x0, y0, x1, y1 = b
    tall = y1 - y0 > x1 - x0
    lo, hi, c, r = (y0, y1, (x0 + x1) / 2, (x1 - x0) / 2 - 12) if tall else (x0, x1, (y0 + y1) / 2, (y1 - y0) / 2 - 12)
    p = (lambda a, q: (q, a)) if tall else (lambda a, q: (a, q))
    mid = (lo + hi) / 2
    for a, z in ((lo, mid - gap), (mid + gap, hi)):
        line(p(a, c), p(z, c))
        for i in range(int((z - a) // 10) + 1):
            if lo < a + 10 * i < hi:
                line(p(a + 10 * i, c - r), p(a + 10 * i, c + r))


def size_of(e):
    b = bbox.extents([e])
    return box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)


# ---- the plan underneath
walls = unary_union(polys("WALLS"))
windows = polys("WINDOWS")
swings = []
for a in m.query('ARC[layer=="DOORS"]'):
    c, r, s = a.dxf.center, a.dxf.radius, a.dxf.start_angle
    swings.append(Polygon([(c.x, c.y)] + [(c.x + r * math.cos(math.radians(s + t)), c.y + r * math.sin(math.radians(s + t))) for t in range(0, 91, 5)]))
for q in L["replaced"]:
    for e in list(m.query('LWPOLYLINE[layer=="FIXTURES"]')) + list(m.query('TEXT[layer=="ROOM_TEXT"]')):
        if (size_of(e).buffer(1) if e.dxftype() == "TEXT" else Polygon(e.get_points("xy"))).buffer(25 if e.dxftype() == "TEXT" else 0).contains(Point(q)):
            m.delete_entity(e)
fixtures = []
for e in m.query('*[layer=="FIXTURES"]'):
    if e.dxftype() == "LWPOLYLINE":
        fixtures.append(Polygon(e.get_points("xy")))
    elif e.dxftype() == "ELLIPSE":
        fixtures.append(Polygon([(p.x, p.y) for p in e.flattening(.5)]))
    elif e.dxftype() == "CIRCLE":
        fixtures.append(Point(e.dxf.center.x, e.dxf.center.y).buffer(e.dxf.radius))
    elif e.dxftype() == "LINE":
        fixtures.append(LineString([e.dxf.start.vec2, e.dxf.end.vec2]).buffer(.5, cap_style="flat"))
steps = [Point(a.dxf.center.x, a.dxf.center.y).buffer(a.dxf.radius) for a in m.query('ARC[layer=="TERRACES_STEPS"]')]
steps = [s.intersection(box(*b)) for s in steps for b in L["rooms"]["garage"]["rects"]]
fixed = unary_union([walls, *fixtures, *steps])

# ---- words
for e in list(m.query('TEXT[layer=="WINDOWS"]')):
    m.delete_entity(e)
words = list(m.query('TEXT[layer=="ROOM_TEXT"]')) + list(m.query('TEXT[layer=="CHIMNEY"]'))
num = lambda v: f"{v:.2f}".replace(".", ",")
errors = []
for key, r in L["rooms"].items():
    mine = [e for e in words if e.dxf.text == f"{num(r['area'])} м²"]
    if len(mine) != 1:
        errors.append(f"{key}: the plan has {len(mine)} rooms of {num(r['area'])} м²")
        continue
    if "label" in r:
        head = min((e for e in words if e.dxf.text == r["name"]), key=lambda e: e.dxf.insert.distance(mine[0].dxf.insert))
        shift = ezdxf.math.Vec3(*r["label"]) - head.dxf.insert
        i = words.index(head)
        group = [head, mine[0]] + [e for e in words[i:i + 3] if e.dxf.text.startswith("+")]
        for e in group:
            e.translate(*shift)
for s, old, new in L["move_text"]:
    e = next(e for e in words if e.dxf.text == s and e.dxf.insert.distance((*old, 0)) < 1)
    e.translate(new[0] - old[0], new[1] - old[1], 0)
for s, x, y, h, rot in L["add_text"]:
    text(s, x, y, h, "ROOM_TEXT", rot)
titles = sorted((e for e in words if e.dxf.insert.y > 2380 and len(e.dxf.text) > 1), key=lambda e: -e.dxf.insert.y)
titles[0].dxf.text = L["title"]
subtitles = titles[1:]

# ---- furniture
pieces = {}
for f in L["furniture"]:
    b = f["box"]
    w, h = b[2] - b[0], b[3] - b[1]
    symbol(f["type"], b, f.get("face", "S"), "name" in f)
    gap = 0
    if "name" in f:
        size = f.get("size", f"{max(w, h):g}/{min(w, h):g}")
        s = f["name"] if w == h or not size else f"{f['name']} {size}"
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if f["type"] in ("bed", "sofa"):
            dx, dy = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}[f["face"]]
            k = 32 if f["type"] == "bed" else 10
            cx, cy = cx + dx * k, cy + dy * k
        if f["type"] == "fireplace":
            cy = b[3] + 12
        elif f["type"] == "swing":
            cy = b[1] + 14
        rot = 90 if h > w else 0
        for height in (13, 12, 11, 10):
            t = text(s, cx, cy, height, "FURNITURE", rot)
            tb = size_of(t).bounds
            gap = max(tb[2] - tb[0], tb[3] - tb[1]) / 2 + 6
            if 2 * gap <= max(w, h) - (30 if f["type"] == "sofa" else 0) or height == 10:
                break
            m.delete_entity(t)
    if f["type"] == "wardrobe":
        hangers(b, gap)
    shape = Point((b[0] + b[2]) / 2, (b[1] + b[3]) / 2).buffer(w / 2) if f["type"] in ("round", "stool") else box(*b)
    pieces.setdefault(f["room"], []).append((f, shape))

# ---- does it fit
tight = []
for key, r in L["rooms"].items():
    area = unary_union([box(*b) for b in r["rects"]])
    who = lambda f: f"{key}: {f['type']} {f.get('name', '')} {f['box']}"
    mine = pieces.get(key, [])
    for i, (f, s) in enumerate(mine):
        if s.difference(area).area > .01 or s.intersection(fixed).area > .01:
            errors.append(who(f) + " runs into a wall or a fixture")
        if any(s.intersection(d).area > .01 for d in swings):
            errors.append(who(f) + " stands in a door's swing")
        if not (f.get("movable") or f.get("under_window")) and key not in ("garage", "storage", "terrace", "veranda"):
            zone = [w.buffer(L["window_zone"], cap_style="flat", join_style="mitre").intersection(area) for w in windows]
            zone = [z.intersection(box(w.bounds[0] - 60, w.bounds[1], w.bounds[2] + 60, w.bounds[3]) if w.bounds[3] - w.bounds[1] > 30 else
                                   box(w.bounds[0], w.bounds[1] - 60, w.bounds[2], w.bounds[3] + 60)) for z, w in zip(zone, windows)]
            if any(s.intersection(z).area > .01 for z in zone):
                errors.append(who(f) + " stands in front of a window")
        for g, q in mine[i + 1:]:
            pair = {f["type"], g["type"]}
            if s.intersection(q).area > .01 and not pair <= OUTLINE.keys() and not pair & {"chair", "stool"} and not (f.get("inset") or g.get("inset")):
                errors.append(who(f) + " overlaps " + who(g))

groups = [[k] + [j for j, q in L["rooms"].items() if q.get("joins") == k] for k, r in L["rooms"].items() if "joins" not in r]
for group in groups:
    area = unary_union([box(*b).buffer(.01, join_style="mitre") for k in group for b in L["rooms"][k]["rects"]])
    things = [(f, s) for k in group for f, s in pieces.get(k, [])]
    free = area.difference(unary_union([fixed] + [s for _, s in things]))
    doors = [Point(d) for k in group for d in L["rooms"][k]["doors"]]
    lane = free.buffer(-WIDTH / 2 + .1)
    parts = list(getattr(lane, "geoms", [lane]))
    reach = min(parts, key=lambda p: p.distance(doors[0]))
    for d in doors:
        if reach.distance(d) > WIDTH / 2 + 1:
            errors.append(f"{group[0]}: no {WIDTH} cm way to the door at {d.x:g},{d.y:g}")
    for f, s in things:
        if reach.distance(s) > WIDTH / 2 + 1 and not f.get("inset") and f["type"] not in OUTLINE:
            tight.append((group[0], f["type"], f.get("name", ""), f["box"], round(reach.distance(s) - WIDTH / 2)))
    for s in unary_union([q.buffer(.6) for q in fixtures]).geoms:
        if area.contains(s.centroid) and reach.distance(s) > WIDTH / 2 + 1:
            tight.append((group[0], "fixture", "", [round(v) for v in s.bounds], round(reach.distance(s) - WIDTH / 2)))

# ---- free widths
red = 0
for key, x, y, way in L["measures"]:
    keys = [g for g in groups if key in g]
    keys = keys[0] if keys else [key]
    rects = [b for k in keys for b in (L["rooms"][k]["rects"] if k in L["rooms"] else L["passages"][k])]
    free = unary_union([box(*b).buffer(.01, join_style="mitre") for b in rects]).difference(
        unary_union([fixed] + [s for k in keys for _, s in pieces.get(k, [])]))
    ray = LineString([(x - 2000, y), (x + 2000, y)] if way == "h" else [(x, y - 2000), (x, y + 2000)]).intersection(free)
    ray = next(g for g in getattr(ray, "geoms", [ray]) if g.distance(Point(x, y)) < .1)
    a, b = ray.coords[0], ray.coords[-1]
    v = math.floor(ray.length + .1)
    layer = "WALKING_SPACE" if v >= WIDTH else "TIGHT_PASSAGES"
    red += v < WIDTH
    line(a, b, layer)
    for q in (a, b):
        line((q[0] - 4, q[1] - 4), (q[0] + 4, q[1] + 4), layer)
    text(str(v), *((x, y + 9) if way == "h" else (x - 9, y)), 13, layer, 0 if way == "h" else 90)
    print(f"{key:9} {way} {v}")

subtitles[0].dxf.text = "Кафяво – мебели в реален размер. Зелено – свободна ширина в см." + (f" Червено – проход под {WIDTH} см." if red else "")
subtitles[1].dxf.text = "Мерено при затворени врати и прибрани столове. Вътрешните размери и прозорците са на листа с разпределението."

# ---- words over words
shown = [(e, size_of(e)) for e in m.query("TEXT")]
for i, (e, a) in enumerate(shown):
    for f, b in shown[i + 1:]:
        if a.intersection(b).area > 1:
            errors.append(f"text {e.dxf.text!r} lies on {f.dxf.text!r}")
    if e.dxf.layer != "FURNITURE":
        for f, s in (p for ps in pieces.values() for p in ps):
            if a.intersection(s).area > 1:
                errors.append(f"text {e.dxf.text!r} lies on {f['type']} {f['box']}")
    if e.dxf.layer in ("WALKING_SPACE", "TIGHT_PASSAGES"):
        continue
    for g in m.query('LINE[layer=="WALKING_SPACE"]'):
        if LineString([g.dxf.start.vec2, g.dxf.end.vec2]).intersection(a).length > 1:
            errors.append(f"text {e.dxf.text!r} is crossed by a width line at {g.dxf.start.x:.0f},{g.dxf.start.y:.0f}")

print("not reached by the passage (cm short):", *tight, sep="\n  ")
print("ERRORS", len(errors), *errors, sep="\n  ")
assert not doc.audit().has_errors

OUT.mkdir(parents=True, exist_ok=True)
doc.saveas(OUT / f"{NAME}.dxf")
be = pymupdf.PyMuPdfBackend()
cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.COLOR)
Frontend(RenderContext(doc), be, config=cfg).draw_layout(m)
page = layout.Page(297, 420, layout.Units.mm, margins=layout.Margins.all(10))
(OUT / f"{NAME}.pdf").write_bytes(be.get_pdf_bytes(page, settings=layout.Settings(fit_page=False, scale=0.1)))  # 1 cm as 0,1 mm: 1:100
fitz.open(OUT / f"{NAME}.pdf")[0].get_pixmap(dpi=170).save(OUT / f"{NAME}.png")
sys.exit(bool(errors))
