"""Sheets О1 (radiators and pipes, 1:50), О2 (scheme), О3 (boiler room, 1:20). python sheets.py OUT"""
import math
import sys

import model as m

import drawings as ee
from draw import Pen, num
from ezdxf.enums import TextEntityAlignment as TA
from shapely.geometry import LineString, box
from shapely.ops import unary_union

e, C, R, V, B, F, D = m.e, m.C, m.R, m.V, m.B, m.F, m.C['dhw']
HOT, COLD, WALL, STEEL, PLACE = (205, 40, 40), (30, 90, 190), (120, 122, 128), (225, 229, 234), (246, 240, 230)
ee.DATE = 'декември 2026, по разпределение v23'
LEFT = TA.MIDDLE_LEFT
mm = lambda r: f'{r["kind"]}/{r["height"] * 1000:.0f}/{r["length"] * 1000:.0f}'
hot = lambda p, pts, lw=40: p.ln(pts, 'PIPE_SUPPLY', lw)
cold = lambda p, pts, lw=40: p.ln(pts, 'PIPE_RETURN', lw)


def sheet(*a):
    s = ee.Sheet(*a)
    for n, c in (('PIPE_SUPPLY', HOT), ('PIPE_RETURN', COLD), ('PIPE_WATER', (0, 140, 90))): s.d.layers.add(n, color=7, lineweight=40).rgb = c
    return s


def table(p, x, y, widths, rows, h=2.3, step=5):
    for i, row in enumerate(rows):
        yy = y - i * step
        if i == 0: p.fill([(x, yy - step), (x + sum(widths), yy - step), (x + sum(widths), yy), (x, yy)], (227, 232, 239))
        xx = x
        for w, t in zip(widths, row): p.text(str(t), (xx + 1.5, yy - step / 2), h, align=LEFT, bold=i == 0); xx += w
        p.ln([(x, yy - step), (x + sum(widths), yy - step)], 'SHEET', 9)
    return y - len(rows) * step


def notes(p, x, y, title, lines, h=2.5, step=4.6):
    p.text(title, (x, y), 3, align=LEFT, bold=True)
    for i, t in enumerate(lines, 1): p.text(t, (x, y - i * step), h, align=LEFT)
    return y - (len(lines) + 1) * step


def body(r):
    """Outline of a radiator in plan, 4 cm off the wall."""
    x, y = r['at']; a, g, d = r['length'] / 2, .04, r['depth']
    return {'W': box(x + g, y - a, x + g + d, y + a), 'E': box(x - g - d, y - a, x - g, y + a), 'S': box(x - a, y + g, x + a, y + g + d), 'N': box(x - a, y - g - d, x + a, y - g)}[r['wall']]


def plan(p, s):
    p.shape(e.GARAGE, (238, 240, 243), lw=0)
    holes = unary_union([box(*[v / 100 for v in o[:4]]) for o in e.PLAN['openings25'] + e.PLAN['openings12']]); p.shape(unary_union(e.WALLS25 + e.WALLS12).difference(holes), WALL, lw=18)
    outer = e.HEATED.difference(e.MASONRY.union(e.GARAGE)); p.shape(outer, None, lw=9)
    for o in e.PLAN['openings25']:
        if o[6] == 'прозорец': p.shape(box(*[v / 100 for v in o[:4]]), (190, 220, 240), lw=9)
    for x0, y0, x1, y1 in ([v / 100 for v in q] for q in e.PLAN['chimneys']): p.rect(x0, y0, x1, y1, (255, 255, 255), 18); p.ln([(x0, y0), (x1, y1)], lw=9); p.ln([(x0, y1), (x1, y0)], lw=9)


