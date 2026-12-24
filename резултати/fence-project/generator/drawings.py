"""Sheets К1 (foundation plan), К2 (reinforcement details), К3 (bar schedule). Model units cm, sheets mm."""
import math
import sys

import ezdxf
import pymupdf
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, pymupdf as pm
from ezdxf.enums import TextEntityAlignment as TA
from ezdxf.math import BoundingBox2d
from shapely.geometry import Point, Polygon, box

import model as m

OUT = sys.argv[1]
STEEL, CONC, BLOCK, SOIL, LEAN, TILE, PALE = (170, 0, 110), (196, 200, 206), (226, 226, 222), (232, 224, 208), (214, 214, 210), (190, 96, 66), (214, 217, 222)
COLOR = {'Ф1': (176, 196, 222), 'Ф2': (240, 200, 130), 'Ф3': (178, 214, 170), 'Ф4': (232, 170, 160)}
WHAT = {'Ф1': 'обикновена колона', 'Ф2': 'ъглова колона', 'Ф3': 'двойна колона при фуга', 'Ф4': 'колона при портал и врата'}
LAYERS = {'BOUNDARY': (1, 50), 'CONCRETE': (7, 25), 'FILL': (7, 0), 'REBAR': (7, 35), 'DIMENSIONS': (5, 18), 'TEXT': (7, 18), 'SHEET': (7, 25), 'GATE': (30, 50), 'VIEWPORTS': (8, 0)}
T, FH, BH, DEPTH = m.T, m.FH, m.BH, m.DEPTH
num = lambda v, d=2: f'{v:.{d}f}'.replace('.', ',')
cm = lambda v: f'{v * 100:g}'
size_name = lambda t: '/'.join(cm(v) for v in (*m.F['types'][t], FH))


def new_doc():
    d = ezdxf.new('R2010', setup=True); d.header['$INSUNITS'] = 5; d.header['$MEASUREMENT'] = 1
    for n, (c, lw) in LAYERS.items(): d.layers.add(n, color=c, lineweight=lw)
    d.layers.get('REBAR').rgb = STEEL; d.layers.get('VIEWPORTS').off()
    d.styles.add('SITE', font='DejaVuSans.ttf'); d.styles.add('SITE_B', font='DejaVuSans-Bold.ttf')
    for nm, h, fac, dec in (('M200', 46, .01, 2), ('C20', 4.4, 1, 0), ('C10', 2.3, 1, 0)):
        s = d.dimstyles.add(nm)
        for k, v in dict(dimtxsty='SITE', dimtxt=h, dimlfac=fac, dimdec=dec, dimdsep=44, dimzin=8 if dec == 0 else 0, dimtsz=h * .35, dimasz=h * .35, dimgap=h * .3, dimexe=h * .4, dimexo=h * .4,
                         dimtad=1, dimtih=0, dimtoh=0, dimclrd=256, dimclre=256, dimclrt=256, dimtfill=1).items(): s.set_dxf_attrib(k, v)
    return d


class Pen:
    def __init__(self, sp, ox=0, oy=0, style='C20', k=100, u=(1, 0)): self.sp, self.o, self.style, self.k, self.u = sp, (ox, oy), style, k, u
    def M(self, p): (c, s), (x, y) = self.u, p; return (self.o[0] + x * c - y * s) * self.k, (self.o[1] + x * s + y * c) * self.k
    def ln(self, pts, layer='CONCRETE', lw=25, close=False, **a): self.sp.add_lwpolyline([self.M(p) for p in pts], close=close, dxfattribs={'layer': layer, 'lineweight': lw, **a})
    def fill(self, pts, rgb, layer='FILL'):
        h = self.sp.add_hatch(dxfattribs={'layer': layer}); h.set_solid_fill(); h.rgb = rgb; h.paths.add_polyline_path([self.M(p) for p in pts], is_closed=True)
    def poly(self, pts, rgb, lw=25): self.fill(pts, rgb); self.ln(pts, lw=lw, close=True)
    def rect(self, x0, y0, x1, y1, rgb, lw=25): self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], rgb, lw)
    def bar(self, pts, lw=35, close=False): self.ln(pts, 'REBAR', lw, close)
    def dot(self, x, y, r=.008): self.fill(list(Point(x, y).buffer(r, 8).exterior.coords)[:-1], STEEL, 'REBAR')
    def text(self, t, p, h, rot=0, align=TA.MIDDLE_CENTER, bold=False, layer='TEXT', **a):
        rot += math.degrees(math.atan2(self.u[1], self.u[0])); self.sp.add_text(t, height=h, rotation=rot, dxfattribs={'layer': layer, 'style': 'SITE_B' if bold else 'SITE', **a}).set_placement(self.M(p), align=align)
    def note(self, p, q, t, h=4.4): self.ln([p, q], 'TEXT', 9); self.text(t, (q[0] + .02, q[1]), h, align=TA.MIDDLE_LEFT)
    def dim(self, p, q, dist): self.sp.add_aligned_dim(p1=self.M(p), p2=self.M(q), distance=dist * self.k, dimstyle=self.style, dxfattribs={'layer': 'DIMENSIONS'}).render()


