"""Transverse and longitudinal section of the chosen roof and its eaves detail. Timber sizes, slab and walls come from the structural project."""
import importlib.util
import math
from pathlib import Path

from ezdxf.enums import TextEntityAlignment as TA
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import roof as geometry
from roof import C, COVERED, S, mitre, parts

HERE = Path(__file__).parent


def structure():
    spec = importlib.util.spec_from_file_location("timber", HERE / C["structure"] / "roof.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def timber_eaves(t, roof):
    """Move the structural timber to the timber eaves: purlins stay over the same spots, the plate goes above the wall."""
    metres = lambda g: affinity.scale(g, .01, .01, origin=(0, 0))
    was = (COVERED.bounds[0] - t.EAVES.bounds[0] * 100)
    gap = min(affinity.scale(t.EAVES, 100, 100, origin=(0, 0)).symmetric_difference(mitre(g, was)).area for g in (COVERED, roof["covered"]))
    assert gap < 100, f"the structural project has another outline, {gap:.0f} cm2 apart"
    plate = C["plans"][roof["plan"]]["plate"]
    t.EAVES = metres(roof["eaves"])
    t.RINGS = [d / 100 for d in (roof["eave"] + plate, *roof["purlins"])]
    t.C["roof"].update(roof["timber"])
    t.HIPS, t.VALLEYS = ([metres(g) for g in roof[k]] for k in ("hips", "valleys"))
    level = lambda g: max(geometry.plane(k, roof["z0"])(*g.centroid.coords[0]) for k, f in roof["faces"] if f.buffer(.3).covers(g.centroid))
    t.RIDGES = [(metres(g), (level(g) - roof["z0"]) / S / 100) for g in roof["ridges"]]
    t.RISE = max(d for _, d in t.RIDGES)
    c = list(t.EAVES.exterior.coords)
    t.EDGES = [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for a, b in zip(c, c[1:])]
    t.POSTS, t.PURLINS = t.posts()
    t.RAFTERS = t.rafters()
    return t


class Section:
    """One vertical cut. axis 0 runs west to east and looks north, axis 1 runs south to north and looks west."""

    def __init__(self, sheet, roof, timber, axis, at, origin):
        self.f, self.roof, self.t, self.axis, self.at, self.o = sheet, roof, timber, axis, at, origin
        self.col = C["section_colors"]
        lv, tr = timber.C["levels"], timber.C["roof"]
        self.slab, self.soffit, self.floor, self.garage = (round(lv[k] * 100, 1) for k in ("slab_top", "slab_soffit", "house_floor", "garage_floor"))
        self.z0, self.plane = roof["z0"], lambda key: geometry.plane(key, roof["z0"])
        self.tiles, self.rafter = tr["tile_build_up"] * 100, tr["rafter"][1] * 100 * math.hypot(1, S)
        self.size = {k: [round(v * 100, 1) for v in tr[k]] for k in ("rafter", "hip", "purlin", "post", "plate")}
        self.cut = LineString([(-500, at), (3000, at)] if axis == 0 else [(at, -500), (at, 3000)])
        self.segments = self.profile()
        self.lo, self.hi = self.segments[0][0], self.segments[-1][2]

    def put(self, g): return affinity.translate(g, *self.o)

    def shape(self, g, rgb=None, w=25, layer="OUTLINE"):
        for p in parts(g):
            if p.area < .5: continue
            if rgb: self.f.fill(self.put(p), rgb)
            if w: self.f.outline(self.put(p), layer, lineweight=w)

    def rect(self, u0, z0, u1, z1, rgb=None, w=25): self.shape(box(u0, z0, u1, z1), rgb, w)
    def line(self, pts, layer="OUTLINE", w=13): self.f.line([(u + self.o[0], z + self.o[1]) for u, z in pts], layer, lineweight=w)
    def text(self, s, u, z, h=17, **kw): self.f.text(s, u + self.o[0], z + self.o[1], h, **kw)
    def chain(self, us, z, ext): self.f.chain([u + self.o[0] for u in us], self.o[1] + z, ext=self.o[1] + ext)
    def rise(self, zs, u, ext=None): self.f.chain([z + self.o[1] for z in zs], self.o[0] + u, True, self.o[0] + (u if ext is None else ext))

    def profile(self):
        """Roof surface along the cut: (u0, z0, u1, z1), left to right without overlaps."""
        out = []
        for key, face in self.roof["faces"]:
            for g in parts(face.buffer(.06, join_style="mitre").intersection(self.cut), "LineString"):
                a, b = sorted(g.coords, key=lambda p: p[self.axis])
                if g.length > 1: out.append((a[self.axis], self.plane(key)(*a), b[self.axis], self.plane(key)(*b)))
        out.sort()
        keep = []
        for s in out:
            if not keep or s[0] > keep[-1][2] - 1: keep.append(s)
        assert all(abs(a[2] - b[0]) < .3 and abs(a[3] - b[1]) < .3 for a, b in zip(keep, keep[1:])), keep
        return [tuple(round(v, 1) for v in s) for s in keep]

    def top(self, u): return next(z0 + (z1 - z0) * (u - u0) / (u1 - u0) for u0, z0, u1, z1 in self.segments if u0 - .2 <= u <= u1 + .2)

    def crossings(self, lines):
        """Where plan lines given in metres meet the cut."""
        us = []
        for g in lines:
            q = affinity.scale(g, 100, 100, origin=(0, 0)).intersection(self.cut.buffer(2))
            if not q.is_empty and q.length < 10: us.append(round(q.centroid.coords[0][self.axis], 1))
        return sorted({u for u in us if not any(0 < u - v < 5 for v in us)})

    def beyond(self):
        """Roof and chimney seen above the cut surface."""
        far = box(-500, self.at, 3000, 3000) if self.axis == 0 else box(-500, -500, self.at, 3000)
        shadow = []
        for key, face in self.roof["faces"]:
            for p in parts(face.intersection(far)):
                c = [(q[self.axis], self.plane(key)(*q)) for q in p.exterior.coords]
                shadow += [Polygon([(a[0], self.z0 - 1), (b[0], self.z0 - 1), b, a]) for a, b in zip(c, c[1:]) if abs(a[0] - b[0]) > 1]
        under = Polygon([(self.lo, 0), *[p for s in self.segments for p in (s[:2], s[2:])], (self.hi, 0)]).buffer(.3)
        back = unary_union(shadow)
        for c in C["chimneys"]:
            if far.contains(box(*c[:4])): self.shape(box(c[self.axis], self.z0, c[self.axis + 2], self.roof["top"] + C["roof"]["chimney_over_ridge"]).difference(unary_union([under, back])), C["colors"]["chimney"], 18)
        self.shape(back.difference(under), self.col["roof_beyond"], 13)

    def timber(self):
        wood, seen = self.col["wood"], self.col["wood_beyond"]
        band = lambda s, a, b: Polygon([(s[0], s[1] - a), (s[2], s[3] - a), (s[2], s[3] - b), (s[0], s[1] - b)])
        pw, ph = self.size["purlin"]
        under = lambda d: self.z0 + S * d - self.tiles - self.rafter + 2
        post = self.size["post"][0]

        def stand(u, t):
            self.rect(u - post / 2, self.slab + 8, u + post / 2, t - ph, seen, 13)
            self.rect(u - 30, self.slab, u + 30, self.slab + 8, seen, 13)
        supports = []
        for g, d in self.t.PURLINS:
            line = affinity.scale(g, 100, 100, origin=(0, 0))
            if self.cut.buffer(2).contains(line):
                a, b = sorted(p[self.axis] for p in line.coords)
                r0, r1 = min(((q[0], q[2]) for q in self.segments if abs(q[1] - q[3]) < 1), key=lambda q: abs(q[0] - a))
                exact = lambda u: r0 + (u - a) / (b - a) * (r1 - r0)  # the structural ridge is stepped by 2.5 cm
                for x, y, e in self.t.POSTS:
                    if line.buffer(5).contains(Point(x * 100, y * 100)):
                        u = exact((x, y)[self.axis] * 100)
                        stand(u, under(d * 100)); supports.append(u)
                self.rect(r0, under(d * 100) - ph, r1, under(d * 100), wood, 25)
        for s in self.segments:
            if abs(s[3] - s[1]) > 1: self.shape(band(s, self.tiles, self.tiles + self.rafter), wood, 18)
        for g, d in self.t.PURLINS:
            for u in self.crossings([g]):
                if abs(self.top(u) - self.z0 - S * d * 100) > 3 or any(abs(u - v) < 5 for v in supports): continue
                stand(u, under(d * 100)); self.rect(u - pw / 2, under(d * 100) - ph, u + pw / 2, under(d * 100), wood, 25); supports.append(u)
        side = [g for g in self.t.RAFTERS if (g.centroid.x * 100 < self.at) == (self.axis == 1)]
        for u in self.crossings(side):
            if any(abs(s[3] - s[1]) < 1 and s[0] - 1 < u < s[2] + 1 for s in self.segments):
                z, w = self.top(u) - self.tiles, self.size["rafter"][0] / 2
                self.rect(u - w, z - self.rafter, u + w, z, wood, 18)
        w, h = self.size["hip"]
        for u in self.crossings(self.t.HIPS + self.t.VALLEYS):
            if any(abs(u - v) < 20 for v in supports): continue
            z = self.top(u) - self.tiles
            self.rect(u - w / math.sqrt(2), z - h, u + w / math.sqrt(2), z, wood, 25)
        plate = affinity.scale(self.t.inset(self.t.RINGS[0]).exterior, 100, 100, origin=(0, 0)).intersection(self.cut)
        self.plates = sorted(p.coords[0][self.axis] for p in getattr(plate, "geoms", [plate]))
        for u in self.plates: self.rect(u - self.size["plate"][0] / 2, self.slab, u + self.size["plate"][0] / 2, self.slab + self.size["plate"][1], wood, 25)
        for u in (self.lo, self.hi - 2.5): self.rect(u, self.z0 - self.roof["fascia"], u + 2.5, self.z0 - self.tiles / 2, C["colors"]["fascia"], 13)
        for s in self.segments: self.shape(band(s, 0, self.tiles), C["colors"]["tile"], 0)
        self.line([p for s in self.segments for p in (s[:2], s[2:])], w=50)
        self.supports = sorted(supports)

    def walls(self):
        a, plan = self.axis, self.t.PLAN
        conc, block = self.col["concrete"], self.col["masonry"]
        belt = plan["belt"][1]
        hits = lambda b: b[1 - a] < self.at < b[3 - a]
        slab = [box(self.lo + self.roof["eave"], self.soffit, self.hi - self.roof["eave"], self.slab)]
        for b in plan["beams"].values():
            x = b["axis"]
            if x[a] == x[a + 2] and x[1 - a] < self.at < x[3 - a]: slab.append(box(x[a] - b["size"][0] / 2, self.slab - b["size"][1], x[a] + b["size"][0] / 2, self.slab))
        self.faces = []
        for name, thick in (("walls25", True), ("walls12", False)):
            for w in plan[name]:
                if not hits(w) or w[a + 2] - w[a] > 30: continue
                u0, u1, head = w[a], w[a + 2], self.slab - belt if thick else self.soffit
                self.faces.append((u0, u1))
                base = self.garage if self.in_garage(u0, u1) else self.floor
                if thick: slab.append(box(u0, self.slab - belt, u1, self.slab)); self.rect(u0, -30, u1, base, conc, 25)
                o = next((o for o in plan["openings25" if thick else "openings12"] if hits(o) and o[a] == u0), None)
                if not o: self.rect(u0, base, u1, head, block, 25); continue
                if o[4] > base: self.rect(u0, base, u1, o[4], block, 25)
                self.rect(u0, o[5], u1, o[5] + 20, conc, 18); self.rect(u0, o[5] + 20, u1, head, block, 18)
                for k in (0, .4, .6, 1): self.line([(u0 + (u1 - u0) * k, o[4]), (u0 + (u1 - u0) * k, o[5])], w=13)
        self.faces.sort()
        self.shape(unary_union(slab), conc, 35)

    def in_garage(self, u0, u1):
        x0, y0, x1, y1 = C["plans"][self.roof["plan"]]["garage"]
        return x0 <= u0 and u1 < x1 - 30 if self.axis == 0 and y0 < self.at < y1 else False

    def ground(self, spans, left, right):
        self.shape(box(left, -30, right, 0), self.col["soil"], 0)
        for u0, u1, z in spans:
            if z > 25: self.rect(u0, 0, u1, z - 25, self.col["soil"], 0)
            self.rect(u0, max(z - 25, 0), u1, z, self.col["floor"], 13)
        self.line([(left, 0), (right, 0)], w=60)

    def levels(self, u, zs):
        for z in zs:
            self.line([(u, z), (u + 110, z)], "LEVELS")
            self.text("±0,00" if z == 0 else f"+{z / 100:.2f}".replace(".", ","), u + 55, z + (-10 if z == self.slab else 10), 15, layer="LEVELS")


def draw(sheet, roof, floor_spans):
    """Both sections on one landscape A3 sheet."""
    t, cfg = timber_eaves(structure(), roof), C["plans"][roof["plan"]]["sections"]
    top, crown = roof["top"], roof["top"] + C["roof"]["chimney_over_ridge"]
    out = []
    for mark, origin in zip(cfg, ((0, 1330), (0, 0))):
        c = cfg[mark]
        s = Section(sheet, roof, t, *((0, c["y"]) if "y" in c else (1, c["x"])), origin)
        left, right = (s.lo - 60, 2160) if s.axis == 0 else (s.lo - 90, s.hi + 60)
        s.ground(floor_spans[mark], left, right)
        s.beyond(); s.walls(); s.timber()
        ridge = [p for a in s.segments if abs(a[1] - top) < 1 or abs(a[3] - top) < 1 for p in ((a[0], a[1]), (a[2], a[3])) if abs(p[1] - top) < 1]
        r0, r1 = min(p[0] for p in ridge), max(p[0] for p in ridge)
        walls = (s.lo + roof["eave"], s.hi - roof["eave"])
        s.chain(sorted({s.lo, *s.plates, *s.supports, s.hi}), crown + 55, crown + 25)
        s.chain([s.lo, *([r0] if r1 - r0 < 1 else [r0, r1]), s.hi], -120, -50)
        s.chain([s.lo, *walls, s.hi], -200, -50)
        s.chain([s.lo, s.hi], -280, -50)
        s.rise([0, s.slab, top], s.lo - 130, s.lo - 80)
        s.rise([0, top, crown], s.lo - 210, s.lo - 80)
        s.levels(right + 60, sorted({0, *([s.garage] if s.axis == 0 else []), s.floor, s.slab, s.z0, top, crown}))
        for name, u, z in c["rooms"]: s.text(name, u, z, 19)
        for u, base in c["heights"]: s.rise([base, s.soffit], u)
        for u in c["slope"]: s.text(f"{S * 100:.0f} %", u, s.top(u) + 26, 20, rot=math.degrees(math.atan((s.top(u + 5) - s.top(u - 5)) / 10)))
        for name, u, z, *tip in c.get("notes", []):
            s.text(name, u, z, 14)
            if tip: s.line([(u, z + 12), tip], w=9)
        s.text(f"{c['title']} {mark}", s.lo, crown + 190, 32, align=TA.MIDDLE_LEFT)
        out.append(s)
    col, a = out[0].col, out[0]
    mm = lambda k: "/".join(f"{v:.0f}" for v in a.size[k])
    belt = "/".join(str(v) for v in t.PLAN["belt"])
    rows = [(C["colors"]["tile"], "керемиди на летви, мембрана и дъсчена обшивка"), (col["wood"], f"ребра {mm('rafter')} през {t.C['roof']['rafter_step'] * 100:.0f} см, столици и било {mm('purlin')}"),
            (col["wood"], f"маии и улами {mm('hip')}, легло {mm('plate')}"), (col["wood_beyond"], f"стойки {mm('post')} върху подложка 12/8/60"), (col["roof_beyond"], "покрив зад разреза"),
            (col["concrete"], f"стоманобетон: плоча {t.C['slab']['h'] * 100:.0f} см, пояси и греди {belt}"), (col["masonry"], "стени 25 см и преградни 12 см")]
    for i, (rgb, name) in enumerate(rows):
        z = 640 - i * 48
        a.rect(2480, z - 13, 2530, z + 13, rgb, 13); a.text(name, 2550, z, 16, align=TA.MIDDLE_LEFT)
    detail(sheet, roof, a, (3060, -1900))
    return out


def detail(sheet, roof, a, origin, k=5):
    """Eaves at 1:20 on the 1:100 sheet; u runs from the outer face of the wall inwards."""
    col, z0, e = a.col, roof["z0"], roof["eave"]
    cfg = C["plans"][roof["plan"]]
    put = lambda g: affinity.translate(affinity.scale(g, k, k, origin=(0, 0)), *origin)
    pt = lambda u, z: (u * k + origin[0], z * k + origin[1])
    top = lambda u: z0 + S * (u + e)
    low = lambda u: top(u) - a.tiles - a.rafter

    def draw_(g, rgb, w=25):
        sheet.fill(put(g), rgb); sheet.outline(put(g), "OUTLINE", lineweight=w)
    end = 100
    belt, thick = a.t.PLAN["belt"][1], a.t.PLAN["belt"][0]
    draw_(box(0, 322, thick, a.slab - belt), col["masonry"])
    draw_(unary_union([box(0, a.soffit, end, a.slab), box(0, a.slab - belt, thick, a.slab)]), col["concrete"], 35)
    pw, ph = a.size["plate"]
    c = cfg["plate"]
    seat = a.slab + ph
    assert abs(seat - low(c) - cfg["notch"]) < .5 and low(0) >= a.slab, "the rafter does not sit on the wall plate"
    draw_(box(c - pw / 2, a.slab, c + pw / 2, seat), col["wood"], 25)
    rafter = Polygon([(-e + 2.5, low(-e + 2.5)), (end, low(end)), (end, low(end) + a.rafter), (-e + 2.5, low(-e + 2.5) + a.rafter)]).difference(box(c - pw / 2, 0, c + pw / 2, seat))
    draw_(rafter, col["wood"], 35)
    draw_(Polygon([(-e, top(-e) - 10), (end, top(end) - a.tiles), (end, top(end) - a.tiles + 2.5), (-e, top(-e) - 7.5)]), col["wood_beyond"], 13)
    draw_(Polygon([(-e, top(-e) - 7.5), (end, top(end) - a.tiles + 2.5), (end, top(end)), (-e, top(-e))]), C["colors"]["tile"], 35)
    draw_(box(-e, z0 - roof["fascia"], -e + 2.5, z0 - 10), C["colors"]["fascia"], 25)
    arc = [(-e - 7.5 + 6.5 * math.cos(math.radians(x)), z0 - 10 + 6.5 * math.sin(math.radians(x))) for x in range(180, 361, 15)]
    sheet.line([pt(*p) for p in arc], "OUTLINE", lineweight=35)
    sheet.line([pt(c, a.slab - 11), pt(c, seat + 3)], "RIDGE", lineweight=35)
    dim = dict(dimstyle="PLAN", override={"dimlfac": 1 / k}, dxfattribs={"layer": "DIMENSIONS"})
    sheet.m.add_aligned_dim(p1=pt(-e, low(-e)), p2=pt(0, low(0)), distance=-45, **dim).render()
    for u0, u1, z in ((-e, 0, 330), (0, thick, 330)): sheet.m.add_linear_dim(base=(0, pt(0, z - 14)[1]), p1=pt(u0, z), p2=pt(u1, z), **dim).render()

    def note(s, tip, at, left=False):
        sheet.line([pt(*tip), pt(*at)], "OUTLINE", lineweight=9)
        sheet.text(s, pt(*at)[0] + (-8 if left else 8), pt(*at)[1], 15, align=TA.MIDDLE_RIGHT if left else TA.MIDDLE_LEFT)
    note("керемиди, летви и мембрана", (18, top(18) - 3), (0, 441), left=True)
    note("дъсчена обшивка 2,5 см", (2, top(2) - 8.7), (-10, 432), left=True)
    note(f"ребро {a.size['rafter'][0]:.0f}/{a.size['rafter'][1]:.0f} през {a.t.C['roof']['rafter_step'] * 100:.0f} см", (50, low(50) + 5), (54, 394))
    note(f"легло {pw:.0f}/{ph:.0f}, анкер М12 през 1 м", (c + 4, a.slab + 3), (27, 386))
    note(f"плоча {a.slab - a.soffit:.0f} см до стената", (60, a.soffit + 4), (42, 356))
    note(f"пояс {thick}/{belt}", (thick - 4, 350), (42, 346))
    note("челна дъска и улук", (-e + 1, z0 - 25), (-52, 346))
    for z, u in ((a.slab, 88), (z0, -e - 34)):
        sheet.line([pt(u - 9, z), pt(u + 9, z)], "LEVELS"); sheet.text(f"+{z / 100:.2f}".replace(".", ","), *pt(u, z + (2.6 if z > a.slab else -2.6)), 15, layer="LEVELS")
    sheet.text("ДЕТАЙЛ НА СТРЕХАТА, М 1:20", pt(-e - 20, 0)[0], pt(0, 458)[1], 26, align=TA.MIDDLE_LEFT)
