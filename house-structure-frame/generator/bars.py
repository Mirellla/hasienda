"""Bar schedule and quantities of the frame."""
import math
from collections import defaultdict

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from design import *

VR = [cm(q) for q in ((1700, 812.5, 2087.5, 812.5), (1700, 1587.5, 2087.5, 1587.5), (2087.5, 812.5, 2087.5, 1587.5))]     # рандбалки на верандата
VP = [(20.875, 8.125), (20.875, 12.0), (20.875, 15.875)]; VPAD = (.80, .40); VTOP, VBOT = LV['ground_house'] - C['ground_slab']['h'], -.16
VER, TER, POR = (cm(roof.PLAN[k]) for k in ('veranda', 'terrace', 'porch')); COVER = .03; TOPZ = LV['slab_top'] - .04
TYPES = {t: f'Ф{i}' for i, t in enumerate(sorted({tuple(sorted(foot_type(n))) for n in EL}, key=lambda t: t[0] * t[1]), 1)}; ftype = lambda n: TYPES[tuple(sorted(foot_type(n)))]
GBM = [g for g in GB if g['line'] not in LIGHT['no_grade']]; GBP = {(g['line'], g['i']): LineString([at(LINES[g['line']], g['s0']), at(LINES[g['line']], g['s1'])]).buffer(.125, cap_style='flat') for g in GB}
CTYPE = defaultdict(list)
for n, v in CD.items(): CTYPE[(v['a'], v['n'], v['d'])].append(n)
ROWS = []
def add(el, shape, d, n, l, dims=(), note=''):
    """New position; equal bars of different beams share one, with the count for every axis in 'lines'."""
    pre, _, line = el.partition('-'); n = int(math.ceil(n - 1e-6))
    if line:
        same = next((r for r in ROWS if r['el'] == pre and r['note'] == note and (r['shape'], r['d'], r['dims']) == (shape, d, dims)), None)
        if same: same['n'] += n; same['lines'][line] = same['lines'].get(line, 0) + n; return same
        el = pre
    ROWS.append(dict(pos=len(ROWS) + 1, el=el, shape=shape, d=d, n=n, l=round(l, 2), dims=dims, note=note, lines={line: n} if line else {})); return ROWS[-1]
def lap(d): return max(.05 * d, .4)
def run(el, d, k, L, note, hook=.25):
    """k bars along a line with hooks at both ends, cut from 12 m stock with laps."""
    L = round(L, 2)
    if L + 2 * hook <= 12: return [add(el, 'U', d, k, L + 2 * hook, (hook, L, hook), note)]
    a = math.ceil((L + lap(d)) / 2 * 20) / 20; assert a + hook <= 12; return [add(el, 'L', d, 2 * k, a + hook, (a, hook), note)]


def stirrups(r, ln, zone):
    z = min(zone, ln / 2); return math.ceil(2 * z / .10 + max(ln - 2 * z, 0) / r['mid']) + 1
def beam_rows(D, pre, d1, zone):
    for k, v in D.items():
        el = f'{pre}-{k}'; l = LINES[k]; e0, e1 = v['spans'][0]['a'], v['spans'][-1]['b']; L = round((e1[2] - e0[1] - .08) * 20) / 20; v['pos'] = {}
        for face, bars in (('горе', v['top']), ('долу', v['bot'])): v['pos'][face] = [r['pos'] for n, d in bars for r in run(el, d, n, L, 'надлъжни по цялата ос')]
        for x in v['extra']:
            (n, d), = x['bars']; w = x['face'][1] - x['face'][0]; end = x['left'] is None or x['right'] is None; a = math.ceil(((x['left'] or 0) + (x['right'] or 0) + w - (.04 if end else 0)) * 4 - .01) / 4; x['len'] = a; x['pos'] = add(el, 'L' if end else 'I', d, n, a + (.25 if end else 0), (round(a, 2), .25) if end else (round(a, 2),), 'горе над опора')['pos']
        g = defaultdict(int); v['st'] = {}
        for r, s in zip(v['rows'], v['spans']): g[r['ds'], round(s['h'], 2)] += stirrups(r, s['ln'], zone)
        for (d, h), n in g.items(): v['st'][d, h] = add(el, 'O', d, n, 2 * (.19 + h - .06) + .2, (.19, round(h - .06, 2)), 'стремена 10/15')['pos']
        if pre == 'РБ': add(el, 'I', 12, 2 * math.ceil(L / 11.4), min(L, 12), (round(min(L, 12), 2),), 'по средата на височината')