def dash(P, p, q, layer='BOUNDARY', lw=50, on=.08, off=.035):
    L = math.dist(p, q); t = 0; f = lambda s: (p[0] + (q[0] - p[0]) * s / L, p[1] + (q[1] - p[1]) * s / L)
    while t < L: P.ln([f(t), f(min(t + on, L))], layer, lw); t += on + off


def start_sheet(d, w, h, code, title, sub):
    ps = d.paperspace('Layout1'); d.layouts.rename('Layout1', code); ps = d.paperspace(code); ps.page_setup(size=(w, h), margins=(0, 0, 0, 0), units='mm')
    P = Pen(ps, k=1); P.ln([(8, 8), (w - 8, 8), (w - 8, h - 8), (8, h - 8)], 'SHEET', 35, True)
    P.text(f'{code}  {title}', (16, h - 20), 5.5, align=TA.LEFT, bold=True); P.text(sub, (16, h - 28), 2.8, align=TA.LEFT)
    return ps, P


def viewport(ps, x0, y0, w, h, vx, vy, scale):
    v = ps.add_viewport(center=(x0 + w / 2, y0 + h / 2), size=(w, h), view_center_point=(vx * 100, vy * 100), view_height=h * scale / 10); v.dxf.layer = 'VIEWPORTS'; v.dxf.status = 1


def finish(d, name, w, h):
    d.saveas(f'{OUT}/{name}.dxf'); be = pm.PyMuPdfBackend()
    Frontend(RenderContext(d), be, config=config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.COLOR, lineweight_scaling=1.0)).draw_layout(d.paperspace(d.layout_names_in_taborder()[1]))
    b = be.get_pdf_bytes(layout.Page(w, h, layout.Units.mm, margins=layout.Margins.all(0)), settings=layout.Settings(fit_page=False, scale=1), render_box=BoundingBox2d([(0, 0), (w, h)]))
    open(f'{OUT}/{name}.pdf', 'wb').write(b); pymupdf.open('pdf', b)[0].get_pixmap(dpi=200).save(f'{OUT}/{name}.png')


def stamp(P, x, y, code):
    """Unsigned title block, 100 x 32 mm."""
    P.ln([(x, y), (x + 100, y), (x + 100, y + 32), (x, y + 32)], 'SHEET', 25, True)
    for dy in (8, 16, 24): P.ln([(x, y + dy), (x + 100, y + dy)], 'SHEET', 13)
    for i, (a, b) in enumerate((('Чертеж', code), ('Конструктор (ППП, КИИП)', ''), ('Фаза', 'за проверка и подпис'), ('Обект', 'Масивна ограда, УПИ 1.43'))):
        P.text(a, (x + 2, y + 2.6 + 8 * i), 2.3, align=TA.LEFT); P.text(b, (x + 46, y + 2.6 + 8 * i), 2.3, align=TA.LEFT, bold=True)


# ---------------------------------------------------------------- К1
def footing_poly(p):
    B, L = m.F['types'][p['type']]
    if p['kind'] == 'corner':
        i = m.SIDES.index(p['side']); (x, y), back = m.C['plot'][i], m.C['plot'][i - 1]; d = math.dist((x, y), back)   # skewed to both boundaries
        u, v = p['u'], ((back[0] - x) / d, (back[1] - y) / d); return [(x + a * u[0] + b * v[0], y + a * u[1] + b * v[1]) for a, b in ((0, 0), (L, 0), (L, B), (0, B))]
    q = Pen(None, *p['xy'], k=1, u=p['u']); return [q.M(v) for v in ((-L / 2, -T / 2), (L / 2, -T / 2), (L / 2, B - T / 2), (-L / 2, B - T / 2))]


