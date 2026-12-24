"""A3 sheets for one variant in config.yaml: 3D view, roof plan, facades. A variant with a plan number gets two dimensioned facade sheets, the others one and a comparison. Usage: drawings.py VARIANT OUT_DIR"""
import math
import sys
from functools import partial
from pathlib import Path

import ezdxf
from ezdxf import bbox
import pymupdf as fitz
import numpy as np
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
from ezdxf.enums import TextEntityAlignment as TA
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely import maximum_inscribed_circle
from shapely.ops import unary_union

import axes
import roof
from roof import C, S, SIDES, VARIANTS

ROOF, OUT = VARIANTS[sys.argv[1]], Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
R = {**roof.R, "fascia": ROOF.get("fascia", roof.R["fascia"])}
Z0 = ROOF["z0"]
plane = partial(roof.plane, z0=Z0)
COVERED = ROOF["covered"]
EAVES, RIM, Q, EAVE = ROOF["eaves"], ROOF["rim"], ROOF["q"], ROOF["eave"]
X0, Y0, X1, Y1 = EAVES.bounds
FLAT = ROOF["shape"] != "cut"
PLAN = C["plans"].get(ROOF.get("plan"), {})
C.update({k: v for k, v in PLAN.items() if k == "walls"})
if PLAN: C["openings"] = [PLAN["entrance"] if o[6] == "door" else o for o in C["openings"]]
IN_GARAGE = lambda *pts: bool(PLAN) and all(box(*PLAN["garage"]).covers(Point(p)) for p in pts)
COL = C["colors"]
WALLS = Polygon(C["walls"])
num = lambda v, n=2: f"{v:.{n}f}".replace(".", ",")
level = lambda cm: f"+{num(cm / 100)}"
polys = lambda g: [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-6]
lines_of = lambda g: [p for p in getattr(g, "geoms", [g]) if p.geom_type == "LineString" and p.length > 1e-6]

LAYERS = {"WALLS": (8, 18), "FILL": (7, 5), "TILES": (7, 5), "OUTLINE": (7, 25), "EAVES": (7, 50), "RIDGE": (1, 70), "HIPS": (7, 35), "VALLEYS": (5, 50),
          "CHIMNEY": (1, 25), "VERANDA": (3, 18), "DIMENSIONS": (7, 9), "LEVELS": (5, 13), "TEXT": (7, 13)}


class Sheet:
    def __init__(self):
        self.doc = ezdxf.new("R2010", setup=True)
        self.doc.units = 5
        self.doc.styles.add("PLAN", font="DejaVuSans.ttf")
        for n, (c, w) in LAYERS.items(): self.doc.layers.add(n, color=c, lineweight=w)
        self.doc.layers.get("WALLS").dxf.linetype = "DASHED"
        self.doc.layers.add("AXES", **axes.LAYER)
        self.doc.header["$LTSCALE"] = 20
        self.m = self.doc.modelspace()
        ds = self.doc.dimstyles.duplicate_entry("EZDXF", "PLAN")
        for k, v in dict(dimtxt=20, dimtsz=0, dimasz=9, dimexe=8, dimexo=12, dimgap=5, dimtad=1, dimdec=0, dimrnd=0, dimlfac=1, dimscale=1, dimlwd=9, dimlwe=9,
                         dimtxsty="PLAN", dimtih=0, dimtoh=0, dimzin=8, dimblk="ARCHTICK").items(): ds.dxf.set(k, v)

    def text(self, s, x, y, h=20, layer="TEXT", rot=0, align=TA.MIDDLE_CENTER, back=False):
        t = self.m.add_text(s, height=h, rotation=rot, dxfattribs={"layer": layer, "style": "PLAN"}).set_placement((x, y), align=align)
        if back:
            w = len(s) * h * .4
            p = affinity.rotate(box(x - w, y - h * .8, x + w, y + h * .8), rot, origin=(x, y))
            self.fill(p, (255, 255, 255)); self.m.delete_entity(t); self.text(s, x, y, h, layer, rot, align)

    def line(self, pts, layer, **kw): self.m.add_lwpolyline(pts, dxfattribs={"layer": layer, **kw})

    def outline(self, p, layer, **kw):
        for ring in (p.exterior, *p.interiors): self.m.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={"layer": layer, **kw})

    def fill(self, p, rgb):
        h = self.m.add_hatch(dxfattribs={"layer": "FILL"}); h.rgb = rgb
        for ring in (p.exterior, *p.interiors): h.paths.add_polyline_path(list(ring.coords)[:-1])

    def chain(self, pts, base, vertical=False, ext=0):
        for a, b in zip(pts, pts[1:]):
            p = [((ext, v) if vertical else (v, ext)) for v in (a, b)]
            d = self.m.add_linear_dim(base=(base, 0) if vertical else (0, base), p1=p[0], p2=p[1], angle=90 if vertical else 0, dimstyle="PLAN", dxfattribs={"layer": "DIMENSIONS"})
            if b - a <= 65: d.set_location((base - 32, (a + b) / 2) if vertical else ((a + b) / 2, base - 32), leader=False)
            d.render()

    def save(self, name, origin, w=2970, h=4200):
        """1 cm drawn as 0.1 mm on A3. origin is the lower left corner of the sheet in drawing units."""
        x, y = origin
        self.m.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs={"layer": "Defpoints"})
        self.doc.set_modelspace_vport(height=h + 100, center=(x + w / 2, y + h / 2))
        assert not self.doc.audit().has_errors
        self.doc.saveas(OUT / f"{name}.dxf")
        be = PyMuPdfBackend()
        cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.COLOR)
        Frontend(RenderContext(self.doc), be, config=cfg).draw_layout(self.m, filter_func=lambda e: e.dxf.layer != "Defpoints")

        b = bbox.extents(e for e in self.m if e.dxf.layer != "Defpoints")
        assert b.extmin.x >= x and b.extmin.y >= y and b.extmax.x <= x + w and b.extmax.y <= y + h, (name, b)
        page = layout.Page(w / 10, h / 10, layout.Units.mm, margins=layout.Margins(
            top=(y + h - b.extmax.y) / 10, right=(x + w - b.extmax.x) / 10, bottom=(b.extmin.y - y) / 10, left=(b.extmin.x - x) / 10))
        return be.get_pdf_bytes(page, settings=layout.Settings(fit_page=False, scale=.1))


