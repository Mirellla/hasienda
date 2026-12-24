"""Walls, foundations, earthquake check, reinforcement schedule and quantities. Drawings, note and bill read this module."""
import math
from collections import defaultdict

import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

import roof
import slab
from slab import AXES, BEAMS, BELT, C, OPEN, P, PLAN, Q, S, WALLS, area, cm

LV, FN, G0, MS = C['levels'], C['foundation'], C['ground_slab'], C['masonry']
MASS = {6: .222, 8: .395, 10: .617, 12: .888, 14: 1.21, 16: 1.58}
A1 = {d: math.pi * d * d / 4 for d in MASS}
WALLS12 = [cm(w) for w in PLAN['walls12']]; OPEN12 = [(cm(o[:4]), o[4] / 100, o[5] / 100) for o in PLAN['openings12']]
COLS = [cm(c) for c in PLAN['columns']]
B_ = lambda r: box(*r)
WALL_AREA = unary_union([B_(w) for w in WALLS]); COL_AREA = unary_union([B_(c) for c in COLS])
OUTLINE = unary_union([box(0, -.3, 7.7, 11), box(1, 11, 7.7, 20.7), box(7.7, 1.5, 16, 7.5), box(7.7, 7.25, 17, 16.75), box(7.45, 16.5, 15.5, 22)])
GARAGE = box(0, -.3, 7.45, 10.75)     # подът е на +0,26
in_garage = lambda x, y: x < 7.44 and y < 10.74
base = lambda x, y: LV['garage_wall_base'] if in_garage(x, y) else LV['house_wall_base']
SOFFIT = LV['slab_top'] - BELT[1]     # долен ръб на пояса


# ---------------------------------------------------------------- foundations
MID = [v / 100 for v in FN['mid_axis']]
FAXES = [*AXES, (7.575, 14.975, 7.575, 16.625)]
def strips():
    out = []
    for a in FAXES:
        l = LineString([a[:2], a[2:]]); out.append(l.buffer(FN['width'] / 2, cap_style='square'))
    out.append(LineString([(7.575, MID[0]), (7.575, MID[1])]).buffer(FN['width_middle'] / 2, cap_style='square'))
    return unary_union(out)
pad = lambda c, s: box(c[0] - s[0] / 2, c[1] - s[1] / 2, c[0] + s[0] / 2, c[1] + s[1] / 2)
CG, CP = [cm(c) for c in PLAN['free_columns']]
PAD_G, PAD_P = pad(CG, FN['pad_garage']), pad(CP, FN['pad_porch'])
STRIPS = strips(); FWALL = unary_union([LineString([a[:2], a[2:]]).buffer(.125, cap_style='square') for a in FAXES])
FOOT_TOP = LV['founding'] + FN['height']
VER, TER, POR = (cm(PLAN[k]) for k in ('veranda', 'terrace', 'porch'))
LIGHT = [LineString([(VER[0], VER[1] + .1), (VER[2] - .1, VER[1] + .1), (VER[2] - .1, VER[3] - .1), (VER[0], VER[3] - .1)]),
         LineString([(TER[2] - .1, TER[1]), (TER[2] - .1, TER[3])]), LineString([(POR[0], .1), (POR[2] - .1, .1), (POR[2] - .1, POR[3])])]
LIGHT_FOOT = unary_union([l.buffer(.2, cap_style='flat', join_style='mitre') for l in LIGHT]).difference(STRIPS.union(PAD_P)); LIGHT_WALL = unary_union([l.buffer(.1, cap_style='flat', join_style='mitre') for l in LIGHT]).difference(FWALL)

