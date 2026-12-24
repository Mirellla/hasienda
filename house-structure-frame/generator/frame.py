"""Slab, beams, shear walls, columns, footings and grade beams: geometry, analysis and forces. Metres, kN."""
import math
import sys
from pathlib import Path

import numpy as np
import yaml
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).parent
C = yaml.safe_load((HERE / 'config.yaml').read_text()); G = yaml.safe_load((HERE / 'frame.yaml').read_text())
sys.path.insert(1, str((HERE / G['base']).resolve()))
import roof
from slab_fem import E, Plate, beam
from space import Space, carry

Q, LV, SE = {**roof.C['loads'], **C['loads']}, C['levels'], C['seismic']
cm = lambda r: [v / 100 for v in r]; B_ = lambda r: box(*r)
MAS = [cm(w) for w in roof.PLAN['walls25']]; MAS12 = [cm(w) for w in roof.PLAN['walls12']]; OPEN = [(cm(o[:4]), o[4] / 100, o[5] / 100, o[6]) for o in roof.PLAN['openings25']]
WALLS = {k: cm(v) for k, v in G['walls'].items()}; COLS = {k: cm(v) for k, v in G['columns'].items()}; EL = {**COLS, **WALLS}
LINES = {k: cm(v) for k, v in G['lines'].items()}; SLAB = Polygon([cm(p) for p in G['slab_outline']]); H = C['slab']['h']; BW, BH = C['beam']; SOFFIT = LV['slab_top'] - BH
MAS_AREA = unary_union([B_(w) for w in MAS]); OPEN_AREA = unary_union([B_(o[0]) for o in OPEN]); VERT = unary_union([B_(e) for e in EL.values()])
LIGHT = G['light']; BHL = lambda k: LIGHT['beam'].get(k, BH * 100) / 100
GARAGE = box(-1, -.31, 7.44, 10.74)
mid = lambda r: ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)

# ---------------------------------------------------------------- roof loads on the timber eaves outline
e_ = G['roof']['eave'] / 100
roof.EAVES = SLAB.buffer(e_, join_style='mitre'); roof.RINGS = [e_ + G['roof']['plate'] / 100] + [r + e_ - .5 for r in roof.RINGS[1:]]
c_ = list(roof.EAVES.exterior.coords); roof.EDGES = [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for a, b in zip(c_, c_[1:])]
roof.HIPS, roof.VALLEYS, roof.RIDGES = roof.skeleton(); roof.RISE = max(d for _, d in roof.RIDGES); roof.POSTS, roof.PURLINS = roof.posts(); roof.AREA, roof.PLATE_AREA = roof.shares()


# ---------------------------------------------------------------- lines, joints and spans
def param(l, p): return p[0] - l[0] if horiz(l) else p[1] - l[1]
def horiz(l): return abs(l[1] - l[3]) < 1e-9
def at(l, s): return (l[0] + s, l[1]) if horiz(l) else (l[0], l[1] + s)
def on_line(k):
    """[(element, face, face, end, end)] along a line; ends are where the flexible beam starts."""
    l = LINES[k]; out = []
    for n, r in EL.items():
        g = B_(r).intersection(LineString([l[:2], l[2:]]).buffer(.126, cap_style='square'))
        if g.area < .06: continue
        a, b = sorted((param(l, r[:2]), param(l, r[2:]))); c = (a + b) / 2; long = b - a > .26; out.append((n, a, b, a if long else c, b if long else c))
    return sorted(out, key=lambda t: t[1])
JOIN = {k: on_line(k) for k in LINES}
SPANS = {k: [(a, b, a[2], b[1]) for a, b in zip(v, v[1:])] for k, v in JOIN.items()}   # елемент, елемент, лице, лице
CROSS = {n: sorted({(round(LINES[a][0], 4), round(LINES[b][1], 4)) for a in LINES for b in LINES if not horiz(LINES[a]) and horiz(LINES[b]) for p in [(LINES[a][0], LINES[b][1])] if B_(r).buffer(.001).contains(Point(p)) and LINES[a][1] - .01 <= p[1] <= LINES[a][3] + .01 and LINES[b][0] - .01 <= p[0] <= LINES[b][2] + .01}) for n, r in EL.items()}