def normal(x0, y0, x1, y1):
    """Unit vector out of the wall an opening sits in."""
    centre = lambda x, y: WALLS.contains(box(x - .4, y - .4, x + .4, y + .4))
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    return next((dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if (dx == 0) == (y0 == y1) and not centre(mx + dx * 2, my + dy * 2))


def shade(rgb, k): return tuple(int(min(255, max(0, c * k))) for c in rgb)


# ---------- solid model: (points, colour, layer) ----------
def solid():
    out = []
    under = lambda x, y: next(plane(k)(x, y) for k, p in ROOF["faces"] if p.buffer(.2).covers(Point(x, y))) - R["fascia"]
    wall_h = (lambda x, y: Z0 - R["fascia"]) if FLAT else under
    for key, f in ROOF["faces"]:
        n, z = key[0], plane(key)
        out.append(([(x, y, z(x, y)) for x, y in list(f.exterior.coords)[:-1]], shade(COL["tile"], {"S": 1.08, "E": 1.0, "W": .9, "N": .84}[n]), "tile"))
    for p, q, a, b in RIM: out.append(([(*p, a), (*q, b), (*q, b - R["fascia"]), (*p, a - R["fascia"])], COL["fascia"], "fascia"))
    light = lambda p, q: {(0, 1): .92, (0, -1): .98, (1, 0): .95, (-1, 0): .95}.get((0, 0), 1 if abs(p[1] - q[1]) < 1 else .93)
    c = C["walls"]
    for p, q in zip(c, c[1:] + c[:1]):
        k = light(p, q)
        base = PLAN["garage_floor"] if IN_GARAGE(p, q) and (p, q) != ([770, -30], [770, 150]) else C["floor"]
        out.append(([(*p, 0), (*q, 0), (*q, base), (*p, base)], shade(COL["plinth"], k), "wall"))
        out.append(([(*p, base), (*q, base), (*q, wall_h(*q)), (*p, wall_h(*p))], shade(COL["wall"], k), "wall"))
    for x0, y0, x1, y1, a, b, kind in C["openings"]:
        nx, ny = normal(x0, y0, x1, y1)
        n = {"window": 2, "garage": 1, "door": 1}[kind]
        for i in range(n):
            u = [(x0 + (x1 - x0) * t + nx, y0 + (y1 - y0) * t + ny) for t in (i / n, (i + 1) / n)]
            out.append(([(*u[0], a), (*u[1], a), (*u[1], b), (*u[0], b)], COL[kind], "opening"))

    def block(x0, y0, x1, y1, a, b, rgb, tag="box"):
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for p, q in zip(pts, pts[1:] + pts[:1]): out.append(([(*p, a), (*q, a), (*q, b), (*p, b)], shade(rgb, 1 if p[1] == q[1] else .92), tag))
        out.append(([(*p, b) for p in pts], shade(rgb, 1.08), tag))
    for x0, y0, x1, y1, _ in C["chimneys"]:
        base = min(under(x, y) for x in (x0, x1) for y in (y0, y1)) + R["fascia"] if PLAN else under((x0 + x1) / 2, (y0 + y1) / 2)
        block(x0, y0, x1, y1, base, ROOF["top"] + R["chimney_over_ridge"], COL["chimney"], "chimney")
    if "gable" in ROOF:
        lo, hi = ROOF["gable"]
        wall_x = max(x for x, _ in C["walls"])
        out.append(([(wall_x, lo, wall_h(0, 0)), (wall_x, hi, wall_h(0, 0)), (wall_x, (lo + hi) / 2, wall_h(0, 0) + S * (hi - lo) / 2)], shade(COL["wall"], .93), "wall"))
    block(1050, -30, 1075, -5, C["floor"], Z0 - R["fascia"], COL["wall"])
    for i, r in enumerate((0, 30, 60)): block(770, -30 - r, 1075 + r, 150, max(0, C["floor"] - 20 * (i + 1)), C["floor"] - 20 * i, COL["plinth"])
    if PLAN:
        x0, y0, x1, y1 = PLAN["terrace"]
        block(x0, y0, x1, y1, 0, C["floor"], COL["plinth"])
        block(x1 - 12, y0, x1, y1 - 25, C["floor"], C["floor"] + 100, COL["wall"])
        block(x0, y1 - 12, x1 - 25, y1, C["floor"], C["floor"] + 100, COL["wall"])
        block(x1 - 25, y1 - 25, x1, y1, C["floor"], Z0 - R["fascia"], COL["wall"])
        for b in PLAN["beams"]: block(*b, PLAN["beam_bottom"], Z0 - R["fascia"], COL["wall"])
    else: block(1688, 1675, 1700, 2175, 0, C["floor"] + 100, COL["wall"])
    x0, y0, x1, y1 = C["veranda"]
    block(x0, y0, x1, y1, 0, C["floor"], COL["plinth"])
    for a, b in ((725, 800), (1600, 1675)): block(1700, a, 1820, b, 0, 40, COL["plinth"])
    for y in (y0, (y0 + y1) / 2 - 7, y1 - 14): block(x1 - 14, y, x1, y + 14, C["floor"], 310, COL["wood"])
    block(x1 - 14, y0, x1, y1, 310, 328, COL["wood"])
    for i in range(17): block(1700, y0 + i * 49.5, x1 + 30, y0 + i * 49.5 + 8, 328, 344, COL["wood"])
    return out


def visible(items):
    """Hidden surface removal: from each projected polygon cut whatever lies nearer. items: (uvd points, payload)."""
    faces = []
    for pts, payload in items:
        a = np.array(pts, float); poly = Polygon(a[:, :2])
        if poly.area < 1e-3: continue
        A = np.c_[a[:, :2], np.ones(len(a))]
        faces.append((poly.buffer(0), np.linalg.lstsq(A, a[:, 2], rcond=None)[0], payload))
    res = []
    for i, (p, pl, payload) in enumerate(faces):
        cut = []
        for j, (q, ql, _) in enumerate(faces):
            if i == j or not p.intersects(q): continue
            for part in polys(p.intersection(q)):
                c = part.representative_point()
                if part.area > 1e-3 and (ql - pl) @ (c.x, c.y, 1) < -1e-7: cut.append(part)
        rest = p.difference(unary_union(cut).buffer(1e-6)) if cut else p
        res.append((rest, payload))
    return res


MODEL = solid()

# ---------- roof plan ----------
a = Sheet()
for (n, _), f in ROOF["faces"]:
    a.fill(f, (246, 222, 210) if n in "SN" else (243, 213, 199))
a.outline(COVERED, "WALLS")
a.outline(EAVES, "EAVES")
for kind, lay in (("hips", "HIPS"), ("valleys", "VALLEYS"), ("ridges", "RIDGE")):
    for h in ROOF[kind]: a.line(list(h.coords), lay)
x0, y0, x1, y1 = C["veranda"]
a.outline(box(X1, y0, x1, y1), "VERANDA"); a.text("Веранда", (X1 + x1) / 2, 1230, 22); a.text("(пергола)", (X1 + x1) / 2, 1190, 18)
for cx0, cy0, cx1, cy1, name in C["chimneys"]:
    a.outline(box(cx0, cy0, cx1, cy1), "CHIMNEY"); a.line([(cx0, cy0), (cx1, cy1)], "CHIMNEY"); a.line([(cx0, cy1), (cx1, cy0)], "CHIMNEY")
    a.text(name, (cx0 + cx1) / 2 + (-20 if cx0 < 850 else 20), cy0 - 28, 17, "CHIMNEY")
busy = unary_union([h.buffer(45) for kind in ("hips", "valleys", "ridges") for h in ROOF[kind]] + [box(p[0], p[1] - 45, p[2], p[3]).buffer(70) for p in (c[:4] for c in C["chimneys"])])
for (n, _), f in ROOF["faces"]:
    free = max(polys(f.difference(busy)), key=lambda p: p.area, default=None)
    if f.area < 1.5e5 or free is None: continue
    dx, dy = SIDES[n]
    c = maximum_inscribed_circle(free).coords[0]
    edge = f.bounds[2 if dx > 0 else 0] if dx else f.bounds[3 if dy > 0 else 1]
    over = max(0, 175 - abs(edge - c[0 if dx else 1])) if PLAN else 0  # keep the arrow head off the eaves
    c = (c[0] - dx * over, c[1] - dy * over)
    sx, sy = c[0] - dx * 115, c[1] - dy * 115
    ex, ey = c[0] + dx * 115, c[1] + dy * 115
    a.line([(sx, sy), (ex, ey)], "OUTLINE")
    a.m.add_solid([(ex + dx * 40, ey + dy * 40), (ex + dy * 11, ey + dx * 11), (ex - dy * 11, ey - dx * 11)], dxfattribs={"layer": "OUTLINE"})
    a.text(f"{S * 100:.0f} %", c[0] + (0 if dx else 28), c[1] + (28 if dx else 0), 26, rot=0 if dx else 90)
MAIN = max(ROOF["ridges"], key=lambda g: g.length)
(xm, r0), (_, r1) = sorted(MAIN.coords)
a.text(f"БИЛО {num(MAIN.length / 100)} м", xm - 32, (r0 + r1) / 2, 28, "RIDGE", 90)
a.text(level(ROOF["top"]), xm + 32, (r0 + r1) / 2, 26, "LEVELS", 90)
for g_ in ROOF["ridges"]:
    if g_ is not MAIN:
        (p0, q0), (p1, q1) = g_.coords
        flat = q0 == q1
        spots = [((p0 + p1) / 2 + (0 if flat else 30 * k), (q0 + q1) / 2 + (30 * k if flat else 0)) for k in (1, -1)]
        others = unary_union(ROOF["hips"] + ROOF["valleys"])
        short = PLAN and g_.length < 60
        if short: spots = [(p0 - 45, (q0 + q1) / 2), (p0 + 45, (q0 + q1) / 2), (p0 + 10, min(q0, q1) - 50), (p0 - 10, max(q0, q1) + 50)]
        a.text(num(g_.length / 100), *max(spots, key=lambda p: Point(p).distance(others)), 22, "RIDGE", 0 if flat or short else 90)
for (n, _), f in ROOF["faces"]:
    for p, q, h, j in RIM:
        if abs(h - j) < .5 and math.dist(p, q) > 200 and f.exterior.buffer(.2).contains(LineString([p, q])) and (p[1] == q[1]) == (n in "SN"):
            lo, hi = sorted((p, q))
            dx, dy = SIDES[n]
            a.text(level(h), lo[0] + (hi[0] - lo[0]) * .27 - dx * 28, lo[1] + (hi[1] - lo[1]) * .2 - dy * 28, 22, "LEVELS", 0 if n in "SN" else 90)
ring = list(EAVES.exterior.coords)
ends = lambda side: sorted({v for (n, _), f in ROOF["faces"] if n == side for p, q, h, j in RIM if f.exterior.buffer(.2).contains(LineString([p, q])) and abs(p[side in "EW"] - q[side in "EW"]) > 1
                            for v in (p[side in "EW"], q[side in "EW"]) if any(abs(c[side in "EW"] - v) < .2 for c in ring)})
top, bottom, left, right = (ends(k) for k in "NSWE")
if len(top) > 2: a.chain(top, Y1 + 90, ext=Y1)
a.chain([X0, 0, 1700, X1], Y1 + 170, ext=Y1); a.chain([X0, X1], Y1 + 250, ext=Y1)
if len(bottom) > 2: a.chain(bottom, Y0 - 90, ext=Y0)
a.chain([X0, xm, X1], Y0 - 170, ext=Y0)
if len(left) > 2: a.chain(left, X0 - 90, True, X0)
a.chain([Y0, Y1], X0 - 250, True, X0); a.chain([Y0, -30, 2200, Y1], X0 - 170, True, X0)
if len(right) > 2: a.chain(right, x1 + 90, True, x1)
a.chain([Y0, r0, r1, Y1], x1 + 170, True, x1)
depths = ROOF.get("depths", "")
if "W" in depths: a.chain([X0, 100], 1700, ext=1700)
if "E" in depths: a.chain([1600, X1], 580, ext=580)
if "N" in depths: a.chain([2070, Y1], 330, True, 330)
if "gable" in ROOF:
    lo, hi = ROOF["gable"]
    a.chain([Y0, lo, hi, Y1], x1 + 90, True, x1)
    GABLE = Z0 + S * (hi - lo) / 2
    a.text(level(GABLE), X1 - 200, (lo + hi) / 2 - 30, 22, "LEVELS")
a.text("ПЛАН НА ПОКРИВА – М 1:100 (А3)", 1000, Y1 + 420, 42)
a.text(f"Размери в см, височини в м от терена. Пунктирът са стените под покрива по план v{ROOF.get('plan', 18)}.", 1000, Y1 + 355, 20)
a.line([(2230, 2420), (2210, 2340), (2230, 2358), (2250, 2340), (2230, 2420)], "OUTLINE"); a.text("С", 2230, 2445, 26)
deep = f" (при чупките {ROOF['deep']} см)" if "deep" in ROOF else ""
table = [("Керемиди, наклон", f"{S * 100:.0f} % = {num(math.degrees(math.atan(S)), 1)}°"), ("Дървена стреха по наклона", f"{ROOF['along']} см ({EAVE} см в план)") if "along" in ROOF else ("Козирка пред стената" if FLAT else "Стреха, хоризонтално от стената", f"{EAVE} см{deep}"),
         ("Било" if Q["ridges"] == 1 else f"Била ({Q['ridges']} бр.)", f"{num(Q['ridge'])} м"), (f"Ръбове ({len(ROOF['hips'])} бр.)", f"{num(Q['hips'], 1)} м"),
         ("Улами", f"{num(Q['valleys'], 1)} м" if Q["valleys"] else "няма"), ("Площ на керемидите по наклона, без фира", f"{num(Q['tile_area'], 0)} м²"), ("Улуци", f"{num(Q['gutter'], 1)} м")]
if Q["rake"]: table.append(("Наклонени чела на фронтона" if "gable" in ROOF else "Наклонени чела при чупките", f"{num(Q['rake'], 1)} м"))
ty = Y0 - (490 if PLAN else 330)
for i, (k, v) in enumerate(table):
    y = ty - i * 52
    a.text(k, X0, y, 24, align=TA.MIDDLE_LEFT); a.text(v, 1180, y, 24, align=TA.MIDDLE_RIGHT); a.line([(X0, y - 26), (1180, y - 26)], "DIMENSIONS")
for i, (lay, s) in enumerate([("RIDGE", "било"), ("HIPS", "ръб")] + [("VALLEYS", "улама")] * bool(Q["valleys"]) + [("EAVES", "стреха"), ("WALLS", "стени под покрива")] + [("AXES", "оси на стените")] * bool(PLAN)):
    y = ty - i * 52; a.line([(1330, y), (1470, y)], lay); a.text(s, 1500, y, 24, align=TA.MIDDLE_LEFT)
if PLAN:
    for mark, c in PLAN["sections"].items():
        ends = [((X0 - 45, c["y"]), (0, 1)), ((X1 + 45, c["y"]), (0, 1))] if "y" in c else [((c["x"], Y0 - 235), (-1, 0)), ((c["x"], Y1 + 45), (-1, 0))]
        for (x, y), (dx, dy) in ends:
            a.line([(x - 30 * dy, y - 30 * dx), (x + 30 * dy, y + 30 * dx)], "EAVES")
            a.line([(x, y), (x + dx * 35, y + dy * 35)], "OUTLINE")
            a.text(mark[0], x + dx * 55 , y + dy * 55, 26)
    low = {True: X0 - 270, False: Y0 - 270}
    axes.grid(a.m, PLAN["axes"], (X0 - 320, Y0 - 310), (X1 + 30, Y1 + 30), lambda at, base, vertical: a.chain(at, base, vertical, low[vertical]))
pdf1 = a.save("roof-plan", (-587, -1224) if PLAN else (-440, -1080))

# ---------- facades ----------
VIEWS = {"ИЗТОЧНА ФАСАДА": (lambda x, y, z: (y - 200, z, -x)), "ЮЖНА ФАСАДА": (lambda x, y, z: (x, z, y)),
         "ЗАПАДНА ФАСАДА": (lambda x, y, z: (1900 - y, z, x)), "СЕВЕРНА ФАСАДА": (lambda x, y, z: (1700 - x, z, -y))}
course = R["tile_course"] * math.sin(math.atan(S))


def details(f, title, cam, oy, roof_u, right):
    """Opening sizes, dimension chains and levels of one facade."""
    side = {"Ю": (0, -1), "И": (1, 0), "С": (0, 1), "З": (-1, 0)}[title[0]]
    U = lambda x, y: cam(x, y, 0)[0]
    mine = [o for o in C["openings"] if normal(*o[:4]) == side]
    for x0, y0, x1, y1, lo, hi, kind in mine:
        u, w = (U(x0, y0) + U(x1, y1)) / 2, math.dist((x0, y0), (x1, y1))
        floor = PLAN["garage_floor"] if IN_GARAGE((x0, y0), (x1, y1)) else C["floor"]
        size, sill = f"{w:.0f}/{hi - lo}", lo - floor
        behind_parapet = Point((x0 + x1) / 2, (y0 + y1) / 2).buffer(1).intersects(box(*PLAN["terrace"]))
        rows = [size] + [f"п. {sill}"] * (sill > 0)
        top = hi + 18 + 20 * (len(rows) - 1) if behind_parapet or not sill else lo - 17
        if (x0 == C["veranda"][0]) != bool(sill) and side == (1, 0) and w > 200: u, top = u - w / 4, 200 + 30 * (sill > 0)  # a beam hides the lintel
        for n, row in enumerate(rows): f.text(row, u, oy + top - 20 * n, 15, "LEVELS")
    along = 0 if side[1] else 1
    fronts = {p[along] for a, b in zip(C["walls"], C["walls"][1:] + C["walls"][:1]) if a[1 - along] == b[1 - along] and (b[along] - a[along]) * (side[0] or -side[1]) > 0 for p in (a, b)}
    at = lambda v: U(0, v) if along else U(v, 0)
    fine = {at(v) for v in fronts} | {at(o[i]) for o in mine for i in (along, along + 2)}
    if side in ((0, 1), (1, 0)): fine |= {at(PLAN["terrace"][along + 2]), at(PLAN["terrace"][along + 2] - 25)}
    base, eave = oy - 90, [roof_u[0], roof_u[0] + EAVE, roof_u[1] - EAVE, roof_u[1]]
    f.chain(sorted(fine), base, ext=oy - 20)
    f.chain(sorted({at(v) for v in fronts} | set(eave[1:3])), base - 80, ext=oy - 20)
    f.chain(eave, base - 160, ext=oy - 20)
    f.chain([eave[0], eave[3]], base - 240, ext=oy - 20)
    heights = lambda o: sorted({0, PLAN["garage_floor"] if IN_GARAGE(o[:2], o[2:4]) else C["floor"], o[4], o[5], Z0 - R["fascia"], Z0})
    first, last = (g(mine, key=lambda o: U(*o[:2])) for g in (min, max))
    left = min(roof_u[0], min(cam(*p)[0] for pts, _, _ in MODEL for p in pts)) - 90
    up = lambda zs: [oy + z for z in zs]
    f.chain(up(heights(first) + [ROOF["top"]]), left, True, left + 40)
    f.chain(up([0, ROOF["top"], ROOF["top"] + R["chimney_over_ridge"]]), left - 80, True, left + 40)
    if heights(last) != heights(first): f.chain(up(heights(last)), right + 110, True, right + 60)
    mx = right + 190
    for z in sorted({0, *([PLAN["garage_floor"]] if side != (1, 0) else []), C["floor"], Z0 - R["fascia"], Z0, ROOF["top"], ROOF["top"] + R["chimney_over_ridge"]}):
        f.line([(mx, oy + z), (mx + 110, oy + z)], "LEVELS"); f.text("±0,00" if z == 0 else level(z), mx + 55, oy + z + 10, 15, "LEVELS")
    if side[0]:
        r = sorted(U(x, y) for x, y in MAIN.coords); f.chain(r, oy + ROOF["top"] + 85, ext=oy + ROOF["top"])


def facade(f, title, cam, oy):
    put = lambda g: affinity.translate(g, 0, oy)
    shown = visible([([cam(*p) for p in pts], (rgb, tag)) for pts, rgb, tag in MODEL])
    for g, (rgb, tag) in shown:
        for p in polys(g):
            f.fill(put(p), rgb)
            if tag == "tile":
                u0, v0, u1, v1 = p.bounds
                z = [Z0 + k * course for k in range(1, 80)]
                for ln in lines_of(MultiLineString([[(u0 - 1, v), (u1 + 1, v)] for v in z if v0 < v < v1]).intersection(p)) if any(v0 < v < v1 for v in z) else []:
                    f.line(list(put(ln).coords), "TILES", true_color=ezdxf.colors.rgb2int((140, 68, 45)))
    for g, (rgb, tag) in shown:
        for p in polys(g): f.outline(put(p), "OUTLINE", lineweight=13 if tag in ("opening", "box") else 25)
    us = [cam(*p)[0] for pts, _, _ in MODEL for p in pts]
    roof_u = sorted(cam(x, y, 0)[0] for x, y in ((X0, Y0), (X1, Y1)))
    f.line([(min(us) - 40, oy), (max(us) + 40, oy)], "EAVES", lineweight=70)
    f.text(title, roof_u[0], oy + 700, 34, align=TA.MIDDLE_LEFT)
    if PLAN: return details(f, title, cam, oy, roof_u, max(us))
    mx = max(us) + 90
    for z in (0, Z0, *([GABLE] if "gable" in ROOF and not title.startswith("ЗАП") else []), ROOF["top"], ROOF["top"] + R["chimney_over_ridge"]):
        f.line([(mx, oy + z), (mx + 170, oy + z)], "LEVELS"); f.text("±0,00" if z == 0 else level(z), mx + 85, oy + z + 18, 21, "LEVELS")
    f.chain([roof_u[0], roof_u[0] + EAVE, roof_u[1] - EAVE, roof_u[1]], oy - 90, ext=oy - 20)
    if title.startswith(("ИЗТ", "ЗАП")):
        r = sorted(cam(x, y, 0)[0] for x, y in MAIN.coords); f.chain(r, oy + ROOF["top"] + 75, ext=oy + ROOF["top"])


facade_pdfs = []
if PLAN:
    for n, pair in enumerate((("ЮЖНА ФАСАДА", "ИЗТОЧНА ФАСАДА"), ("СЕВЕРНА ФАСАДА", "ЗАПАДНА ФАСАДА")), 1):
        f = Sheet()
        for oy, title in zip((1420, 0), pair): facade(f, title, VIEWS[title], oy)
        f.text(f"ФАСАДИ – М 1:100 (А3) – лист {n}/2", 1000, 2330, 36)
        f.text("Размери в см, височини в м от терена. Отворите са ширина/височина, п. е парапет.", 1000, 2275, 18)
        facade_pdfs.append(f.save(f"facades-{n}", (-1100, -500), 4200, 2970))
else:
    f = Sheet()
    for i, (title, cam) in enumerate(VIEWS.items()): facade(f, title, cam, 2880 - i * 960)
    f.text("ФАСАДИ С НОВИЯ ПОКРИВ – М 1:100 (А3)", 1100, 3790, 42)
    facade_pdfs.append(f.save("roof-facades", (-540, -230)))

if PLAN:
    import sections
    f = Sheet()
    veranda = C["veranda"]
    floors = {"А-А": [(25, 745, PLAN["garage_floor"]), (770, 1675, C["floor"]), (1700, veranda[2], C["floor"])], "Б-Б": [(-30, 150, C["floor"]), (-60, -30, 40), (-90, -60, 20), (175, 725, C["floor"]), (750, 1287, C["floor"]), (1312, 1650, C["floor"]), (1675, 2175, C["floor"])]}
    cross, along = sections.draw(f, ROOF, floors)
    wood = COL["wood"]
    for u0, z0, u1, z1 in ((veranda[2] - 14, C["floor"], veranda[2], 310), (veranda[2] - 14, 310, veranda[2], 328), (1700, 310, 1708, 328), (1700, 328, veranda[2] + 30, 344)): cross.rect(u0, z0, u1, z1, wood, 13)
    f.text("РАЗРЕЗИ НА ПОКРИВА – М 1:100 (А3)", 1500, 2420, 36)
    f.text("Размери в см, височини в м от терена. Разрезите минават през главното било, местата им са на плана на покрива.", 1500, 2365, 18)
    facade_pdfs.insert(0, f.save("sections", (-600, -400), 4200, 2970))

# ---------- view and comparison ----------
g = Sheet()
g.text(ROOF["name"].upper(), 1485, 4060, 46)
g.text(f"Керемиди, наклон {S * 100:.0f} %, било {num(Q['ridge'])} м, най-високо {level(ROOF['top'])}", 1485, 3985, 26)


def camera(eye, target, zoom):
    e, t = np.array(eye, float), np.array(target, float)
    w = (t - e) / np.linalg.norm(t - e); r = np.cross(w, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, w)
    def cam(x, y, z):
        d = np.array((x, y, z)) - e; k = d @ w
        return d @ r / k * zoom, d @ u / k * zoom, -1e5 / k
    return cam


CY = (3040, 1350) if PLAN else (3290, 2020)
for (eye, cx, cy, zoom, name) in (((4300, -2900, 2300), 1485, CY[0], 4300, "Изглед от югоизток"), ((-2500, 4900, 2300), 1485, CY[1], 3700, "Изглед от северозапад")):
    cam = camera(eye, (850, 1050, 250), zoom)
    ground = [(-120, -200, -1), (2200, -200, -1), (2200, 2300, -1), (-120, 2300, -1)]
    items = [([cam(*p) for p in pts], (rgb, tag)) for pts, rgb, tag in MODEL]
    shown = visible([([cam(*p) for p in ground], ((223, 229, 212), "ground"))] + items)
    for vis, (rgb, tag) in shown:
        for p in polys(vis): g.fill(affinity.translate(p, cx, cy), rgb)
    for vis, (rgb, tag) in shown:
        if tag != "ground":
            for p in polys(vis): g.outline(affinity.translate(p, cx, cy), "OUTLINE", lineweight=9 if tag in ("opening", "box") else 18)
    g.text(name, 130, cy + 480, 24, align=TA.MIDDLE_LEFT)

k = .3
for i, v in enumerate(VARIANTS[n] for n in ROOF.get("compare", [])):
    cx = 560 + i * 925
    T = lambda s: affinity.translate(affinity.scale(s, k, k, origin=(850, 1085)), cx - 850, 750 - 1085)
    g.fill(T(v["eaves"]), (243, 213, 199) if v is ROOF else (238, 238, 238)); g.outline(T(v["eaves"]), "EAVES", lineweight=35); g.outline(T(COVERED), "WALLS")
    for h in v["hips"]: g.line(list(T(h).coords), "HIPS", lineweight=25)
    for h in v["valleys"]: g.line(list(T(h).coords), "VALLEYS")
    for h in v["ridges"]: g.line(list(T(h).coords), "RIDGE")
    g.text(v["name"], cx, 1160, 30)
    q = v["q"]
    count = "1 било" if q["ridges"] == 1 else f"{q['ridges']} била"
    valleys = f"улами {num(q['valleys'], 1)} м" if q["valleys"] else "без улами"
    for j, s in enumerate((f"Било {num(q['ridge'])} м, {count}", f"{valleys}, най-високо {level(v['top'])}", v["note"])): g.text(s, cx, 340 - j * 45, 21)
for i, (lay, s) in enumerate((("RIDGE", "било"), ("HIPS", "ръб"), ("VALLEYS", "улама")) if "compare" in ROOF else ()):
    g.line([(1000 + i * 340, 130), (1090 + i * 340, 130)], lay); g.text(s, 1110 + i * 340, 130, 22, align=TA.MIDDLE_LEFT)
pdf3 = g.save("roof-view", (0, 0))

book = fitz.open()
for b in (pdf3, pdf1, *facade_pdfs): book.insert_pdf(fitz.open("pdf", b))
book.save(OUT / ("roof.pdf" if PLAN else "roof-proposal.pdf"))
for page, name in zip(book, ("roof-view", "roof-plan", *(("sections", "facades-1", "facades-2") if PLAN else ("roof-facades",)))): page.get_pixmap(dpi=170).save(OUT / f"{name}.png")
(OUT / "roof-view.dxf").unlink()