def o1(out):
    s = sheet('О1', 'РАДИАТОРИ И ТРЪБИ, М 1:50', f'Радиаторна мрежа {C["supply"]:.0f}/{C["return"]:.0f} °C, сметната за −{abs(m.OUTSIDE):.0f} °C навън. Тръбите вървят в топлоизолацията на пода. Червено: подаване. Синьо: връщане.', 'O1-radiators-pipes', (841, 594))
    p = Pen(s.sp, scale=50); s.view(14, 70, 372, 470, -.55, -.75, 50); plan(p, s)
    for k, w in C['manifolds'].items():
        line = LineString([*w['main'], w['at']]); hot(p, list(line.coords), 60); cold(p, list(line.parallel_offset(.08, 'right', join_style='mitre').coords), 60)
        x, y = w['at']; h = w['width'] / 2; p.rect(x + .01, y - h, x + .13, y + h, (255, 255, 255), 35); p.tag(w['name'], (x - .33, y), 3.2, bold=True)
    for r in m.RADIATORS:
        q = body(r); x, y = r['at']; line = LineString([C['manifolds'][r['from']]['at'], *r['via'], ((q.bounds[0] + q.bounds[2]) / 2 if r['wall'] in 'SN' else q.bounds[0] if r['wall'] == 'E' else q.bounds[2], (q.bounds[1] + q.bounds[3]) / 2 if r['wall'] in 'EW' else q.bounds[3] if r['wall'] == 'S' else q.bounds[1])])
        hot(p, list(line.coords), 18); cold(p, list(line.parallel_offset(.05, 'right', join_style='mitre').coords), 18); p.shape(q, (255, 206, 120), lw=30)
        dx, dy = {'W': (.42, 0), 'E': (-.42, 0), 'S': (0, .36), 'N': (0, -.36)}[r['wall']]; rot = 90 if r['wall'] in 'EW' else 0; k = .16
        p.tag(f'{r["id"]}  {mm(r)}', (x + dx, y + dy), 2.3, rot, bold=True); p.tag(f'{r["given"]:.0f} W', (x + dx * (1 + k / .42) + (0 if rot else 0), y + dy * (1 + k / .36)), 2.1, rot)
    where = {'hall': (9.55, 3.0), 'office': (13.6, 3.6), 'lobby': (11.75, 6.35), 'wc': (14.75, 6.32), 'living': (12.2, 11.2), 'corridor': (6.75, 15.75), 'bath_e': (11.55, 15.75), 'child_s': (4.3, 12.6), 'child_n': (3.9, 18.4), 'bath_w': (6.65, 19.4), 'wardrobe': (8.45, 20.2), 'bedroom': (12.0, 19.9)}
    for k, x in m.ROOMS.items():
        a, c = where[k]; small = k in ('lobby', 'wc', 'bath_w', 'bath_e', 'wardrobe', 'corridor'); h = 2.2 if small else 3; g = h * .055
        p.tag(x['name'], (a, c + g), h, bold=True); p.tag(f'{x["t"]:.0f} °C, {x["load"]:.0f} W', (a, c - g), h * .85)
    p.tag('Котелно', (5.9, 9.6), 2.6, bold=True); p.tag('лист О3', (5.9, 9.3), 2.2); p.tag('Гараж', (3.8, 3.2), 3); p.tag('Склад', (2.7, 9.0), 3)
    P = s.P; x = 402
    P.text('Топлинен товар по стаи', (x, 545), 3, align=LEFT, bold=True)
    y = table(P, x, 540, (52, 20, 20, 24, 28, 28, 28), [('Помещение', 't, °C', 'Площ, м²', 'Товар, W', 'Отдаване, W', 'Радиатори', 'Запас')] + [(x_['name'], f'{x_["t"]:.0f}', num(x_['area'], 1), f'{x_["load"]:.0f}', f'{m.GIVEN[k]:.0f}' if k in m.GIVEN else 'от антрето', ', '.join(r['id'] for r in m.RADIATORS if r['room'] == k), f'{(m.GIVEN[k] / x_["load"] - 1) * 100:.0f} %' if k in m.GIVEN else '') for k, x_ in m.ROOMS.items()] + [('Общо', '', num(e.FLOOR, 1), f'{m.LOAD:.0f}', f'{sum(m.GIVEN.values()):.0f}', '', '')])
    P.text('Радиатори', (x, y - 9), 3, align=LEFT, bold=True)
    y = table(P, x, y - 14, (14, 50, 16, 20, 20, 24, 24, 26), [('Знак', 'Тип/височина/дължина', 'Кръг', 'Нужно, W', 'Дава, W', 'Дебит, л/ч', 'Тръба, м', 'Загуба, kPa')] + [(r['id'], mm(r), C['manifolds'][r['from']]['name'], f'{r["need"]:.0f}', f'{r["given"]:.0f}', f'{r["flow"]:.0f}', num(r['pipe'], 1), num(r['dp'] / 1000, 1)) for r in m.RADIATORS])
    P.text('Колектори', (x, y - 9), 3, align=LEFT, bold=True); rows = m.CIRCUIT['rows']
    y = table(P, x, y - 14, (20, 30, 36, 40, 40), [('Знак', 'Кръгове', 'Дебит, л/ч', 'Захранване', 'Скорост, m/s')] + [(C['manifolds'][k]['name'], sum(r['from'] == k for r in m.RADIATORS), f'{v["flow"]:.0f}', 'Ø26×3', num(v['v'])) for k, v in rows.items()])
    notes(P, x + 218, 545, 'Изпълнение', ['Стоманени панелни радиатори по EN 442 с термостатен', 'вентил, секретен вентил и ръчен обезвъздушител.', f'Долният ръб е на {C["radiator"]["z0"] * 100:.0f} см от пода, задната страна на 4 см от стената.', '',
        'Тръби към радиаторите: многослойни Ø16×2, плътни за', 'кислород, без снаждане в пода, с изолация 9 мм.', 'Тръби до колекторите: многослойни Ø26×3 с изолация 20 мм.', 'Те влизат в 10-сантиметровия слой EPS 150. Каналите', 'се дозапълват, за да няма празнини под замазката.', '',
        'Преминаванията през зид са в гилзи. През вратите тръбите', 'минават без гилза, под изолация.', '', 'Двата колектора са на стената в антрето и коридора, с', 'дебитомери, обезвъздушители и кранове за източване.', '',
        'Мрежата е по-ниска от отворения съд: най-горният', f'радиатор свършва на +{num(m.vessel()["top_radiator"])}, а водата в съда е на +{num(m.vessel()["cold"])}.', '', 'Проба: 24 часа с вода при 0,6 MPa за тръбите в пода,', 'преди свързване с отворения съд и преди замазката.'])
    s.save(out); return s