def sheet_plan():
    d = new_doc(); sp = d.modelspace(); G = Pen(sp, style='M200'); plot = m.C['plot']
    for p in m.SUP: G.poly(footing_poly(p), COLOR[p['type']], 18)
    inner = list(Polygon(plot).buffer(-T, join_style='mitre').exterior.coords)[:-1]
    for i in range(4):
        a, b = plot[i], plot[(i + 1) % 4]; c = min(inner, key=lambda v: math.dist(v, a)); e = min(inner, key=lambda v: math.dist(v, b)); G.poly([a, b, e, c], PALE, 13)
    for p in m.SUP:
        q = Pen(sp, *p['xy'], u=p['u']); w = m.PIL if p['kind'] == 'pillar' else T; y1 = w - T / 2
        for x in ((-m.TWIN / 2, m.TWIN / 2) if p['kind'] == 'joint' else (0,)): q.fill([(x - w / 2, -T / 2), (x + w / 2, -T / 2), (x + w / 2, y1), (x - w / 2, y1)], (60, 60, 66))
    S = Pen(sp, *plot[0], u=m.SUP[0]['u']); g = m.C['gate_pillars']
    x1 = g[0] + m.PIL / 2; S.rect(x1 - 4.4, .45, x1 + 4.4, .85, (205, 205, 205), 13); S.ln([(x1, .65), (x1 + 4, .65)], 'GATE', 70); S.ln([(g[2] + .25, .12), (g[3] - .25, .12)], 'GATE', 70)
    G.ln(plot, 'BOUNDARY', 50, True)
    S.text('портал 4,00', (g[0] + 2.25, 2.4), 46); S.text('врата 1,10', (g[2] + .8, 2.4), 46); S.text('РР', (x1 - 4.9, .65), 46)
    for p in m.SUP:
        q = Pen(sp, *p['xy'], u=p['u']); B = m.F['types'][p['type']][0]; off = (B / 2 - T / 2, B / 2 - T / 2) if p['kind'] == 'corner' else (0, B / 2 + .08)
        flip = 180 if p['side'] == 'north' else 0
        q.text(str(p['id']), off, 40, rot=flip, bold=p['kind'] != 'column')
    for side in m.SIDES:
        P = [p for p in m.SUP if p['side'] == side]; L = P[0]['L']; q = Pen(sp, *P[0]['xy'], u=P[0]['u'], style='M200')
        stops = [0] + [p['s'] for p in P if p['kind'] in ('joint', 'pillar')] + [L]
        flip = -1 if side == 'north' else 1   # keep the lettering upright
        for a, b, off in [(a, b, 2.2) for a, b in zip(stops, stops[1:])] + [(0, L, 3.9)]: q.dim((a, -T / 2) if flip > 0 else (b, -T / 2), (b, -T / 2) if flip > 0 else (a, -T / 2), -flip * off)
    W, H = 420, 594; ps, Q = start_sheet(d, W, H, 'К1', 'ПЛАН НА ФУНДАМЕНТИТЕ, М 1:200', 'Размери в метри между осите на колоните. Номерът до всеки фундамент е номерът на опората. Лист А2.')
    viewport(ps, 10, 14, 330, 540, 15.9, 49.2, 200)
    x, y = 312, 520; n = m.QTY['n']; Q.text('ТИПОВЕ ФУНДАМЕНТ', (x, y), 3.4, align=TA.LEFT, bold=True)
    for t in m.F['types']:
        y -= 10; Q.rect(x, y - 1, x + 7, y + 4, COLOR[t], 13); Q.text(f'{t}  {size_name(t)} см, {n[t]} бр.', (x + 10, y + .8), 2.8, align=TA.LEFT, bold=True); Q.text(WHAT[t], (x + 10, y - 3), 2.4, align=TA.LEFT)
    y -= 14; Q.text('ПОЛЕТА', (x, y), 3.4, align=TA.LEFT, bold=True)
    rows = ['Обикновено поле: 2,50 м ос до ос.', 'При фуга: две колони 25/25 с луфт 2 см', 'върху общ фундамент Ф3.', f'Фуги: {m.QTY["joints"]} бр., през около 25 м.', '', 'Затварящи полета, ос до ос:']
    for s, b in m.RUNS:
        c = [v for v in b if abs(v - m.AXIS) > 1e-6]
        if c: rows.append(f'{m.SIDE_BG[s]}: ' + ' и '.join(num(v) for v in c) + ' м')
    rows += ['Те поемат неточността на границите.']
    for t in rows: y -= 5; Q.text(t, (x, y), 2.4, align=TA.LEFT)
    y -= 14; Q.text('БЕЛЕЖКИ', (x, y), 3.4, align=TA.LEFT, bold=True)
    for t in ('Външното лице на фундаментите лежи', 'на границата. Те се развиват към двора.', 'Рандбалка РБ 25/40 минава непрекъснато', 'под цялата ограда, портала и вратата.', 'РР е основата 40/40 за релсата на портала.', '', 'Границите са снети от снимка на скицата', 'с точност около ±3 %. Преди изкоп', 'геодезист трасира границите и осите.', '', 'Ако дължините се променят, полетата', 'остават 2,50 м, а разликата се поема', 'от затварящите полета до 2,50 м.'):
        y -= 5; Q.text(t, (x, y), 2.4, align=TA.LEFT)
    stamp(Q, W - 8 - 100, 8, 'К1'); finish(d, 'K1-foundation-plan', W, H)