def footing_rows():
    for t, m in TYPES.items():
        k = sum(1 for n in EL if ftype(n) == m); a, b = t[0] / 100, t[1] / 100
        for p, q in ((a, b), (b, a)) if a != b else ((a, a),): add(m, 'U', FBAR[0], k * (math.ceil((q - .1) / FBAR[1]) + 1) * (2 if a == b else 1), p - .1 + .4, (.2, round(p - .1, 2), .2), 'долу, през 15')
    add('ФВ', 'U', 10, 3 * 2 * 6, VPAD[0] - .1 + .2, (.1, round(VPAD[0] - .1, 2), .1), 'долу, веранда'); add('ФВ', 'L', 12, 3 * 4, 1.5, (1.25, .25), 'чакащи пръти, веранда'); add('ФВ', 'O', 8, 3 * 6, .96, (.19, .19), 'стремена'); L = [math.dist(a[:2], a[2:]) for a in VR]
    for x in L: run('РБ-вер.', 14, 4, x, '2 горе и 2 долу')
    add('РБ-вер.', 'O', 8, sum(L) / .15 + 3, 2 * (.19 + VTOP - VBOT - .06) + .2, (.19, round(VTOP - VBOT - .06, 2)), 'стремена през 15'); add('РП', 'U', 12, 4, 3.0, (.25, 2.5, .25), 'ребро на площадката, ос 4′'); add('РП', 'O', 8, 11, 1.36, (.19, .39), 'стремена през 15')


H0 = LV['ground_house']; START = -LV['founding'] - .07 + H0
def vertical_rows():
    for (a, k, d), ns in sorted(CTYPE.items()):
        el = f'К-25/{a * 100:.0f}'; m = len(ns); lp = round(.055 * d, 2); add(el, 'L', d, k * m, START + lp + .3, (round(START + lp, 2), .3), 'чакащи пръти от фундамента'); add(el, 'L', d, k * m, TOPZ - H0 + .25, (round(TOPZ - H0, 2), .25), 'над основите')
        n = math.ceil((SOFFIT - FTOP) / .10) + 4; add(el, 'O', 8, n * m, 2 * (.19 + a - .06) + .2, (.19, round(a - .06, 2)), 'стремена през 10'); add(el, 'S', 8, n * m * (1 if k == 8 else 2), .39, (.19,), 'напречни връзки'); add(el, 'S', 8, n * m, a - .06 + .2, (round(a - .06, 2),), 'надлъжни връзки')
    for l in sorted({round(v['l'], 2) for v in WD.values()}):
        ns = [n for n, v in WD.items() if abs(v['l'] - l) < .006]; m, nw = len(ns), WD[ns[0]]['nw']; el = f'Ш-{l * 100:.0f}'
        for d, k, t in ((16, 12, 'край'), (12, 2 * nw, 'среда')): lp = round(.055 * d, 2); add(el, 'L', d, k * m, START + lp + .3, (round(START + lp, 2), .3), f'чакащи, {t}'); add(el, 'L', d, k * m, TOPZ - H0 + .25, (round(TOPZ - H0, 2), .25), t)
        hgt = TOPZ - FTOP; add(el, 'O', 10, m * hgt / .15, 2 * (.19 + l - .06) + .25, (.19, round(l - .06, 2)), 'хоризонтална, през 15'); add(el, 'O', 8, 2 * m * hgt / .10, 2 * (.19 + .34) + .2, (.19, .34), 'стремена в краищата, през 10'); add(el, 'S', 8, 2 * m * hgt / .10 + m * hgt / .3 * nw, .39, (.19,), 'връзки между двете лица')
num2 = lambda v: f'+{v:.2f}'.replace('.', ',')


LINT = [(max(o[0][2] - o[0][0], o[0][3] - o[0][1]), o[2]) for o in OPEN if o[2] < SOFFIT - .05]; HANG = [w for w, z in LINT if z > 2.9]; FREE = [w for w, z in LINT if z <= 2.9]
EROW = []
def axis(v, vertical):
    return next(k for k, l in LINES.items() if horiz(l) != vertical and '′' not in k and abs(l[0 if vertical else 1] - v) < .02)