# ---------------------------------------------------------------- slab with beams on columns and walls
def stiffness(b, h, eff=.8):
    a1, a2 = eff * H, b * (h - H); y = (a1 * H / 2 + a2 * (H + (h - H) / 2)) / (a1 + a2)
    return E * (a1 * (y - H / 2) ** 2 + b * (h - H) ** 3 / 12 + a2 * (H + (h - H) / 2 - y) ** 2)
def grid(must, soft, step=.25):
    v = sorted({round(m, 4) for m in must})
    for s in soft:
        if min(abs(s - a) for a in v) > .06: v = sorted(v + [round(s, 4)])
    out = [v[0]]
    for a, b in zip(v, v[1:]): n = math.ceil((b - a) / step - 1e-6); out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return out
ring = [cm(p) for p in G['slab_outline']]; single = {n: mid(r) for n, r in COLS.items() if not CROSS[n]}
P = Plate(grid([p[0] for p in ring] + [l[i] for l in LINES.values() for i in (0, 2)] + [p[0] for p in single.values()], [r[i] for r in EL.values() for i in (0, 2)]),
          grid([p[1] for p in ring] + [l[i] for l in LINES.values() for i in (1, 3)] + [p[1] for p in single.values()], [r[i] for r in EL.values() for i in (1, 3)]), lambda x, y: SLAB.contains(Point(x, y)), H)
for k, l in LINES.items(): P.add_beam(k, l, stiffness(BW, BHL(k)))
HC = SOFFIT - LV['ground_house']; SUP = {}; HEAD = {}
for n, r in EL.items():
    if n in WALLS:
        v = r[3] - r[1] > r[2] - r[0]; x, y = mid(r); q = [(i, j) for i, j in P.line(*((x, r[1], x, r[3]) if v else (r[0], y, r[2], y))) if B_(r).buffer(.02).contains(Point(P.xs[i], P.ys[j]))]
    else:
        q = [(P.ix(x), P.iy(y)) for x, y in CROSS[n] or [single[n]]]; a, b = r[2] - r[0], r[3] - r[1]; d = 3 * P.nid(*q[0]); kx, ky = (4 * C['cracked'] * E * i / HC for i in (b * a ** 3 / 12, a * b ** 3 / 12)); P._add([d + 1], np.array([[kx]])); P._add([d + 2], np.array([[ky]])); HEAD[n] = (d, kx, ky)
    P.support(q); SUP[n] = q
P.factor()
PL = [p.exterior for p in roof.polys(roof.inset(roof.RINGS[0]))]; pts = [g.interpolate(i * g.length / int(g.length / .2)) for g in PL for i in range(int(g.length / .2))]
def roof_load(p): return P.load(None, [(q.x, q.y, p * roof.PLATE_AREA / len(pts)) for q in pts] + [(x, y, p * a) for (x, y, _), a in zip(roof.POSTS, roof.AREA)])
F = dict(g=P.load(lambda x, y: H * 25 + Q['slab_finish'], lines=[(l, BW * (BHL(k) - H) * 25) for k, l in LINES.items()]), a=P.load(lambda x, y: Q['attic']), r=roof_load(roof.L['g']), s=roof_load(roof.L['s']))
FAC = dict(uls=dict(g=1.35, r=1.35, a=1.05, s=1.5), sls=dict(g=1, r=1, a=.7, s=1), qp=dict(g=1, r=1, a=.3), seis=dict(g=1, r=1, a=.3)); S = {k: P.solve(sum(f * F[n] for n, f in v.items())) for k, v in FAC.items()}
M = {k: P.moments(s) for k, s in S.items()}; CEN = {e: ((P.xs[e[0]] + P.xs[e[0] + 1]) / 2, (P.ys[e[1]] + P.ys[e[1] + 1]) / 2) for e in P.els}
def reactions(c):
    """{element: (N, moment of the reactions about its centre in X, in Y)}"""
    out = {}
    for n, q in SUP.items():
        x0, y0 = mid(EL[n]); v = [(-S[c]['r'][3 * P.nid(i, j)], P.xs[i] - x0, P.ys[j] - y0) for i, j in q]; out[n] = (sum(a for a, *_ in v), sum(a * x for a, x, _ in v), sum(a * y for a, _, y in v))
    return out
RE = {c: reactions(c) for c in S}
HEADM = {c: {n: (kx * S[c]['u'][d + 1], ky * S[c]['u'][d + 2]) for n, (d, kx, ky) in HEAD.items()} for c in S}   # момент в главата на колоните