# ---------------------------------------------------------------- К2
def pos(el, i=0): return [r for r in m.BARS if r['el'] == el][i]['pos']


def footing_detail(sp, ox, t):
    P = Pen(sp, ox, 0); B, L = m.F['types'][t]; c = m.S['cover_foundation']; x0 = 0 if t == 'Ф2' else -L / 2
    P.rect(x0, 0, x0 + L, B, CONC, 35)
    nb, nl = math.ceil((L - 2 * c) / .15 - 1e-9) + 1, math.ceil((B - 2 * c) / .15 - 1e-9) + 1
    for i in range(nb): x = x0 + c + (L - 2 * c) * i / (nb - 1); P.bar([(x, c), (x, B - c)], 25)
    for i in range(nl): y = c + (B - 2 * c) * i / (nl - 1); P.bar([(x0 + c, y), (x0 + L - c, y)], 25)
    if t == 'Ф2': P.poly([(0, 0), (L + .15, 0), (L + .15, T), (T, T), (T, B + .15), (0, B + .15)], PALE, 18); cols = [(0, T)]
    else: P.rect(x0 - .12, 0, x0 + L + .12, T, PALE, 18); cols = [(-m.PIL / 2, m.PIL)] if t == 'Ф4' else [(-m.TWIN / 2 - T / 2, T), (m.TWIN / 2 - T / 2, T)] if t == 'Ф3' else [(-T / 2, T)]
    for x, w in cols:
        P.rect(x, 0, x + w, w, (165, 170, 178), 35); k = .05; mid = [.5] if t == 'Ф4' else []
        for a in [0, 1] + mid:
            for b in [0, 1] + mid:
                if (a, b) != (.5, .5): P.dot(x + k + a * (w - 2 * k), k + b * (w - 2 * k), .011)
    P.ln([(x0 - (.0 if t == 'Ф2' else .2), 0), (x0 + L + .25, 0)], 'BOUNDARY', 60)
    if t == 'Ф2': P.ln([(0, 0), (0, B + .25)], 'BOUNDARY', 60)
    P.dim((x0, 0), (x0 + L, 0), -.1); P.dim((x0, 0), (x0, B), .2)
    r = pos(t); e = x0 + L; two = t in ('Ф1', 'Ф4')
    P.note((e - c, B - .22), (e + .22, B - .1), f'поз. {r}: {nb}Ø12' if two else f'поз. {r}: {nb + nl}Ø12'); P.text('през 15 см', (e + .24, B - .2), 4.4, align=TA.MIDDLE_LEFT)
    if two: P.note((e - .2, B - .42), (e + .22, B - .38), f'поз. {r + 1}: {nl}Ø12'); P.text('през 15 см', (e + .24, B - .48), 4.4, align=TA.MIDDLE_LEFT)
    k = 'К2' if t == 'Ф4' else 'К1'; P.note((cols[-1][0] + cols[-1][1] - .04, .2), (e + .22, .45), ('2 × ' if t == 'Ф3' else '') + f'{k} {"50/50" if t == "Ф4" else "25/25"}'); P.note((e + .08, .1), (e + .22, .2), 'РБ 25/40')