def slab_rows():
    t = sum(max(w[2] - w[0], w[3] - w[1]) for w in LOOSE); add('ПП', 'I', 12, 3 * len(LOOSE), t + .3, (round(t + .3, 2),), 'долу в удебелението под зида'); add('ПП', 'U', 8, t / .2 + 1, .9, (.25, .4, .25), 'напречно, през 20')
    for nm, ws, h in (('Щ1', HANG, .30), ('Щ2', FREE, .20)): t = sum(w + .5 for w in ws); add(nm, 'I', 12, math.ceil(t * (2 if h == .3 else 4) / 12), 12, (12.0,), '2 долу, окачен' if h == .3 else '2 горе и 2 долу'); add(nm, 'U' if h == .3 else 'O', 8, t / .15, 2 * .55 + .19 if h == .3 else .86, (.55, .19, .55) if h == .3 else (.19, .14), 'през 15')
    for n, f in FIELD.items():
        f['rows'] = []
        for i, (d, q) in enumerate(f['bars']): L = round(math.ceil((f['l'][i] + .4) * 20 - 1e-6) / 20, 2); f['rows'].append((add('ПЛ долу-' + n, 'I', d, k := int((f['l'][1 - i] - .1) / q) + 1, L, (L,), f'по {"XY"[i]}'), k))
    for g in TOP:
        d, q = BARS[g['i']]; L = round(g['ends'][1] - g['ends'][0], 2); h = sum(g['hook']); own = 'XY'[g['dir'] == 'y']; k = int((g['b'] - g['a'] - .35) / q) + 1; g['row'] = (add('ПЛ горе-' + axis(g['c'], g['dir'] == 'x'), 'ILU'[h], d, k, L + .14 * h, [(L,), (L, .14), (.14, L, .14)][h], f'по {own}'), k)
    for dr, r, d, q in ETOP: L, w = (r[2] - r[0], r[3] - r[1]) if dr == 'x' else (r[3] - r[1], r[2] - r[0]); k = int(w / q + .01) + 1; EROW.append((add('ПЛ доп.-горе', 'I', d, k, L, (round(L, 2),), f'по {dr.upper()}'), k))
    run_ = sum((g['b'] - g['a'] + .3) * (int((g['ends'][1] - g['ends'][0] - .3) / DIST[1]) + 1) for g in TOP); add('ПЛ разпр.', 'I', DIST[0], run_ * 1.04 / 12, 12, (12.0,), 'под горните пръти, реже се на място')
    zone = unary_union([box(*((g['ends'][0], g['a'], g['ends'][1], g['b']) if g['dir'] == 'x' else (g['a'], g['ends'][0], g['b'], g['ends'][1]))) for g in TOP]).intersection(SLAB); add('ПЛ отвор', 'I', 12, 16, 1.4, (1.4,), 'около двата комина'); add('ПЛ столчета', 'S', 8, zone.area * 1.5, .9, (.9,), 'за горните пръти')


footing_rows(); beam_rows(RB, 'РБ', .06, 1.0); vertical_rows(); beam_rows(TB, 'Г', .05, .75); slab_rows()
for r in ROWS: r['kg'] = r['n'] * r['l'] * MASSK[r['d']]
KG = sum(r['kg'] for r in ROWS); KEL = defaultdict(float)
for r in ROWS: KEL[r['el'].split()[0].rstrip('0123456789')] += r['kg']