def beam_grav(c, k):
    """[(s, moment)] along a beam with the slab strip over it, positive for tension below."""
    l = LINES[k]; hz = horiz(l); out = []
    for (i, j), m, v in P.beam_forces(S[c], k):
        el = [e for e in ((i - 1, j - 1), (i, j - 1), (i - 1, j), (i, j)) if e in M[c]]; out.append((param(l, (P.xs[i], P.ys[j])), m + np.mean([M[c][e][0 if hz else 1] for e in el]) * .8, abs(v)))
    return out


# ---------------------------------------------------------------- foundations
def footing(n):
    bx, by, *o = cm(G['footings'][n]); x, y = mid(EL[n]); dx, dy = o or (0, 0); return (x + dx - bx / 2, y + dy - by / 2, x + dx + bx / 2, y + dy + by / 2)
FOOT = {n: footing(n) for n in EL}; FH = C['footing']['h']; FTOP = LV['founding'] + FH; BB = LV['beam_bottom']
def infill_area(k, a, b):
    """Net face of the 25 cm masonry over a grade beam between two faces, from the beam to the slab beam."""
    l = LINES[k]; p, q = at(l, a), at(l, b); strip = LineString([p, q]).buffer(.125, cap_style='flat').difference(VERT); g = strip.intersection(MAS_AREA); base = top_level(k)
    return max(g.area / .25 * (SOFFIT - base) - sum(B_(o[0]).intersection(strip).area / .25 * (min(o[2], SOFFIT) - max(o[1], base)) for o in OPEN), 0)
LOOSE = [cm(w) for w in G['no_beam']]
def loose_area():
    """Net face of the 25 cm walls that stand on the ground slab and reach the floor slab."""
    return sum(max(w[2] - w[0], w[3] - w[1]) * (LV['slab_soffit'] - LV['ground_house']) - sum(B_(o[0]).intersection(B_(w)).area / .25 * (o[2] - max(o[1], LV['ground_house'])) for o in OPEN) for w in LOOSE)
def top_level(k):
    """Grade beam top: the ground slab level of the higher side."""
    l = LINES[k]; return LV['ground_garage'] if k in ('В', '1') or k == 'А' else LV['ground_house']
def span_top(k):
    """A line without any wall stays under the ground slab; every other line has one top level."""
    t = LV['ground_garage'] if k == '1а' else top_level(k); l = LINES[k]; n = l[2] - l[0] + l[3] - l[1]; w = LineString([at(l, e) for e in (.25, n - .25)]).buffer(.1, cap_style='flat').intersection(MAS_AREA).area
    return t if w > .01 or t == LV['ground_garage'] and k == 'А' else t - C['ground_slab']['h']


GB = []   # рандбалки: ос, номер, елементи, лица, горен ръб, товар
for k, v in SPANS.items():
    for i, (a, b, s0, s1) in enumerate(v): t = span_top(k); bb = LIGHT['bottom'] / 100 if k in LIGHT['beam'] else BB; w = (t - bb) * .25 * 25 + infill_area(k, s0, s1) * C['infill'] / (s1 - s0); GB.append(dict(line=k, i=i, a=a, b=b, s0=s0, s1=s1, top=t, bot=bb, h=t - bb, w=w))
ZG, ZT = .04, LV['slab_top'] - BH / 2; CR = C['cracked']