def wall_section(sp, ox):
    P = Pen(sp, ox, 0); bot = -DEPTH; FB = m.F['types']['Ф1'][0]; top = 1.92
    P.fill([(-.42, bot - .13), (FB + .2, bot - .13), (FB + .2, 0), (-.42, 0)], SOIL); P.rect(0, bot - .1, FB + .1, bot, LEAN, 13); P.rect(0, bot, FB, -BH, CONC, 35); P.rect(0, -BH, T, top, CONC, 35)
    P.poly([(0, 1.92), (.35, 1.92), (.35, 1.96), (0, 2.0)], TILE); P.ln([(-.42, 0), (0, 0)], lw=60); P.ln([(T, 0), (FB + .2, 0)], lw=60)
    P.bar([(.05, bot + .2), (.05, bot + .055), (FB - .05, bot + .055), (FB - .05, bot + .2)], 50); nl = math.ceil((FB - .1) / .15) + 1
    for i in range(nl): P.dot(.062 + (FB - .124) * i / (nl - 1), bot + .073)
    P.bar([(.05, 1.88), (.05, bot + .09), (.45, bot + .09)], 50); P.bar([(.2, 1.88), (.2, bot + .115), (.6, bot + .115)], 50)
    for i in range(14): P.bar([(.035, bot + .17 + .2 * i), (.215, bot + .17 + .2 * i)], 25)
    for y0, y1 in ((1.715, 1.885), (-.365, -.035)):
        P.bar([(.035, y0), (.215, y0), (.215, y1), (.035, y1)], 25, True)
        for x in (.065, .185):
            for y in (y0 + .018, y1 - .018): P.dot(x, y, .009)
    dash(P, (0, bot - .12), (0, 2.15)); P.text('граница', (-.05, 1.3), 4.4, rot=90, color=1); P.text('двор', (1.2, .06), 4.4); P.text('подложен бетон C12/15, 10 см', (.8, bot - .05), 4.2)
    P.dim((0, 0), (0, 2.0), .2); P.dim((0, -BH), (0, 0), .2); P.dim((0, bot), (0, -BH), .2)
    for p, q, t in (((.3, 1.95), (.5, 2.04), 'шапка с наклон към двора'), ((.215, 1.8), (.5, 1.82), f'пояс П: поз. {pos("П")} и {pos("П", 1)}'), ((.2, 1.4), (.5, 1.45), f'поз. {pos("К1")}: 4Ø14'), ((.215, 1.07), (.5, 1.1), f'поз. {pos("К1", 1)}: Ø8 през 20 см'),
                    ((.215, -.2), (.5, -.2), f'рандбалка РБ: поз. {pos("РБ")} и {pos("РБ", 1)}'), ((1.15, bot + .073), (.95, bot + .3), f'поз. {pos("Ф1")} и {pos("Ф1", 1)}')): P.note(p, q, t)