NODES = [(P.xs[k // len(P.ys)], P.ys[k % len(P.ys)], k) for k in range(len(P.xs) * len(P.ys)) if P.fixed[3 * k]]
RE = {c: {k: -S[c]['r'][3 * k] for *_, k in NODES} for c in S}
def wall_weight(x0, y0, x1, y1):
    """Characteristic weight of the walls inside a rectangle, from the footing top to the belt."""
    w = WALL_AREA.intersection(box(x0, y0, x1, y1)); op = unary_union([B_(o[0]) for o in OPEN]); full = w.difference(op).area; g = MS and Q['gamma_masonry']
    hol = sum(B_(o[0]).intersection(w).area * (SOFFIT - o[2] + max(o[1] - LV['house_wall_base'], 0)) for o in OPEN)
    return (full * (SOFFIT - .44) + hol) * g + w.area / .25 * 2 * Q['plaster'] * 2.6 + w.area * (.44 - FOOT_TOP) * 25


def soil(r=1.5):
    """Bearing pressure along every strip: load inside a 3 m square over the footing area inside it."""
    out = []
    for a in FAXES:
        L = math.dist(a[:2], a[2:]); n = max(2, int(L / .5))
        for i in range(n + 1):
            x, y = a[0] + (a[2] - a[0]) * i / n, a[1] + (a[3] - a[1]) * i / n; b = (x - r, y - r, x + r, y + r); f = STRIPS.intersection(box(*b)).area
            v = sum(RE['sls'][k] for X, Y, k in NODES if b[0] <= X <= b[2] and b[1] <= Y <= b[3] and (X, Y) not in ((CG[0], CG[1]),) and math.dist((X, Y), CP) > .1)
            out.append(((x, y), (v + wall_weight(*b)) / f + FN['height'] * 25 + (1 - FN['wall'] / FN['width']) * (-FOOT_TOP) * Q['gamma_soil']))
    return out


SOIL = soil(); PMAX = max(SOIL, key=lambda s: s[1])
def node_r(c, comb): return next(v for (X, Y, k) in NODES for v in [RE[comb][k]] if math.dist((X, Y), c) < .02)
def pad_check(c, size, comb='sls'):
    N = node_r(c, comb) + .25 * .5 * 25 * 3.3; A = size[0] * size[1]; p = N / A + FN['height'] * 25 + .3 * Q['gamma_soil']; Nd = node_r(c, 'uls') + 14
    a = (size[0] - .25) / 2; m = Nd / A * a * a / 2; d = FN['height'] - .06; return dict(N=N, Nd=Nd, p=p, m=m, As=area(m, d), Asmin=.0013 * d * 1e6)
PADS = {'garage': pad_check(CG, FN['pad_garage']), 'porch': pad_check(CP, FN['pad_porch'])}


# ---------------------------------------------------------------- walls
fk = MS['K'] * MS['fb'] ** .7 * MS['fm'] ** .3; fd = fk / MS['gamma_m']
HW = SOFFIT - LV['house_wall_base']
def segments():
    out = []
    for n, (w, a) in enumerate(zip(WALLS, AXES)):
        vert = w[3] - w[1] > w[2] - w[0]; lo, hi = (w[1], w[3]) if vert else (w[0], w[2]); cuts = sorted((o[0][1], o[0][3], o[2] - max(o[1], base(o[0][0], o[0][1]))) if vert else (o[0][0], o[0][2], o[2] - max(o[1], base(o[0][0], o[0][1]))) for o in OPEN if (abs((o[0][0] if vert else o[0][1]) - (w[0] if vert else w[1])) < .01) and (lo - .01 <= (o[0][1] if vert else o[0][0]) <= hi))
        p, ho = lo, 0
        for c0, c1, h in [*cuts, (hi, hi, 0)]:
            if c0 - p > .01: out.append(dict(wall=n, vert=vert, a=p, b=c0, l=c0 - p, c=a[0] if vert else a[1], ho=max(ho, h)))
            p, ho = c1, h
    for s in out:
        x0, y0, x1, y1 = (s['c'] - .125, s['a'], s['c'] + .125, s['b']) if s['vert'] else (s['a'], s['c'] - .125, s['b'], s['c'] + .125); s['r'] = (x0, y0, x1, y1); b = box(*s['r'])
        s['ties'] = [c for c in COLS if B_(c).intersection(b).area > .5 * min(.0625, B_(c).area)]
        i, j = (1, 3) if s['vert'] else (0, 2); s['ls'] = max(c[j] for c in s['ties']) - min(c[i] for c in s['ties']) if s['ties'] else 0
        s['shear'] = s['ls'] >= .7 and (s['ho'] == 0 or s['ls'] / s['ho'] >= .3) and len(s['ties']) >= 2
        for comb in ('uls', 'seis'):
            s['N_' + comb] = 0
        s['conc'] = B_(s['r']).intersection(COL_AREA).area
    for X, Y, k in NODES:
        hit = [s for s in out if B_(s['r']).buffer(.13).contains(Point(X, Y))] or [min(out, key=lambda s: B_(s['r']).distance(Point(X, Y)))]
        if math.dist((X, Y), CG) < .1 or math.dist((X, Y), CP) < .1: continue
        for s in hit:
            for comb in ('uls', 'seis'): s['N_' + comb] += RE[comb][k] / len(hit)
    for s in out:
        g = s['l'] * (.25 * Q['gamma_masonry'] + 2 * Q['plaster']) * HW / 2; s['N_uls'] += 1.35 * g; s['N_seis'] += g; hef = .75 * HW if s['l'] > 1 else HW
        e = .05 * .25 + hef / 450; phi = .9 * (1 - 2 * (e + .01) / .25); Rc = s['conc'] * (.85 * 25 / 1.5) * 1e3 * .5; s['NRd'] = phi * max(s['l'] * .25 - s['conc'], 0) * fd * 1e3 + Rc; s['uN'] = s['N_uls'] / s['NRd']
    return out


SEG = segments()


def seismic(ag=None):
    """Lateral force with accidental torsion, shared between the confined walls by stiffness."""
    ag = ag or Q['seismic_ag']; Wt = sum(S['seis']['f'].reshape(-1, 3)[:, 0]); walls = 0
    for w in [*WALLS, *WALLS12]: A = B_(w).area; walls += A / min(w[2] - w[0], w[3] - w[1]) * (min(w[2] - w[0], w[3] - w[1]) * Q['gamma_masonry'] + 2 * Q['plaster']) * HW / 2 * .82
    W = Wt + walls; coef = ag * Q['seismic_soil'] * Q['seismic_importance'] * 2.5 / Q['seismic_q']; V = coef * W
    f0 = S['seis']['f'].reshape(-1, 3)[:, 0]; ix = np.arange(len(f0)); X = P.xs[ix // len(P.ys)]; Y = P.ys[ix % len(P.ys)]; cx, cy = (f0 * X).sum() / f0.sum(), (f0 * Y).sum() / f0.sum()
    h = SOFFIT + .2 - FOOT_TOP; sw = [s for s in SEG if s['shear']]
    for s in sw: r = HW / s['ls']; s['k'] = .25 / (4 * r ** 3 + 3 * r)
    kx = sum(s['k'] for s in sw if not s['vert']); ky = sum(s['k'] for s in sw if s['vert']); rx = sum(s['k'] * s['c'] for s in sw if s['vert']) / ky; ry = sum(s['k'] * s['c'] for s in sw if not s['vert']) / kx
    J = sum(s['k'] * (s['c'] - (rx if s['vert'] else ry)) ** 2 for s in sw); x0, y0, x1, y1 = OUTLINE.bounds; gm = MS['gamma_m_seismic']
    for s in sw:
        e = abs(cx - rx) + .05 * (x1 - x0) if s['vert'] else abs(cy - ry) + .05 * (y1 - y0); arm = abs(s['c'] - (rx if s['vert'] else ry))
        s['V'] = V * s['k'] * (1 / (ky if s['vert'] else kx) + e * arm / J); sig = max(s['N_seis'], 0) / (s['l'] * .25) / 1e3; s['sig'] = sig
        s['fvk'] = min(MS['fvk0'] + .4 * sig, MS['fvk_limit'] * MS['fb']); s['VRd'] = s['fvk'] / gm * .25 * s['ls'] * 1e3
        s['uV'] = s['V'] / s['VRd']; T = 804 * 500 / 1e3; s['M'] = s['V'] * HW; s['MRd'] = T * (s['ls'] - .25) + max(s['N_seis'], 0) * s['ls'] / 2 * .85; s['uM'] = s['M'] / s['MRd']
    A = {v: sum(s['ls'] * .25 for s in sw if s['vert'] == v) for v in (True, False)}; cap = {v: sum(s['VRd'] for s in sw if s['vert'] == v) for v in (True, False)}
    lim = min(ag * 4 / 3 / max(s['uV'] for s in sw), ag / max(s['uM'] for s in sw), ag * min(cap.values()) / V)   # преразпределение до 25 %, EN 1998-1, 9.4(6)
    slide = .9 * (W + STRIPS.area * .4 * 25 + FWALL.area * 1.04 * 25 + walls) * math.tan(math.radians(25)) / V
    return dict(ag=ag, W=W, coef=coef, V=V, c=(cx, cy), r=(rx, ry), uV=max(s['uV'] for s in sw), uM=max(s['uM'] for s in sw), Ax=A[False], Ay=A[True], px=A[False] / OUTLINE.area, py=A[True] / OUTLINE.area, ag_max=lim, slide=slide, n=len(sw), capx=cap[False], capy=cap[True])


SEIS = seismic()
lnz = math.log(4 / Q['terrain_z0']); WIND = dict(qp=(1 + 7 / lnz) * (.19 * lnz) ** 2 * Q['wind_qb']); WIND['wd'] = 1.5 * WIND['qp'] * 1.1; WIND['arch'] = fd * 1e3 * (.25 / HW) ** 2


# ---------------------------------------------------------------- slab reinforcement
BASE = dict(bottom=(10, .20), top=(8, .20))
EXTRA = {   # горна допълнителна: посока, правоъгълник, диаметър, стъпка
    'y1': ('y', (7.70, 6.10, 16.30, 8.70), 10, .20), 'y2': ('y', (7.70, 11.80, 14.10, 14.30), 12, .20), 'y3': ('y', (5.50, 15.40, 15.30, 17.90), 10, .20),
    'y4': ('y', (10.00, -.75, 16.45, 3.60), 12, .20), 'x1': ('x', (6.30, 7.40, 8.90, 13.00), 10, .20), 'x2': ('x', (6.30, 16.90, 8.90, 21.80), 10, .20), 'x3': ('x', (14.10, 16.70, 16.90, 21.90), 10, .20),
    'x4': ('x', (2.60, .30, 5.10, 6.60), 10, .20), 'x5': ('x', (11.50, 12.20, 14.10, 14.30), 10, .20), 'y5': ('y', (1.30, 13.90, 7.40, 16.30), 10, .20), 'y6': ('y', (.30, 9.70, 7.40, 12.10), 10, .20), 'x6': ('x', (9.40, -.75, 11.90, 1.40), 10, .20),
    'x7': ('x', (4.60, 15.90, 7.20, 17.30), 10, .20), 'y7': ('y', (2.40, 5.60, 5.40, 8.10), 10, .20)}
as_m = lambda d, s: A1[d] / s
def mrd(As, d=slab.D_EFF): x = As * slab.FYD * 1e-6; return x * (d - x / slab.FCD / 2)


def slab_check():
    """Required over provided bending resistance in every element; the peak is averaged over 1 m across the bars."""
    res = {}
    for i, face, dr in ((0, 'bottom', 'x'), (1, 'bottom', 'y'), (2, 'top', 'x'), (3, 'top', 'y')):
        worst = (0, None)
        for e in P.els:
            col = [(ee, (P.ys[ee[1] + 1] - P.ys[ee[1]]) if dr == 'x' else (P.xs[ee[0] + 1] - P.xs[ee[0]])) for ee in neighbours(e, dr)]; m = sum(slab.DES[ee][i] * w for ee, w in col) / sum(w for _, w in col)
            x, y = slab.CENTRE[e]; As = as_m(*BASE[face]) + (sum(as_m(d, s) for q, r, d, s in EXTRA.values() if q == dr and r[0] <= x <= r[2] and r[1] <= y <= r[3]) if face == 'top' else 0); u = m / mrd(As)
            if u > worst[0]: worst = (u, (x, y), m, As)
        res[face + ' ' + dr] = worst
    return res


def neighbours(e, dr, half=.5):
    c = slab.CENTRE[e]; k = 1 if dr == 'x' else 0; out = []
    for s in (-1, 1):
        f = list(e)
        while True:
            if s == 1 or tuple(f) != e: out.append(tuple(f))
            f[k] += s
            if tuple(f) not in slab.DES or abs(slab.CENTRE[tuple(f)][k] - c[k]) > half: break
    return out


SLAB = slab_check()
def deflection():
    """Quasi-permanent, creep and cracking (tension stiffening from the largest moment)."""
    k = 1 + C['creep']; mmax = max(max(abs(m[0]), abs(m[1])) + abs(m[2]) for m in slab.M['qp'].values()); u = S['qp']['u'][0::3]; field = np.array([0.0] * len(u)); mcr = C['materials']['fctm'] * 1e3 * slab.H ** 2 / 6
    mf = max(max(slab.M['sls'][e][0], slab.M['sls'][e][1]) for e in P.els); zeta = 0 if mf < mcr else 1 - .5 * (mcr / mf) ** 2; crack = 1 + zeta * 3
    i = int(np.argmax(u)); return dict(w=u.max() * 1e3 * k * crack, el=u.max() * 1e3, at=(P.xs[i // len(P.ys)], P.ys[i % len(P.ys)]), lim=5370 / 250, mcr=mcr, m=mf, crack=crack)
DEFL = deflection()


def tip_deflection():
    """Free corner of the south eave: creep, and the cracked section over the wall at axis Б."""
    Ec = C['materials']['Ecm'] * 1e3 / (1 + C['creep']); u = S['qp']['u'][0::3]; ny = len(P.ys); w = max(v for i, v in enumerate(u) if P.xs[i // ny] > 10.75 and P.ys[i % ny] < 1.5)
    M = max(-slab.M['qp'][e][1] for e in P.els if slab.CENTRE[e][0] > 10.75 and 1.2 < slab.CENTRE[e][1] < 2.0); As = (as_m(*BASE['top']) + as_m(*EXTRA['y4'][2:])) * 1e-6; n = 200e6 / Ec * As; d = slab.D_EFF
    x = -n + math.sqrt(n * n + 2 * n * d); ratio = slab.H ** 3 / 12 / (x ** 3 / 3 + n * (d - x) ** 2); mcr = C['materials']['fctm'] * 1e3 * slab.H ** 2 / 6; z = 0 if M < mcr else 1 - .5 * (mcr / M) ** 2
    return dict(w=w * 1e3 * (1 + C['creep']) * (1 - z + z * ratio), lim=2 * 2300 / 250, M=M, ratio=ratio)
TIP = tip_deflection()


def span_forces(name):
    """Beam effects away from continuous walls: shear only where at least one end of a segment is free."""
    segs, EI = P.beams[name]; d = slab.beam_design(name); V = 0
    from slab_fem import beam
    for p, q, L, dd in segs:
        if not (P.fixed[dd[0]] and P.fixed[dd[2]]): V = max(V, abs((beam(L, EI) @ S['uls']['u'][dd])[0]))
    pts = [o for o in d['pts']]; h = d['h']; b = .25; dd_ = h - .05; nu = min(1 + math.sqrt(200 / (dd_ * 1e3)), 2)
    return dict(sag=max(o[2] for o in pts), hog=max(-min(o[2] for o in pts), 0), V=V, h=h, As=area(max(d['sag'], 0), dd_, b), At=area(max(d['hog'], 0), dd_, b), Amin=max(.26 * 2.6 / 500, .0013) * b * dd_ * 1e6, VRds=2 * A1[8] / .10 * 1e-6 * 435e3 * .9 * dd_ * 1.0)
BEAM = {n: span_forces(n) for n in P.beams}
BELT_MAX = {k: max(v[k] for n, v in BEAM.items() if n.startswith('П')) for k in ('sag', 'hog', 'V', 'As', 'At')}
STEEL = {'Г1': ((2, 16), (3, 16)), 'Г2': ((3, 16), (3, 16)), 'Г3': ((3, 16), (3, 16)), 'Г4': ((2, 14), (2, 14)), 'Г5': ((2, 14), (2, 14)), 'Г6': ((2, 14), (2, 14)),   # горе, долу
         'Г13': ((2, 16), (3, 16))}
BELT_EXTRA = {'П5': (2, 14, 3.0, 'по ос 5 при ос Е'), 'П14': (2, 14, 4.0, 'по ос Е над края на Г3')}
TRIB = {'Г2': (3.55, 3.85, 3.73), 'Г3': (4.12, 5.62, 3.63)}   # отвор на гредата, отвори на плочата от двете страни


def hand_check(n):
    """Free-span moment from 45° slab load, less half the support moment, against the bottom bars."""
    q = 1.35 * (slab.H * 25 + Q['slab_finish'] + roof.L['g']) + 1.05 * Q['attic'] + 1.5 * roof.L['s']; s = BEAMS[n][1]; ly, l1, l2 = TRIB[n]; lx = (min(l1, ly) + min(l2, ly)) / 2
    M0 = q * lx * (3 * ly ** 2 - lx ** 2) / 24 + 1.35 * 25 * s[0] * (s[1] - slab.H) * ly ** 2 / 8; k, d = STEEL[n][1]; As = k * A1[d] * 1e-6; dd = s[1] - .05
    return dict(q=q, M0=M0, M=M0 - BEAM[n]['hog'] / 2, MRd=As * slab.FYD * (dd - As * slab.FYD / (slab.BEFF * slab.FCD) / 2))
HAND = {n: hand_check(n) for n in TRIB}


# ---------------------------------------------------------------- bar schedule
def col_type(c):
    a = max(c[2] - c[0], c[3] - c[1]); n = max(4, 2 * math.ceil(.01 * .25 * a * 1e6 / A1[16] / 2 - 1e-9)); return round(a * 100, 1), n


def split(l, d, top=12.0):
    """Bar pieces for a run: stock length 12 m and laps of 50 diameters."""
    lap = max(.05 * d, .4) if d < 12 else .05 * d; out = []
    while l > top: out.append(top); l -= top - lap
    return out + [math.ceil(l * 20) / 20]


ROWS = []
def add(el, shape, d, count, length, dims=(), note=''):
    ROWS.append(dict(pos=len(ROWS) + 1, el=el, shape=shape, d=d, n=int(round(count)), l=round(length, 2), dims=dims, note=note)); return ROWS[-1]


def linear(el, d, k, runs, note='', shape='I'):
    """k bars along every run, cut to stock lengths; the total is booked in 12 m bars."""
    t = sum(k * sum(split(r, d)) for r in runs); add(el, shape, d, math.ceil(t / 12), 12.0, (12.0,), note)


def runs_of(lines): return [math.dist(a[:2], a[2:]) + .19 for a in lines]
RUNS_F = runs_of(FAXES); LEN_F = sum(RUNS_F) - 0; LEN_MID = MID[1] - MID[0]
G_AX = [LineString([a[:2], a[2:]]) for a in FAXES]; G_LEN = sum(g.intersection(box(-1, -1, 7.44, 10.74)).length for g in G_AX)
cw = FN['cover_wall']
def foundation_bars():
    linear('ОИ', 12, 4, RUNS_F, 'надлъжно в ивицата'); add('ОИ', 'I', 10, (LEN_F - LEN_MID) / .2, FN['width'] - .1, (FN['width'] - .1,), 'напречно през 20'); add('ОИ', 'I', 10, LEN_MID / .2, FN['width_middle'] - .1, (FN['width_middle'] - .1,), 'напречно през 20, ос 757,5')
    hh, hg = LV['house_wall_base'] - LV['founding'] - .06 - cw, LV['garage_wall_base'] - LV['founding'] - .06 - cw; w = FN['wall'] - 2 * cw
    add('ОС', 'O', 8, (LEN_F - G_LEN) / .2, 2 * (w + hh) + .2, (w, round(hh, 3)), 'стремена през 20'); add('ОС', 'O', 8, G_LEN / .2, 2 * (w + hg) + .2, (w, round(hg, 3)), 'стремена през 20, гараж')
    linear('ОС', 14, 4, RUNS_F, '2 горе и 2 долу'); linear('ОС', 10, 6, RUNS_F, 'по 3 на лице'); nj = 40; add('ОС', 'L', 14, nj * 4, 1.4, (.7, .7), 'връзки в ъгли и пресичания')
    for nm, s in (('Ф1', FN['pad_garage']), ('Ф2', FN['pad_porch'])): add(nm, 'U', 12, 2 * (math.ceil((s[0] - .1) / .15) + 1), s[0] - .1 + .4, (.2, s[0] - .1, .2), 'двете посоки през 15')
    ll = sum(l.length for l in LIGHT); linear('ОЛ', 10, 6, [l.length for l in LIGHT], '3 в ивицата и 3 в стената'); add('ОЛ', 'L', 8, ll / .2, 1.65, (1.35, .3), 'през 20')


def column_bars():
    by = defaultdict(int)
    for c in COLS: by[col_type(c)] += 1
    n16 = sum(n * k for (_, n), k in by.items()); a0 = LV['house_wall_base']; add('К', 'L', 16, n16, a0 + .8 - LV['founding'] - .08 + .3, (round(a0 + .8 - LV['founding'] - .08, 2), .3), 'чакащи пръти от основите')
    add('К', 'L', 16, n16, LV['slab_top'] - .04 - a0 + .25, (round(LV['slab_top'] - .04 - a0, 2), .25), 'над основите, снаждане 80'); ns = math.ceil((SOFFIT - a0 - 1.2) / .15) + math.ceil(1.2 / .1) + 5
    for (a, n), k in sorted(by.items()): add(f'К 25/{a:g}', 'O', 8, k * ns, 2 * (.19 + a / 100 - .06) + .2, (.19, round(a / 100 - .06, 3)), 'стремена 10/15')
    inner = sum((n - 4) // 2 * k for (_, n), k in by.items()); add('К', 'S', 8, inner * ns, .39, (.19,), 'напречни връзки при 6 и повече пръта')
    return by, ns


def beam_bars():
    runs = [math.dist(a[:2], a[2:]) + .19 for n, a in enumerate(AXES) if f'П{n}' in P.beams]; linear('П', 14, 4, runs, '2 горе и 2 долу'); add('П', 'O', 8, sum(runs) / .15, 2 * (.19 + .34) + .2, (.19, .34), 'стремена през 15'); add('П', 'L', 14, 4 * 40, 1.4, (.7, .7), 'връзки в ъгли и пресичания')
    for k, d, l, t in BELT_EXTRA.values(): add('П', 'I', d, k, l, (l,), 'горе допълнително ' + t)
    for n, (t, b) in STEEL.items():
        a, s = BEAMS[n]; L = math.dist(a[:2], a[2:]) + (-.06 if n == 'Г1' else .19)
        for (k, d), w in ((t, 'горе'), (b, 'долу')): add(n, 'U', d, k, L + .5, (.25, round(L, 2), .25), w)
        add(n, 'O', 8, L / .125, 2 * (.19 + s[1] - .06) + .2, (.19, round(s[1] - .06, 2)), 'стремена 10/15')
    nl = [(max(o[0][2] - o[0][0], o[0][3] - o[0][1])) for o in OPEN if o[2] < SOFFIT - .15]
    linear('Щ', 12, 4, [w + .5 for w in nl], 'щурцове 25/20'); add('Щ', 'O', 8, sum(w + .5 for w in nl) / .15, 2 * (.19 + .14) + .2, (.19, .14), 'стремена през 15'); return nl


def slab_bars():
    x0, y0, x1, y1 = roof.EAVES.bounds; c = .03; In = roof.inset(c)
    for face, (d, s) in BASE.items():
        for dr in 'xy':
            cnt = defaultdict(int); lo, hi = (y0, y1) if dr == 'x' else (x0, x1); n = int((hi - lo) / s)
            for i in range(n):
                v = lo + s * (i + .5); g = In.intersection(LineString([(x0 - 1, v), (x1 + 1, v)] if dr == 'x' else [(v, y0 - 1), (v, y1 + 1)]))
                for q in getattr(g, 'geoms', [g]):
                    for p in split(q.length, d): cnt[p] += 1
            for l, k in sorted(cnt.items(), reverse=True): add('ПЛ долу' if face == 'bottom' else 'ПЛ горе', 'I', d, k, l, (l,), f'по {"X" if dr == "x" else "Y"} през {s * 100:.0f}')
    for k, (dr, r, d, s) in EXTRA.items():
        l, w = (r[2] - r[0], r[3] - r[1]) if dr == 'x' else (r[3] - r[1], r[2] - r[0]); add('ПЛ горе', 'I', d, math.ceil(w / s) + 1, l, (round(l, 2),), f'допълнителна {k}')['key'] = k
    add('ПЛ ръб', 'U', 8, roof.EAVES.length / .2, 1.15, (.5, .15, .5), 'по свободния ръб през 20'); add('ПЛ отвор', 'I', 12, 16, 1.4, (1.4,), 'около двата комина')
    add('ПЛ столчета', 'S', 8, roof.EAVES.area * 1.5, .9, (.9,), 'столчета за горната мрежа')


foundation_bars(); COL_N, N_ST = column_bars(); LINTELS = beam_bars(); slab_bars()
for r in ROWS: r['kg'] = r['n'] * r['l'] * MASS[r['d']]
KG = sum(r['kg'] for r in ROWS); KG_EL = defaultdict(float)
for r in ROWS: KG_EL[r['el'].split()[0]] += r['kg']


# ---------------------------------------------------------------- quantities
def quantities():
    q = {}; hF, hW = FN['height'], LV['house_wall_base'] - FOOT_TOP; allfoot = unary_union([STRIPS, PAD_G, PAD_P, LIGHT_FOOT]); foot2 = unary_union([STRIPS, PAD_G, PAD_P])
    q['strip_area'] = unary_union([OUTLINE, B_(VER), B_(TER), B_(POR)]).buffer(1, join_style='mitre').area; q['humus'] = q['strip_area'] * .3
    dig = allfoot.buffer(.3, join_style='mitre'); depth = -LV['founding'] + FN['lean'] - .3; q['exc'] = dig.area * depth; q['exc_m'] = .92 * q['exc']; q['exc_h'] = .08 * q['exc']
    q['lean'] = allfoot.buffer(.05, join_style='mitre').area * FN['lean']; q['c_foot'] = foot2.area * hF + LIGHT_FOOT.area * .3
    gw = FWALL.intersection(GARAGE).area; q['c_fwall'] = (FWALL.area - gw) * hW + gw * (LV['garage_wall_base'] - FOOT_TOP) + LIGHT_WALL.area * (.44 + .7) + (.125 + .0625) * .9
    inner = OUTLINE.difference(FWALL); ga = inner.intersection(GARAGE).area; ho = inner.area - ga; out_ = (B_(VER).union(B_(TER)).union(B_(POR))).difference(FWALL.union(LIGHT_WALL)).area
    q['a_garage'], q['a_house'], q['a_out'] = ga, ho, out_; q['c_ground'] = ga * G0['h_garage'] + (ho + out_) * G0['h_house']; q['gravel'] = (ga + ho + out_) * G0['fill']; q['foil'] = (ga + ho) * 1.1
    q['fill_in'] = ho * (.12 + .3) + out_ * (.12 + .3) + ga * (.3 - .09); vol = q['lean'] + foot2.area * hF + LIGHT_FOOT.area * .3 + (FWALL.area + LIGHT_WALL.area) * .3; q['backfill'] = q['exc'] - vol; q['haul'] = max(vol, 0); q['fill_buy'] = q['fill_in']
    q['steps'] = 2 * (1.2 * .75 * .3) + 3.6 * .3 * .3 + 4.0 * .3 * .15 + .8; q['parapet'] = 5.0 * .12 * 1.0
    q['f_foot'] = foot2.length * hF + LIGHT_FOOT.length * .3; q['f_fwall'] = FWALL.length * hW - 0 + LIGHT_WALL.length * 1.14 + 10 + 4 * .75 * .9 * 2
    hcol = SOFFIT; v = f = 0
    for c in COLS: a, b = c[2] - c[0], c[3] - c[1]; h = hcol - base((c[0] + c[2]) / 2, (c[1] + c[3]) / 2); v += a * b * h; free = B_(c).buffer(.02).boundary.length; touch = WALL_AREA.difference(COL_AREA).buffer(.001).intersection(B_(c).buffer(.02).boundary).length; f += (2 * (a + b) - min(touch, 2 * (a + b) - .5)) * h
    q['c_col'], q['f_col'], q['n_col'] = v, f, len(COLS)
    lb = WALL_AREA.area / .25; q['l_belt'] = lb; dz = BELT[1] - slab.H; free = [(math.dist(a[:2], a[2:]) - .25, s[0]) for n, (a, s) in BEAMS.items() if n != 'Г1']
    q['c_beam'] = lb * .25 * dz + sum(l * b * dz for l, b in free); q['f_beam'] = 2 * lb * dz + sum(OPEN_W(o) * .25 for o in OPEN) + sum(l * (2 * dz + b) for l, b in free)
    q['c_lintel'] = sum((w + .5) * .25 * .2 for w in LINTELS); q['f_lintel'] = sum((w + .5) * .4 + w * .25 for w in LINTELS)
    rib = C['slab']['edge'] - slab.H; q['c_slab'] = (roof.EAVES.area - .4) * slab.H + roof.EAVES.length * .1 * rib; q['f_slab'] = roof.EAVES.area - WALL_AREA.area - .4 - sum(l * b for l, b in free); q['f_edge'] = roof.EAVES.length * (C['slab']['edge'] + rib)
    op = unary_union([B_(o[0]) for o in OPEN]); mz = 0
    for poly, b0 in ((WALL_AREA.intersection(GARAGE), LV['garage_wall_base']), (WALL_AREA.difference(GARAGE), LV['house_wall_base'])):
        mz += poly.difference(COL_AREA).difference(op).area / .25 * (SOFFIT - b0) + sum(B_(o[0]).difference(COL_AREA).intersection(poly).area / .25 * (max(SOFFIT - o[2] - .2, 0) + max(o[1] - (LV['garage_wall_base'] if b0 < .4 else .6), 0) + (0 if b0 < .4 else (.16 if o[1] > .61 else 0))) for o in OPEN)
    q['m25'] = mz; w12 = unary_union([B_(w) for w in WALLS12]).difference(WALL_AREA); hs = LV['slab_soffit'] - .02
    q['m12'] = sum(p.area / .12 * (hs - (.26 if in_garage(*p.centroid.coords[0]) else .44)) for p in [B_(w).difference(WALL_AREA) for w in WALLS12]) - sum(OPEN_W(o) * (o[2] - o[1]) for o in OPEN12); q['n_l12'] = len(OPEN12)
    q['dpc'] = WALL_AREA.area + w12.area; ext = OUTLINE.length; q['wp'] = ext * (.6 + .44); q['xps'] = ext * 1.04; q['ext'] = ext
    q['plate'] = roof.inset(roof.RINGS[0]).exterior.length; q['purl'] = sum(g.length for g, _ in roof.PURLINS); q['hips'] = sum(g.length for g in roof.HIPS) * math.sqrt(1 + (roof.R['slope'] / math.sqrt(2)) ** 2); q['valley'] = sum(g.length for g in roof.VALLEYS) * math.sqrt(1 + (roof.R['slope'] / math.sqrt(2)) ** 2)
    q['ridge'] = sum(g.length for g, _ in roof.RIDGES); q['raft'] = sum(g.length for g in roof.RAFTERS) / roof.COS; q['posts'] = sum(max(roof.R['slope'] * d - .43, .3) for *_, d in roof.POSTS); q['n_posts'] = len(roof.POSTS)
    a = lambda k: roof.R[k][0] * roof.R[k][1]; q['timber'] = dict(plate=q['plate'] * a('plate'), purlin=q['purl'] * a('purlin'), hip=(q['hips'] + q['valley']) * a('hip'), rafter=q['raft'] * a('rafter'), post=q['posts'] * a('post') + q['n_posts'] * .6 * .12 * .08, tie=len(roof.POSTS) * 2 * 2.6 * a('tie') / 2 + len(roof.POSTS) * 2 * .9 * .05 * .1)
    q['v_timber'] = sum(q['timber'].values()); q['a_roof'] = roof.EAVES.area / roof.COS; q['gutter'] = roof.EAVES.length; q['down'] = 8 * 4.2; q['straps'] = len(roof.RAFTERS); q['anch'] = math.ceil(q['plate'] / 1.0)
    q['chim'] = [LV['chimney_top'] - .26, LV['chimney_top'] - 1.7]; q['kg'] = KG; q['mesh6'] = (ho + out_) * 1.1 * 2 * .222 / .15; q['mesh8'] = ga * 1.1 * 2 * .395 / .15 + 5 * 2 * (.395 / .2) * 1.1
    q['c_total'] = sum(q[k] for k in ('c_foot', 'c_fwall', 'c_ground', 'steps', 'parapet', 'c_col', 'c_beam', 'c_lintel', 'c_slab')); return q


def OPEN_W(o): r = o[0]; return max(r[2] - r[0], r[3] - r[1])


QTY = quantities()

if __name__ == '__main__':
    f = lambda d: {k: (round(float(v), 3) if isinstance(v, (float, np.floating)) else v) for k, v in d.items()}
    print('outline', OUTLINE.area); print('soil max', PMAX, 'pads', {k: f(v) for k, v in PADS.items()}); print('seismic', f(SEIS)); print('ag .32', f(seismic(.32))); seismic()
    print('wind', f(WIND), 'fk', fk, 'fd', fd, 'HW', HW)
    for s in SEG: print('Y' if s['vert'] else 'X', round(s['c'], 3), round(s['a'], 2), round(s['b'], 2), 'l', round(s['l'], 2), 'ties', len(s['ties']), 'SHEAR' if s['shear'] else '-', 'N', round(s['N_uls']), 'uN', round(s['uN'], 2), *(f"V {s['V']:.0f} uV {s['uV']:.2f} uM {s['uM']:.2f}",) if s['shear'] else ())
    for k, v in SLAB.items(): print('slab', k, [round(float(x), 2) if not isinstance(x, tuple) else tuple(round(float(t), 2) for t in x) for x in v])
    print('deflection', f(DEFL)); print('belt', f(BELT_MAX))
    for n in BEAMS: print(n, f(BEAM[n]), 'have', STEEL[n])
    print({k: v for k, v in COL_N.items()}, N_ST); print(f({k: v for k, v in QTY.items()})); print('kg', round(KG), {k: round(v) for k, v in KG_EL.items()}, 'positions', len(ROWS), 'kg/m3', KG / (QTY['c_total'] - QTY['c_ground']))