# ---------------------------------------------------------------- scheme
class Scheme:
    """Symbols on a sheet measured in paper millimetres."""
    def __init__(self, p): self.p = p; self.q = lambda pts: [(x / 100, y / 100) for x, y in pts]
    def pipe(self, pts, kind='PIPE_SUPPLY', lw=50): self.p.ln(self.q(pts), kind, lw)
    def dash(self, pts, kind='PIPE_WATER'): self.p.dash(self.q(pts), kind, 35)
    def box(self, x0, y0, x1, y1, rgb=(255, 255, 255), lw=35): self.p.rect(x0 / 100, y0 / 100, x1 / 100, y1 / 100, rgb, lw)
    def text(self, t, x, y, h=2.5, align=TA.MIDDLE_CENTER, bold=False, rot=0): self.p.text(t, (x / 100, y / 100), h, rot, align, bold)
    def round(self, x, y, r, rgb=(255, 255, 255)):
        pts = [(x + r * math.cos(a * math.pi / 18), y + r * math.sin(a * math.pi / 18)) for a in range(36)]; self.p.fill(self.q(pts), rgb); self.p.ln(self.q(pts), 'SHEET', 30, True)
    def pump(self, x, y, d=(1, 0)):
        self.round(x, y, 4.2); a, c = d; self.p.fill(self.q([(x + a * 3.8, y + c * 3.8), (x - a * 2 - c * 3.2, y - c * 2 + a * 3.2), (x - a * 2 + c * 3.2, y - c * 2 - a * 3.2)]), (40, 44, 52))
    def valve(self, x, y, up=False, check=False):
        w, h = 3, 1.9; T = lambda i, j: (x + (j if up else i), y + (i if up else j)); pts = [T(-w, -h), T(-w, h), T(w, -h), T(w, h)]
        self.p.fill(self.q(pts), (255, 255, 255)); self.p.ln(self.q(pts), 'SHEET', 30, True)
        if check: self.p.fill(self.q([T(-w, -h), T(-w, h), T(0, 0)]), (40, 44, 52))
    def num(self, n, x, y): self.round(x, y, 3.3, (255, 246, 214)); self.text(str(n), x, y, 2.6, bold=True)