def long_section(sp, ox):
    P = Pen(sp, ox, 0); bot = -DEPTH; J = 0; c1 = -(m.AXIS + m.TWIN / 2); x0, x1 = c1 - .75, 1.25; top = 1.92
    P.fill([(x0, bot - .13), (x1, bot - .13), (x1, 0), (x0, 0)], SOIL)
    for c, t in ((c1, 'Ф1'), (J, 'Ф3')):
        L = m.F['types'][t][1]; P.rect(c - L / 2 - .1, bot - .1, c + L / 2 + .1, bot, LEAN, 13); P.rect(c - L / 2, bot, c + L / 2, -BH, CONC, 35)
        P.bar([(c - L / 2 + .05, bot + .2), (c - L / 2 + .05, bot + .073), (c + L / 2 - .05, bot + .073), (c + L / 2 - .05, bot + .2)], 50); n = math.ceil((L - .1) / .15 - 1e-9) + 1
        for i in range(n): P.dot(c - L / 2 + .062 + (L - .124) * i / (n - 1), bot + .055)
    P.rect(x0 + .05, -BH, x1 - .05, 0, CONC, 35); cols = [c1, -m.TWIN / 2, m.TWIN / 2]; panels = [(x0 + .05, c1 - T / 2), (c1 + T / 2, -m.TWIN / 2 - T / 2), (m.TWIN / 2 + T / 2, x1 - .05)]
    for a, b in panels:
        P.rect(a, 0, b, 1.68, BLOCK, 18); P.rect(a, 1.68, b, top, CONC, 25)
        for i in range(8):
            if i: P.ln([(a, .21 * i), (b, .21 * i)], lw=9)
            step = .409; x = (b if a < c1 - .3 else a) ; s = -1 if a < c1 - .3 else 1; k = step * (1 if i % 2 == 0 else .5)
            while k < b - a - .02: P.ln([(x + s * k, .21 * i), (x + s * k, .21 * (i + 1))], lw=9); k += step
        for i in (2, 4, 6): P.bar([(a - (.2 if a > x0 + .1 else 0), .21 * i), (b + (.2 if b < x1 - .1 else 0), .21 * i)], 30)
        for y in (1.733, 1.867): P.bar([(a, y), (b, y)], 40)
        k = a + .1
        while k < b: P.bar([(k, 1.715), (k, 1.885)], 20); k += .25
    for c in cols:
        P.ln([(c - T / 2, 0), (c - T / 2, top)], lw=35); P.ln([(c + T / 2, 0), (c + T / 2, top)], lw=35); P.fill([(c - T / 2, 0), (c + T / 2, 0), (c + T / 2, top), (c - T / 2, top)], CONC)
        for s in (-1, 1): P.bar([(c + s * .075, 1.88), (c + s * .075, bot + .09)], 50)
        for i in range(14): P.bar([(c - .09, bot + .17 + .2 * i), (c + .09, bot + .17 + .2 * i)], 25)
    P.ln([(-.01, 0), (-.01, 2)], lw=50, color=1); P.ln([(.01, 0), (.01, 2)], lw=50, color=1)
    for a, b in ((x0 + .05, -.01), (.01, x1 - .05)): P.rect(a, 1.92, b, 2.0, TILE)
    for y in (-.053, -.347): P.bar([(x0 + .05, y), (x1 - .05, y)], 50)
    k = x0 + .15
    while k < x1 - .06:
        if min(abs(k - c) for c in cols) > .13: P.bar([(k, -.365), (k, -.035)], 22)
        k += .2
    P.ln([(x0, 0), (x1, 0)], lw=60); P.dim((c1, 2.0), (-m.TWIN / 2, 2.0), .1); mid = (c1 - .1) / 2
    for y, t in ((-.52, 'РБ: 2Ø12 горе и 2Ø12 долу,'), (-.62, 'стремена Ø8 през 20 см'), (-.76, 'зид: 2Ø6 във фугата'), (-.86, f'на всеки 2 реда, поз. {pos("Зид")}')): P.text(t, (mid - .02, y), 4.4)
    P.text('фуга 2 см', (.36, 2.12), 4.4, color=1); P.ln([(.0, 2.02), (.12, 2.1)], lw=9, color=1)


def cross_sections(sp, ox):
    P = Pen(sp, ox, 0, 'C10'); c = m.S['cover']
    def cut(x, y, w, h, bars, head, lines, r=.007):
        P.rect(x, y, x + w, y + h, CONC, 35); P.bar([(x + c, y + c), (x + w - c, y + c), (x + w - c, y + h - c), (x + c, y + h - c)], 40, True); q = c + .008 + r
        for u, v in bars: P.dot(x + q + u * (w - 2 * q), y + q + v * (h - 2 * q), r)
        P.text(head, (x + w / 2, y + h + .085), 2.6, bold=True)
        for i, t in enumerate(lines): P.text(t, (x + w / 2, y + h + .052 - .03 * i), 2.2)
        P.dim((x, y), (x + w, y), -.035); P.dim((x, y), (x, y + h), .035)
    four = [(0, 0), (1, 0), (1, 1), (0, 1)]; eight = four + [(.5, 0), (.5, 1), (0, .5), (1, .5)]
    b = lambda e, i=0: next(r for j, r in enumerate([r for r in m.BARS if r['el'] == e]) if j == i)
    cut(.08, .78, .25, .25, four, 'К1 25/25', (f'поз. {pos("К1")}: 4Ø14', f'поз. {pos("К1", 1)}: Ø8/20')); cut(.60, .78, .25, .4, four, 'РБ 25/40', (f'поз. {pos("РБ")}: 4Ø12', f'поз. {pos("РБ", 1)}: Ø8/20'), .006); cut(1.12, .78, .25, .24, four, 'П 25/24', (f'поз. {pos("П")}: 4Ø10', f'поз. {pos("П", 1)}: Ø8/25'), .005)
    cut(.08, .07, .5, .5, eight, 'К2 50/50', (f'поз. {pos("К2")}: 8Ø14', f'поз. {pos("К2", 1)} и {pos("К2", 2)}: Ø8/20')); P.bar([(.33, .105), (.33, .535)], 25); P.bar([(.115, .32), (.545, .32)], 25)
    cut(.90, .07, .4, .4, four, 'РР 40/40', (f'поз. {pos("РР")}: 4Ø12', f'поз. {pos("РР", 1)}: Ø8/25'), .006)