# ---------------------------------------------------------------- quantities
FOOTS = unary_union([B_(f) for f in FOOT.values()]); GBA = unary_union([GBP[g['line'], g['i']] for g in GBM]); OPENB = unary_union([p for g, p in ((g, GBP[g['line'], g['i']]) for g in GBM) if g['top'] > VTOP + .01 or g['line'] in ('А', '1')]); INSIDE = SLAB.difference(unary_union([B_(TER), B_(POR)])); LOOSE_AREA = unary_union([B_(w) for w in LOOSE]); SOLID = MAS_AREA.difference(LOOSE_AREA).union(OPENB); VERA = B_(VER)
FLOORS = dict(garage=INSIDE.intersection(GARAGE).difference(SOLID), house=INSIDE.difference(GARAGE).difference(SOLID), out=unary_union([VERA, B_(TER), B_(POR)]).difference(SOLID))
def quantities():
    q = {}; hs = C['ground_slab']['h']; av = VPAD[0] ** 2; q['a'] = {k: g.area for k, g in FLOORS.items()}; ga = sum(q['a'].values()); vl = sum(math.dist(a[:2], a[2:]) for a in VR); lv = lambda n: LV['ground_garage'] if GARAGE.contains(Point(mid(EL[n]))) and n not in ('Ш3', 'К7', 'К8', 'Ш10', 'К12') else H0
    q['lean'] = (sum(B_(f).buffer(.05, join_style='mitre').area for f in FOOT.values()) + 3 * .81 + sum(g['s1'] - g['s0'] for g in GBM) * .35 + vl * .35) * .1; q['footings'] = sum(B_(f).area for f in FOOT.values()) * FH + 3 * av * VPAD[1]
    q['stubs'] = sum(B_(EL[n]).area * (lv(n) - FTOP) for n in EL) + 3 * .0625 * .44; q['grade'] = sum((g['s1'] - g['s0']) * .25 * g['h'] for g in GBM) + vl * .25 * (VTOP - VBOT) + 1.55 * .25 * .30; q['ground'] = ga * hs + sum(max(w[2] - w[0], w[3] - w[1]) for w in LOOSE) * G['thick'][0] * (G['thick'][1] - hs)
    q['walls'] = sum(B_(r).area * (LV['slab_soffit'] - lv(n)) for n, r in WALLS.items()); q['columns'] = sum(B_(r).area * (SOFFIT - lv(n)) for n, r in COLS.items()); q['beams'] = sum((g['s1'] - g['s0']) * .25 * (BHL(g['line']) - H) for g in GB); q['slab'] = (SLAB.area - .4) * H; q['lintels'] = sum((w + .5) * .25 * .3 for w in HANG) + sum((w + .5) * .25 * .2 for w in FREE)
    q['concrete'] = sum(q[k] for k in ('footings', 'stubs', 'grade', 'ground', 'walls', 'columns', 'beams', 'slab', 'lintels'))
    q['f_foot'] = sum(B_(f).length for f in FOOT.values()) * FH + 3 * 4 * VPAD[0] * VPAD[1]; q['f_grade'] = sum((g['s1'] - g['s0']) * 2 * g['h'] for g in GBM) + 2 * vl * (VTOP - VBOT); q['f_vert'] = sum(B_(r).length * (SOFFIT - FTOP) for r in EL.values()); q['f_beam'] = sum((g['s1'] - g['s0']) * (2 * (BHL(g['line']) - H) + .25) for g in GB); q['f_slab'] = SLAB.area - unary_union([*GBP.values(), VERT]).intersection(SLAB).area + SLAB.length * H
    dig = unary_union([B_(f).buffer(.3, join_style='mitre') for f in FOOT.values()] + [Point(p).buffer(.7, cap_style='square') for p in VP]); tr = GBA.buffer(.2, join_style='mitre').difference(dig); q['humus'] = unary_union([SLAB, VERA, B_(TER)]).buffer(1, join_style='mitre').area * .3; q['dig'] = dig.area * .8 + tr.area * (-BB + .1 - .3); q['gravel'] = ga * C['ground_slab']['gravel']; q['mesh'] = ga * 1.1 * 2 * .395 / .15
    q['infill'] = loose_area() + sum(infill_area(g['line'], g['s0'], g['s1']) for g in GB) - sum((w + .5) * (.3 if z > 2.9 else .2) for w, z in LINT); q['kg'] = KG; return q
QTY = quantities()

if __name__ == '__main__': print({k: (round(v, 1) if not isinstance(v, dict) else {a: round(b, 1) for a, b in v.items()}) for k, v in QTY.items()}); print({k: round(v) for k, v in KEL.items()}, len(ROWS), TYPES, {k: len(v) for k, v in CTYPE.items()}, [round(v['l'], 2) for v in WD.values()], [(k, v['nw']) for k, v in WD.items()][:3])