def o2(out):
    v, c, pl = m.vessel(), m.CIRCUIT, m.plant()
    s = sheet('О2', 'СХЕМА НА ИНСТАЛАЦИЯТА, БЕЗ МАЩАБ', 'Отворена система. Пътят на топлата вода от котела до отворения съд и до буферния съд е без кранове.', 'O2-scheme', (594, 420)); s.view(0, 0, 594, 420, 0, 0, 10); q = Scheme(Pen(s.sp, scale=10)); S, T, W = 'PIPE_SUPPLY', 'PIPE_RETURN', 'PIPE_WATER'
    y0 = 118
    q.pipe([(20, y0 - 6), (404, y0 - 6)], 'SHEET', 35); q.text(f'под на котелното +{num(R["floor"])}', 330, y0 - 11, 2.2, LEFT)
    q.box(60, y0, 110, y0 + 68, STEEL); q.text('КОТЕЛ', 85, y0 + 42, 3.2, bold=True); q.text(f'{B["power"] / 1000:.0f} kW', 85, y0 + 36); q.text('дърва', 85, y0 + 31)
    vy = 318; q.box(36, vy, 106, vy + 30, (236, 246, 255)); q.pipe([(36, vy + 10), (106, vy + 10)], W, 13); q.text('ОТВОРЕН СЪД', 68, vy + 23, 3, bold=True); q.text(f'{v["volume"]:.0f} л', 68, vy + 17)
    q.pipe([(92, y0 + 68), (92, vy)]); q.pipe([(92, 252), (230, 252)]); q.text(f'предпазна подаваща DN {C["safety"]["min"]}', 88.5, 262, 2.2, rot=90); q.text('DN 32, възход към съда', 160, 255.5, 2.2)
    q.pipe([(48, vy), (48, y0 - 3), (124, y0 - 3), (124, y0 + 10)], T); q.text(f'предпазна връщаща DN {C["safety"]["min"]}', 44, 235, 2.2, rot=90)
    q.pipe([(106, vy + 24), (138, vy + 24), (138, y0 + 8)], W, 40); q.text('преливник DN 32', 134.5, 285, 2.2, rot=90); q.pipe([(106, vy + 10), (148, vy + 10), (148, y0 + 8)], W, 25); q.valve(148, y0 + 30, True); q.text('сигнална DN 15', 151.5, 285, 2.2, rot=90)
    q.pipe([(133, y0 + 6), (153, y0 + 6), (146, y0), (140, y0), (133, y0 + 6)], 'SHEET', 30); q.pipe([(143, y0), (143, y0 - 14)], W, 40); q.text('към подовия сифон', 146, y0 - 13, 2.2, LEFT)
    q.pipe([(84, vy + 30), (84, vy + 40), (92, vy + 40), (92, vy + 35)], W, 25); q.text('въздух DN 20', 96, vy + 39, 2.2, LEFT)
    q.pipe([(110, y0 + 10), (230, y0 + 10)], T); q.valve(168, y0 + 10); q.box(180, y0 + 3, 206, y0 + 17); q.pump(187, y0 + 10, (-1, 0)); q.text('65 °C', 198, y0 + 10, 2.3); q.valve(216, y0 + 10); q.pipe([(199, y0 + 17), (199, 252)], S); q.text('топла вода за подгряване на връщането', 196.5, 212, 2.1, rot=90)
    q.pipe([(20, y0 + 56), (60, y0 + 56)], W, 30); q.valve(34, y0 + 56); q.text('студена вода', 14, y0 + 52, 2.1, LEFT); q.pipe([(60, y0 + 48), (26, y0 + 48), (26, y0 + 2)], W, 30); q.text('към сифона', 23, y0 + 24, 2.1, rot=90)
    q.pipe([(158, y0 + 10), (158, y0 - 24), (60, y0 - 24)], W, 30); q.valve(120, y0 - 24); q.valve(134, y0 - 24, check=True); q.valve(106, y0 - 24); q.text('пълнене от водопровода през маркуч, с кранове и възвратен клапан', 60, y0 - 29, 2.1, LEFT)
    q.box(230, y0, 292, y0 + 152, STEEL); q.text('БУФЕРЕН СЪД', 261, y0 + 82, 3.2, bold=True); q.text(f'{F["volume"]} л', 261, y0 + 75); q.text(f'{F["hot"]} °C горе', 261, y0 + 140, 2.3); q.text(f'{F["cold"]} °C долу', 261, y0 + 14, 2.3)
    q.box(330, y0, 372, y0 + 78, (238, 250, 244)); q.text('БОЙЛЕР', 351, y0 + 66, 3, bold=True); q.text(f'{D["volume"]} л', 351, y0 + 60); q.pipe([(330, y0 + 50), (362, y0 + 46), (338, y0 + 40), (362, y0 + 34), (338, y0 + 28), (330, y0 + 24)], S, 35)
    q.pipe([(292, 226), (312, 226), (312, y0 + 50), (330, y0 + 50)]); q.pump(312, 198, (0, -1)); q.valve(312, 212, True); q.pipe([(330, y0 + 24), (318, y0 + 24), (318, y0 + 6), (292, y0 + 6)], T); q.valve(304, y0 + 6, check=True)
    q.box(372, y0 + 14, 380, y0 + 20, (255, 220, 120)); q.text(f'{D["heater"] / 1000:.0f} kW ток', 382, y0 + 17, 2.2, LEFT); q.pipe([(351, y0 + 78), (351, y0 + 92), (384, y0 + 92)], W, 35); q.text('гореща вода', 386, y0 + 92, 2.2, LEFT)
    q.pipe([(404, y0 + 4), (372, y0 + 4)], W, 35); q.text('студена вода, предпазен клапан 0,6 MPa', 374, y0 - 1, 2.1, LEFT)
    q.pipe([(292, 252), (514, 252)]); q.valve(388, 252); q.box(402, 246, 414, 258); q.text('М', 408, 252, 3, bold=True); q.pump(428, 252); q.text(f'{C["supply"]:.0f} °C', 444, 256, 2.3)
    q.pipe([(292, y0 + 22), (300, y0 + 22), (300, 170)], T)
    q.pipe([(300, 170), (300, 176), (322, 176), (322, 232), (540, 232)], T); q.pipe([(408, 232), (408, 246)], T); q.valve(388, 232); q.text(f'{C["return"]:.0f} °C', 444, 235.5, 2.3)
    for i, (k, w) in enumerate(C['manifolds'].items()):
        x = 470 + i * 62; q.pipe([(x - 18, 252), (x - 18, 300.5), (x - 14, 300.5)]); q.pipe([(x + 8, 232), (x + 8, 292)], T); q.valve(x - 18, 268, True); q.valve(x + 8, 268, True); q.box(x - 14, 289, x + 34, 294, (208, 224, 250))
        for j in range(3): q.pipe([(x - 3 + j * 15, 294), (x - 3 + j * 15, 316)], T, 25)
        q.box(x - 14, 298, x + 34, 303, (255, 214, 206)); n = [r['id'] for r in m.RADIATORS if r['from'] == k]
        q.text(f'{w["name"]}: {n[0]}–{n[-1]}', x + 10, 340, 2.8, bold=True); q.text(f'{c["rows"][k]["flow"]:.0f} л/ч', x + 10, 335, 2.3)
        for j in range(3): a = x - 8 + j * 15; q.pipe([(a, 303), (a, 316)], S, 25); q.box(a - 3, 316, a + 8, 328, (255, 226, 170), 25)
    for n, x, y in ((1, 66, y0 + 62), (2, 42, vy + 25), (3, 187, y0 + 22), (4, 236, y0 + 146), (5, 336, y0 + 72), (6, 408, 263), (7, 428, 263), (8, 306, 198), (9, 34, y0 + 62), (10, 509, 300.5), (11, 388, 263)): q.num(n, x, y)
    P = s.P
    P.text('Елементи', (14, 80), 3, align=LEFT, bold=True)
    items = [('1', f'Пиролизен котел на дърва {B["power"] / 1000:.0f} kW, допуснат от производителя за отворена система'), ('2', f'Отворен съд {V["size"][0] * 100:.0f}/{V["size"][1] * 100:.0f}/{V["size"][2] * 100:.0f} см, {v["volume"]:.0f} л, стомана с капак, изолация 5 см'), ('3', f'Помпена група с термостатен вентил {B["return_min"]} °C, {pl["flow"]:.0f} л/ч, напор до {num(C["loading_head"], 1)} м'), ('4', f'Буферен съд {F["volume"]} л, изолация {F["insulation"] * 100:.0f} см, шест гнезда за датчици'), ('5', f'Бойлер {D["volume"]} л със серпентина и електрически нагревател {D["heater"] / 1000:.0f} kW'),
             ('6', f'Трипътен смесителен вентил Kvs {num(C["hydraulics"]["mixing_kvs"], 1)} със задвижка и външен датчик'), ('7', f'Помпа на радиаторите: {c["flow"]:.0f} л/ч, {num(c["head"], 1)} м, с регулируеми обороти'), ('8', 'Помпа на бойлера, 600 л/ч, 1 м'), ('9', 'Термостатен клапан 95 °C за охлаждащия топлообменник на котела'), ('10', 'Радиаторни колектори К1 и К2'), ('11', 'Спирателни кранове към радиаторите и бойлера')]
    for i, (a, t) in enumerate(items): xx = 14 if i < 6 else 224; P.text(f'{a}. {t}', (xx, 74 - 5 * (i % 6)), 2.2, align=LEFT)
    P.text('Червено: подаване. Синьо: връщане. Зелено: студена вода, преливане и въздух.', (14, 40), 2.4, align=LEFT); P.text('Двата крана при помпена група 3 са за смяна на помпата. Те са на връщането и не прекъсват пътя от котела към отворения съд.', (14, 35), 2.4, align=LEFT)
    s.save(out); return s