def sheet_details():
    d = new_doc(); sp = d.modelspace(); W, H = 594, 420
    for i, t in enumerate(m.F['types']): footing_detail(sp, 10 * i, t)
    wall_section(sp, 50); long_section(sp, 60); cross_sections(sp, 70)
    ps, Q = start_sheet(d, W, H, 'К2', 'ФУНДАМЕНТИ, КОЛОНИ, РАНДБАЛКА И ПОЯС: АРМИРОВКА', 'Размери в сантиметри. Позициите са от спецификацията в К3. Ø8/20 значи диаметър 8 мм през 20 см. Лист А2.')
    for i, t in enumerate(m.F['types']):
        x = 16 + 141 * i; Q.text(f'{t}  {size_name(t)}, {m.QTY["n"][t]} бр., М 1:20', (x, 376), 3.2, align=TA.LEFT, bold=True); Q.text(WHAT[t], (x, 370.5), 2.4, align=TA.LEFT)
        viewport(ps, x, 262, 138, 105, 10 * i + (1.05 if t == 'Ф2' else .32), .82, 20)
    for t, x in (('РАЗРЕЗ ПРЕЗ КОЛОНА К1, М 1:20', 16), ('НАДЛЪЖЕН РАЗРЕЗ С ФУГА, М 1:20', 150), ('СЕЧЕНИЯ, М 1:10', 404)): Q.text(t, (x, 250), 3.2, align=TA.LEFT, bold=True)
    viewport(ps, 14, 80, 126, 166, 50.75, .55, 20); viewport(ps, 148, 80, 250, 166, 60 - .92, .55, 20); viewport(ps, 402, 108, 182, 138, 70.86, .66, 10)
    y = 66; Q.text('МАТЕРИАЛИ', (16, y), 3.2, align=TA.LEFT, bold=True); Q.text('ИЗПЪЛНЕНИЕ', (200, y), 3.2, align=TA.LEFT, bold=True)
    for i, t in enumerate(('Бетон C25/30, подложен бетон C12/15.', 'Стомана B500B.', 'Покритие: 5 см във фундамента, 3,5 см в другите елементи.', 'Бетонни тухли 20/25/40 см, разтвор M5.', 'Колоните и поясът се мажат от двете страни.')): Q.text(t, (16, y - 6 - 5.4 * i), 2.5, align=TA.LEFT)
    for i, t in enumerate(('Прътите на колоните слизат до мрежата, без снаждане.', 'Първо се зида, после се бетонират колоните и поясът.', 'Снаждане: 60 см за Ø12, 50 см за Ø10, разместено.', 'В ъглите РБ и П се свързват с Г-образни пръти.', 'Фугата прекъсва зида, пояса и шапката, но не и РБ.', 'Изкопът до съседите се прави на участъци до 5 м.', 'Почвата под фундамента се приема от конструктора.')): Q.text(t, (200, y - 6 - 5.4 * i), 2.5, align=TA.LEFT)
    stamp(Q, W - 108, 8, 'К2'); finish(d, 'K2-reinforcement', W, H)


# ---------------------------------------------------------------- К3
def shape(P, x, y, r):
    """Bar sketch in a 62 x 9 mm cell with its dimensions in cm."""
    s, dm = r['shape'], [cm(round(v, 3)) for v in r['dims']]; t = lambda a, p, **k: P.text(a, p, 2.1, **k)
    if s == 'I': P.bar([(x + 6, y + 3), (x + 56, y + 3)], 40); t(dm[0], (x + 31, y + 5.2))
    if s == 'U': P.bar([(x + 14, y + 7), (x + 14, y + 2), (x + 48, y + 2), (x + 48, y + 7)], 40); t(dm[1], (x + 31, y + 4.4)); t(dm[0], (x + 10, y + 4.6)); t(dm[2], (x + 52, y + 4.6))
    if s == 'L': P.bar([(x + 6, y + 2), (x + 46, y + 2), (x + 46, y + 7.4)], 40); t(dm[0], (x + 26, y + 4.4)); t(dm[1], (x + 51, y + 4.8))
    if s == 'S': P.bar([(x + 14, y + 6), (x + 11, y + 6), (x + 11, y + 3), (x + 51, y + 3), (x + 51, y + 6), (x + 48, y + 6)], 40); t(dm[0], (x + 31, y + 5.2))
    if s == 'O': P.bar([(x + 22, y + 1.6), (x + 40, y + 1.6), (x + 40, y + 7.4), (x + 22, y + 7.4)], 40, True); P.bar([(x + 22, y + 7.4), (x + 25, y + 5.2)], 40); t(dm[0], (x + 31, y + 4.3)); t(dm[1], (x + 45, y + 4.5))