def seismic_mass():
    W = S['seis']['f'].reshape(-1, 3)[:, 0].sum(); h = SOFFIT - LV['ground_house']; v = sum(B_(r).area for r in EL.values()) * 25 * h / 2; m = sum(infill_area(g['line'], g['s0'], g['s1']) for g in GB) * C['infill'] / 2 + loose_area() * C['infill'] / 2; t = sum(max(w[2] - w[0], w[3] - w[1]) for w in MAS12) * (.12 * 12 + .8) * h / 2 * .85
    f = S['seis']['f'].reshape(-1, 3)[:, 0]; ix = np.arange(len(f)); cx, cy = (f * P.xs[ix // len(P.ys)]).sum() / f.sum(), (f * P.ys[ix % len(P.ys)]).sum() / f.sum(); return dict(slab=W, vert=v, infill=m, partitions=t, W=W + v + m + t, cx=cx, cy=cy)
MASS = seismic_mass(); COEF = Q['seismic_ag'] * Q['seismic_soil'] * Q['seismic_importance'] * 2.5 / SE['q']; VB = COEF * MASS['W']


def rect(b, h, crack=1, t=1): return (b * h, crack * t * b * h ** 3 / 12, crack * h * b ** 3 / 12, .1 * min(b, h) ** 3 * max(b, h), b * h / 1.2, b * h / 1.2)
def space():
    m = Space(); KS = C['modulus']; L = {c: {} for c in ('uls', 'sls', 'seis')}; own = {}
    put = lambda c, n, v: L[c].__setitem__(n, L[c].get(n, np.zeros(6)) + v)
    for n, r in EL.items():
        x, y = mid(r); f = FOOT[n]; fx, fy = mid(f); bx, by = f[2] - f[0], f[3] - f[1]; m.node('F' + n, (fx, fy, LV['founding'])); m.node('G' + n, (x, y, ZG)); m.node('T' + n, (x, y, ZT)); A = bx * by
        m.spring('F' + n, (0, 0, 0), (1e7, 1e7, KS * A, KS * bx * by ** 3 / 12, KS * by * bx ** 3 / 12, 1e6)); a, b = r[2] - r[0], r[3] - r[1]; ca, cb = (C['cracked_weak'] if n in WALLS and t < .3 else CR for t in (a, b)); sec = (a * b, ca * b * a ** 3 / 12, cb * a * b ** 3 / 12, .1 * min(a, b) ** 3 * max(a, b), a * b / 1.2, a * b / 1.2)
        m.add('g' + n, 'F' + n, 'G' + n, (x, y, FTOP), (x, y, ZG), sec, (1, 0, 0)); m.add('c' + n, 'G' + n, 'T' + n, (x, y, ZG), (x, y, ZT), sec, (1, 0, 0))
        own[n] = a * b * 25 * (SOFFIT - FTOP) + A * FH * 25 + (A - a * b) * -FTOP * Q['gamma_soil']
        for c in L: N, mx, my = RE[c][n]; g = 1.35 if c == 'uls' else 1; put(c, 'T' + n, [0, 0, -N, -my, mx, 0]); put(c, 'F' + n, [0, 0, -g * own[n], 0, 0, 0])
    for g in GB:
        l = LINES[g['line']]; k = f'{g["line"]}{g["i"]}'; p, q = at(l, g['a'][4]), at(l, g['b'][3]); a, b = g['a'][0], g['b'][0]; T = 1.5 * CR
        m.add('t' + k, 'T' + a, 'T' + b, (*p, ZT), (*q, ZT), rect(BW, BHL(g['line']), T))
        if g['line'] in LIGHT['no_grade']: continue
        z = (g['top'] + g['bot']) / 2; m.add('r' + k, 'G' + a, 'G' + b, (*p, z), (*q, z), rect(.25, g['h'], CR)); d = math.dist(p, q); hz = horiz(l)
        for c in L:
            w = g['w'] * (1.35 if c == 'uls' else 1)
            for n, pt, s in ((a, p, 1), (b, q, -1)): mm = -s * w * d * d / 12; v = np.array([0, 0, -w * d / 2, *((0, -mm, 0) if hz else (mm, 0, 0))]); put(c, 'G' + n, carry(np.array([*pt, z]) - m.xyz['G' + n]).T @ v)
    b = SLAB.bounds; ex, ey = SE['eccentricity'] * (b[2] - b[0]), SE['eccentricity'] * (b[3] - b[1]); L.update(X={'master': [VB, 0, 0]}, Y={'master': [0, VB, 0]}, TX={'master': [0, 0, VB * ey]}, TY={'master': [0, 0, VB * ex]})
    return m, m.solve(L, np.array([MASS['cx'], MASS['cy']]), ZT), own, L
SP, R3, OWN, LOADS = space()
def pair(f):
    """The same response for both 30 % combinations, kept apart so that forces acting together stay together."""
    x, y = abs(f('X')) + abs(f('TX')), abs(f('Y')) + abs(f('TY')); return x + .3 * y, .3 * x + y
def quake(f):
    """Envelope of a signed response over both directions, accidental torsion and the 30 % rule."""
    x, y = abs(f('X')) + abs(f('TX')), abs(f('Y')) + abs(f('TY')); return np.maximum(x + .3 * y, .3 * x + y)