# ---------------------------------------------------------------- boiler room
def o3(out):
    v, ch, pl = m.vessel(), m.chimney(), m.plant(); s = sheet('О3', 'КОТЕЛНО, М 1:20', f'План, разрез А-А с поглед на изток и комин в М 1:50. Нива от терена. Котелът е начертан по размерите на {B["model"]}.', 'O3-boiler-room', (841, 594)); P = s.P
    x0, y0, x1, y1 = R['box']; n = R['niche']; bx, by = R['boiler']; bw, bd, bh = B['size']; f, top = R['floor'], R['ceiling']; base = f + R['base']; vx, vy = R['vessel']; vl, vw, vh = V['size']; cx, cy = R['chimney']; r = F['diameter'] / 2; ro = r + F['insulation']; rd = D['diameter'] / 2; bu, dh = R['buffer'], R['dhw']
    p = Pen(s.sp, scale=20); s.view(14, 250, 224, 290, 4.55, 5.85, 20); P.text('План', (18, 534), 3.5, align=LEFT, bold=True)
    view = box(4.9, 6.4, 8.2, 11.2); holes = unary_union([box(*[q / 100 for q in o[:4]]) for o in e.PLAN['openings25'] + e.PLAN['openings12']])
    p.shape(unary_union(e.WALLS25 + e.WALLS12).difference(holes).intersection(view), WALL, lw=25); p.shape(unary_union([box(x1, 7.0, x1 + .08, 10.75), box(5.37, y1, x1 + .08, y1 + .08)]).difference(box(6.83, 10.18, 7.45, 10.75)), (250, 190, 205), lw=13); p.shape(box(cx - .18, cy - .18, cx + .18, cy + .18), (238, 214, 196), lw=25); p.circle(cx, cy, C['chimney']['diameter'] / 2, 'TEXT', 35)
    p.rect(bx, by, bx + bw, by + bd, STEEL, 40); p.rect(bx, by - .05, bx + bw, by, (190, 196, 204), 25); p.text('Котел', (bx + .27, by + .60), 3, bold=True); p.text(f'{B["power"] / 1000:.0f} kW', (bx + .27, by + .48), 2.6)
    p.circle(*bu, ro, 'TEXT', 40); p.circle(*bu, r, 'TEXT', 18); p.text('Буферен съд', (bu[0], bu[1] + .06), 2.8, bold=True); p.text(f'{F["volume"]} л', (bu[0], bu[1] - .06), 2.6); p.circle(*dh, rd, 'TEXT', 40); p.text('Бойлер', (dh[0], dh[1] + .05), 2.8, bold=True); p.text(f'{D["volume"]} л', (dh[0], dh[1] - .07), 2.6)
    p.dash([(vx, vy), (vx + vw, vy), (vx + vw, vy + vl), (vx, vy + vl), (vx, vy)], 'PIPE_WATER', 35); p.note((vx + .3, vy + .2), (8.36, 9.35), 'отворен съд', 2.4); p.text('под тавана', (8.40, 9.24), 2.4, align=LEFT)
    fl = B['flue'] / 2; a = (bx + bw / 2, by + bd); d = (cx - a[0], cy - a[1]); L = math.hypot(*d); u = (-d[1] / L * fl, d[0] / L * fl); p.ln([(a[0] + u[0], a[1] + u[1]), (cx + u[0], cy + u[1] - .1)], 'TEXT', 30); p.ln([(a[0] - u[0], a[1] - u[1]), (cx - u[0], cy - u[1] - .1)], 'TEXT', 30); p.note((7.0, 10.05), (8.36, 10.15), f'димоотвод Ø{B["flue"] * 1000:.0f}', 2.4)
    p.circle(*R['drain'], .08, 'PIPE_WATER', 35); p.note(R['drain'], (8.36, 8.75), 'подов сифон', 2.4)
    for q, t in ((R['duct_in'], 'въздух за горене'), (R['duct_out'], 'отвеждане на въздух')): p.dash([(4.9, q[1] - .08), (q[0] + .08, q[1] - .08), (q[0] + .08, q[1] + .08), (4.9, q[1] + .08)], 'PIPE_WATER', 30)
    p.text('Ø160 към западната', (4.62, 8.62), 2.2, 90, LEFT); p.text('фасада, под тавана на склада', (4.72, 8.62), 2.2, 90, LEFT); p.tag('1', (5.12, R['duct_in'][1]), 2.4, bold=True); p.tag('2', (5.12, R['duct_out'][1]), 2.4, bold=True)
    p.rect(5.37, 7.95, 5.60, 8.75, (255, 246, 214), 25); p.text('помпи', (5.485, 8.35), 2.3, 90); hot(p, [(5.6, 8.42), (8.28, 8.42)], 50); cold(p, [(5.6, 8.34), (8.28, 8.34)], 50); p.tag('към К1 и К2', (8.56, 8.33), 2.3); p.tag(f'под тавана, +{num(R["high_pipe"])}', (6.45, 8.20), 2.2)
    p.ln([(R['door'][0], 7.0), (R['door'][0], 6.2)], 'TEXT', 25); p.sp.add_arc(p.M((R['door'][0], 7.0)), 80, 270, 360, dxfattribs={'layer': 'TEXT', 'lineweight': 13}); p.tag('димоуплътнена врата, сама се затваря', (6.0, 6.02), 2.3)
    p.dim((x0, 6.75), (x1, 6.75), -9); p.dim((x1, y0), (x1, dh[1] + rd), -42); p.dim((x1, dh[1] + rd), (x1, by), -42); p.dim((x1, by), (x1, by + bd), -42); p.dim((x1, by + bd), (x1, n[1]), -42); p.dim((bx + bw, by + .25), (x1, by + .25), 0); p.dim((x0, by + .12), (bx, by + .12), 0)
    for z in (6.32, 11.0): p.ln([(6.44, z), (6.44, z + .12)], 'TEXT', 50); p.ln([(6.44, z + .06), (6.62, z + .06)], 'TEXT', 25); p.fill([(6.62, z + .09), (6.62, z + .03), (6.69, z + .06)], (40, 44, 52)); p.text('А', (6.32, z + .06), 3.2, bold=True)
    q = Pen(s.sp, 12, 0, 20); s.view(240, 250, 340, 290, 12 - .15 + 5.9, -1.0, 20); P.text('Разрез А-А', (240, 534), 3.5, align=LEFT, bold=True); Y = lambda y: 6.7 + (y - 7.0)
    Q = lambda ya, za, yb, zb, rgb=None, lw=30: q.rect(Y(ya), za, Y(yb), zb, rgb, lw)
    Q(6.75, f - .15, 11.0, f, (200, 204, 210)); Q(6.75, top, 11.0, top + .2, (200, 204, 210)); Q(6.75, f + 2.1, 7.0, top, WALL); Q(10.75, f, 11.0, top, WALL); Q(10.67, f, 10.75, top, (250, 190, 205), 13); Q(6.75, f, 7.0, f + 2.1, (255, 255, 255), 13)
    Q(by, f, by + bd, base, (214, 214, 210)); Q(by, base, by + bd, base + bh, STEEL, 40); q.text('Котел', (Y(by + .42), base + .55), 3, bold=True); Q(dh[1] - rd, f + .05, dh[1] + rd, f + D['height'], (238, 250, 244), 35); q.text('Бойлер', (Y(dh[1]), f + .8), 2.8, bold=True)
    q.dash([(Y(bu[1] - ro), f + .05), (Y(bu[1] - ro), f + F['height']), (Y(bu[1] + ro), f + F['height']), (Y(bu[1] + ro), f + .05)], 'CONCRETE', 25); q.text('буферен съд', (Y(bu[1] - .02), f + .62), 2.4); q.text('(пред разреза)', (Y(bu[1] - .02), f + .52), 2.1)
    Q(vy, V['bottom'], vy + vl, V['bottom'] + vh, (236, 246, 255), 40); q.ln([(Y(vy), v['cold']), (Y(vy + vl), v['cold'])], 'PIPE_WATER', 13); q.dash([(Y(vy), v['hot']), (Y(vy + vl), v['hot'])], 'PIPE_WATER', 13); q.text('Отворен съд', (Y(vy + vl / 2), V['bottom'] + .33), 2.5, bold=True); q.text(f'{v["volume"]:.0f} л', (Y(vy + vl / 2), V['bottom'] + .2), 2.3)
    hot(q, [(Y(by + .45), base + bh), (Y(by + .45), V['bottom'])], 60); hot(q, [(Y(by + .45), base + bh + .30), (Y(bu[1] - ro + .1), base + bh + .36), (Y(bu[1] - ro + .1), f + F['height'])], 40); 
    d0 = R['drain'][1]; q.ln([(Y(vy), v['over']), (Y(d0), v['over']), (Y(d0), f + .22)], 'PIPE_WATER', 50); q.ln([(Y(vy), v['cold']), (Y(d0 + .12), v['cold']), (Y(d0 + .12), f + 1.25)], 'PIPE_WATER', 30); q.ln([(Y(d0 - .08), f + .22), (Y(d0 + .16), f + .22), (Y(d0 + .06), f + .08), (Y(d0 - .02), f + .08), (Y(d0 - .08), f + .22)], 'TEXT', 25)
    z1, z2 = base + B['flue_height'], m.entry(); w0 = by + bd; bend = cy - C['chimney']['connector_rise']
    q.shape(LineString([(Y(w0), z1), (Y(bend), z1), (Y(cy), z2)]).buffer(fl, cap_style='flat', join_style='mitre'), (205, 208, 214), lw=30); Q(cy - .18, f, cy + .18, top + .2, (238, 214, 196), 25); Q(cy - .08, f + .5, cy + .08, top + .2, (250, 250, 250), 18); Q(cy - .10, f + .30, cy + .10, f + .50, (190, 196, 204), 25)
    cold(q, [(Y(vy + vl - .08), V['bottom']), (Y(vy + vl - .08), 2.62), (Y(w0 + .07), 2.60), (Y(w0 + .07), base + .15), (Y(w0), base + .15)], 50)
    q.note((Y(d0), 2.55), (Y(7.75), 2.75), 'преливник DN 32', 2.4, left=True); q.note((Y(d0 + .12), 1.9), (Y(7.75), 2.42), 'сигнална DN 15', 2.4, left=True); q.note((Y(by + .45), 2.12), (Y(7.75), 2.06), f'предпазна подаваща DN {C["safety"]["min"]}', 2.4, left=True); q.note((Y(w0 + .07), 2.30), (Y(11.15), 2.10), f'предпазна връщаща DN {C["safety"]["min"]}', 2.4); q.note((Y(cy), f + .4), (Y(11.15), f + .75), 'врата за почистване', 2.4)
    for z in (f, V['bottom'], v['cold'], v['over'], top): q.level(Y(11.12), z, z)
    q.text('вода студена', (Y(11.12) + .36, v['cold'] + .09), 2.2, align=LEFT); q.text('преливник', (Y(11.12) + .36, v['over'] + .09), 2.2, align=LEFT)
    q.dim((Y(w0), f), (Y(10.18), f), -6); q.dim((Y(by), f), (Y(w0), f), -6); q.dim((Y(dh[1] + rd), f), (Y(by), f), -6)
    k = Pen(s.sp, 40, 0, 50); s.view(590, 330, 130, 205, 40 - 1.2, -.5, 50); P.text('Комин, М 1:50', (594, 534), 3.5, align=LEFT, bold=True); cz = C['chimney']['top']; roof = 5.35
    k.rect(-1.0, f - .15, 1.4, f, (200, 204, 210)); k.rect(-1.0, top, -.22, top + .2, (200, 204, 210)); k.rect(.22, top, 1.4, top + .2, (200, 204, 210)); k.rect(-.18, f, .18, cz - .1, (238, 214, 196), 25); k.rect(-.08, f + .5, .08, cz, (252, 252, 252), 18); k.rect(-.10, f + .3, .10, f + .5, (190, 196, 204), 18)
    k.shape(LineString([(-1.0, z1), (-.5, z1), (0, z2)]).buffer(fl, cap_style='flat', join_style='mitre'), (205, 208, 214), lw=25); k.level(.35, cz, cz); k.level(.35, z2, z2); k.level(.35, f, f); k.dim((-.18, z2), (-.18, cz), 11); k.tag('покрив: виж част „Покрив“', (.55, 4.6), 2.2)
    y = table(P, 14, 236, (10, 62, 74), [('№', 'Размер', 'Стойност'), ('', 'Котел, ширина/дълбочина/височина', f'{bw * 1000:.0f}/{bd * 1000:.0f}/{bh * 1000:.0f} мм, {B["weight"]} кг'), ('', 'Буферен съд, без и с изолация', f'Ø{F["diameter"] * 1000:.0f} / Ø{2 * ro * 1000:.0f} мм, H {F["height"] * 1000:.0f} мм'), ('', 'Маса на пълния буферен съд', f'{F["weight"] + F["volume"]} кг'), ('', 'Бойлер', f'Ø{D["diameter"] * 1000:.0f} мм, H {D["height"] * 1000:.0f} мм'), ('', 'Отворен съд', f'{vl * 100:.0f}/{vw * 100:.0f}/{vh * 100:.0f} см, пълен около {v["volume"] + 30:.0f} кг'), ('1', 'Въздух за горене', f'Ø{C["air"]["duct"] * 1000:.0f} с решетка, свободни {m.AIR["duct"]:.0f} см²'), ('2', 'Отвеждане на въздух под тавана', f'Ø{C["air"]["duct"] * 1000:.0f} с решетка'), ('', 'Комин', f'керамичен Ø{C["chimney"]["diameter"] * 1000:.0f}, изолиран, до +{num(cz)}')])
    notes(P, 178, 232, 'Отворен съд', [f'Стои на конзоли, закотвени в тухлената стена, над котела.', 'По предпазните тръби няма кранове, филтри и помпи. Завоите са с радиус поне 3 диаметъра.', 'Наклонът към котела е поне 1 %, без участъци, в които се събира въздух.', 'Преливникът свършва видимо над фунията на подовия сифон.', 'Нивото се проверява от сигналния кран: ако потече вода, системата е пълна.', f'Котелното е топло, затова съдът и тръбите не замръзват. В подпокривното има риск.'])
    notes(P, 178, 194, 'Котел и комин', ['Котелът стои на бетонна основа 10 см. Стените са изолирани с каменна вата 8 см.', f'Тръбите към къщата минават под тавана на +{num(R["high_pipe"])} и слизат по източната стена, с обезвъздушители горе.', 'Димоотводът е стоманен 2 мм, с изолация 3 см, и влиза в комина под 45°.', f'Регулатор на тягата в комина, настроен на {B["draught"][1]} Pa.', 'Дървени части от покрива: поне 10 см от тялото на комина.'])
    notes(P, 400, 232, 'Помещение', ['Под и стени от негорими материали. Подът има наклон към сифона.', 'Въздухът за горене не се взема от гаража.', 'Въздуховод 1 слиза до 30 см над пода. Въздуховод 2 започва под тавана.', 'Датчик за въглероден оксид в котелното и в коридора.', 'Прахов пожарогасител и пожарогасител клас А до вратата.', 'Буферният съд се внася без изолация, преди монтажа на касата на вратата.', 'Дърва за една седмица, около 1 м³, стоят в склада, а не до котела.'])
    s.save(out); return s


if __name__ == '__main__':
    out = sys.argv[1]
    for f in (o1, o2, o3): f(out)