def sheet_schedule():
    d = new_doc(); W, H = 420, 297; ps, Q = start_sheet(d, W, H, 'К3', 'СПЕЦИФИКАЦИЯ НА АРМИРОВКАТА', 'Стомана B500B. Размерите на формите са в сантиметри. Теглото е теоретично, без фира. Лист А3.')
    cols = [16, 28, 58, 124, 138, 160, 186, 212, 238]; y = 256; rh = 10.6
    for x, t in zip(cols, ('Поз.', 'Елемент', 'Форма', 'Ø', 'Брой', 'Дължина, м', 'Общо, м', 'Тегло, кг')): Q.text(t, (x + 1, y + 2), 2.4, align=TA.LEFT, bold=True)
    Q.ln([(16, y), (238, y)], 'SHEET', 35)
    names = {'К1': 'Колона К1', 'К2': 'Колона К2', 'РБ': 'Рандбалка РБ', 'РБ ъгъл': 'РБ, ъгли', 'П': 'Пояс П', 'П ъгъл': 'П, ъгли', 'РР': 'Основа релса РР', 'Зид': 'Зид, във фуги'}
    for r in m.BARS:
        y -= rh; Q.ln([(16, y), (238, y)], 'SHEET', 9); shape(Q, 58, y + .8, r)
        for x, t in zip(cols, (str(r['pos']), names.get(r['el'], 'Фундамент ' + r['el']), None, str(r['d']), str(r['n']), num(r['l']), num(r['total'], 0), num(r['kg'], 0))):
            if t: Q.text(t, (x + 1, y + 4), 2.4, align=TA.LEFT)
    x, y = 262, 256; Q.text('ОБЩО ПО ДИАМЕТРИ', (x, y + 2), 3.2, align=TA.LEFT, bold=True); Q.ln([(x, y - 1), (404, y - 1)], 'SHEET', 35)
    for t, dx in (('Диаметър', 0), ('Дължина, м', 40), ('кг/м', 78), ('Тегло, кг', 106)): Q.text(t, (x + dx, y - 6), 2.4, align=TA.LEFT, bold=True)
    y -= 6
    for D in sorted({r['d'] for r in m.BARS}):
        y -= 7; g = [r for r in m.BARS if r['d'] == D]
        for t, dx in ((f'Ø{D}', 0), (num(sum(r['total'] for r in g), 0), 40), (num(m.MASS[D], 3), 78), (num(sum(r['kg'] for r in g), 0), 106)): Q.text(t, (x + dx, y), 2.6, align=TA.LEFT)
    y -= 4; Q.ln([(x, y), (404, y)], 'SHEET', 25); y -= 6; Q.text('Всичко', (x, y), 3, align=TA.LEFT, bold=True); Q.text(num(sum(r['kg'] for r in m.BARS), 0) + ' кг', (x + 106, y), 3, align=TA.LEFT, bold=True)
    y -= 16; Q.text('БЕЛЕЖКИ', (x, y), 3.2, align=TA.LEFT, bold=True)
    for t in ('Пръти поз. ' + f'{pos("РБ")} и {pos("П")} са цели по 12 м. Броят включва снаждането.', 'Дължината на стремената включва куки от 10 см.', 'Преди заявка дължините се проверяват след трасиране на границите.', 'Поз. ' + str(pos('К2', 2)) + ' са шпилки за средните пръти на К2.'): y -= 6; Q.text(t, (x, y), 2.4, align=TA.LEFT)
    stamp(Q, W - 108, 8, 'К3'); finish(d, 'K3-bar-schedule', W, H)


if __name__ == '__main__':
    sheet_plan(); sheet_details(); sheet_schedule()
