"""Reinforcement and checks for every element of frame.py: EN 1992-1-1 and EN 1998-1, ductility class DCM."""
import math
from functools import lru_cache

import numpy as np

from frame import *

A1 = {d: math.pi * d * d / 4 for d in (8, 10, 12, 14, 16, 20)}; MASSK = {8: .395, 10: .617, 12: .888, 14: 1.21, 16: 1.58, 20: 2.47}
FYD, FCD, FCTM = 435e3, 25e3 / 1.5, 2.6
A = lambda *g: sum(n * A1[d] for n, d in g)


@lru_cache(None)
def resist(b, h, bars, N):
    """Bending resistance with axial force: bars [(distance from the tension face, mm2)], rectangular block."""
    def force(x):
        F, Mo = .8 * x * b * FCD, .8 * x * b * FCD * (h / 2 - .4 * x)
        for y, a in bars: e = .0035 * (x - (h - y)) / x; s = max(-FYD, min(FYD, e * 200e6)); F += a * 1e-6 * s; Mo += a * 1e-6 * s * (y - h / 2)
        return F, Mo
    lo, hi = 1e-4, 1.25 * h
    for _ in range(60): x = (lo + hi) / 2; lo, hi = (x, hi) if force(x)[0] < N else (lo, x)
    return force(x)[1]
def section(b, h, bars, N=0.0): return resist(b, h, tuple(bars), N)
def beam_mrd(top, bot, h, face, d1=.05):
    """Hogging ('top') or sagging ('bottom') resistance of a 25 cm web."""
    t, o = (top, bot) if face == 'top' else (bot, top); return section(BW, h, [(d1, t), (h - d1, o)])


def span_loads(c):
    """Slab and roof load carried by each beam span: every loaded grid point goes to the nearest span."""
    f = S[c]['f'].reshape(-1, 3)[:, 0]; ny = len(P.ys); seg = {f'{g["line"]}{g["i"]}': (*at(LINES[g['line']], g['s0']), *at(LINES[g['line']], g['s1'])) for g in GB}; keys = list(seg); s = np.array([seg[k] for k in keys]); out = dict.fromkeys(keys, 0.0)
    for i in np.nonzero(f)[0]:
        x, y = P.xs[i // ny], P.ys[i % ny]; dx, dy = np.maximum(np.maximum(s[:, 0] - x, x - s[:, 2]), 0), np.maximum(np.maximum(s[:, 1] - y, y - s[:, 3]), 0); d = np.hypot(dx, dy); near = np.nonzero(d < d.min() + 1e-6)[0]
        for k in near: out[keys[k]] += f[i] / len(near)
    return out
WS = {c: span_loads(c) for c in ('uls', 'seis')}


def spans_of(kind):
    """{line: [span]} with stations [(s, hog, sag)] in kNm and the gravity shear."""
    out = {}
    for g in GB:
        if kind == 'r' and g['line'] in LIGHT['no_grade']: continue
        k = f'{g["line"]}{g["i"]}'; ln = g['s1'] - g['s0']; f = SE['overstrength'] if kind == 'r' else 1; q = quake(lambda c: R3[c]['F'][kind + k]) * f; m1, m2 = q[4], q[10]; rows = []; L = SP.el[kind + k]['L']; s_ = g['a'][4]
        if kind == 't':
            U, D = ({round(s, 4): (m, v) for s, m, v in beam_grav(c, g['line']) if g['s0'] - .03 <= s <= g['s1'] + .03} for c in ('uls', 'seis')); st = [(s, U[s][0], D[s][0]) for s in sorted(U)]; Vg, Vs = (.575 * WS[c][k] + abs(st[0][i] - st[-1][i]) / ln for c, i in (('uls', 1), ('seis', 2)))
        else:
            def grav(c, s): F_, w, t = R3[c]['F'][kind + k], g['w'] * (1.35 if c == 'uls' else 1), s - s_; a, b = F_[4], -F_[10]; return a + (b - a) * t / L + w * t * (L - t) / 2 - w * L * L / 12
            st = [(s, grav('uls', s), grav('seis', s)) for s in np.linspace(g['s0'], g['s1'], 21)]; Vg, Vs = (abs(R3[c]['F'][kind + k][2]) + g['w'] * z * ln / 2 for c, z in (('uls', 1.35), ('seis', 1)))
        for s, u, d in st: t = (s - g['s0']) / ln; e = max(m1 * (1 - t), m2 * t); rows.append((s, max(-u, e - d, 0), max(u, e + d, 0)))
        out.setdefault(g['line'], []).append(dict(g, ln=ln, st=rows, Vg=Vg, Vs=Vs, VE=q[2], h=BHL(g['line']) if kind == 't' else g['h']))
    return out


BASES = [((2, 16),), ((3, 16),), ((4, 16),), ((2, 20), (1, 16)), ((3, 20),), ((4, 20),)]
EXTRA = [((1, 16),), ((2, 16),), ((2, 20),), ((3, 20),)]
def design_line(sp, kind):
    """Uniform top and bottom bars for the line, extra top bars over the supports that need them, stirrups by capacity."""
    d1 = .05 if kind == 't' else .06; amin = .5 * FCTM / 500 * BW * (max(s['h'] for s in sp) - d1) * 1e6; n = len(sp) + 1; peak = lambda s, i: max(r[i] for r in s['st'])
    ends = [([(sp[j - 1]['st'][-1][1], sp[j - 1]['h'])] if j else []) + ([(sp[j]['st'][0][1], sp[j]['h'])] if j < n - 1 else []) for j in range(n)]
    def holds(top, e, need): deep = d1 + (.01 if sum(q[0] for q in top + e) > 4 else 0); return all(beam_mrd(A(*top, *e), 402, h, 'top', deep) >= m for m, h in need)
    for top in BASES:
        if A(*top) < amin or not holds(top, (), [(max((r[1] for r in s['st'] if .27 * s['ln'] < r[0] - s['s0'] < .73 * s['ln']), default=0), s['h']) for s in sp]): continue
        ex = [next((e for e in ((), *EXTRA) if holds(top, e, need)), None) for need in ends]
        if None not in ex: break
    tmax = A(*top) + max(A(*e) for e in ex); bot = next(o for o in BASES if A(*o) >= max(amin, .5 * tmax) and all(beam_mrd(A(*top), A(*o), s['h'], 'bottom', d1) >= peak(s, 2) for s in sp)); extra = []
    for j, e in enumerate(ex):
        if not e: continue
        def reach(s, left):
            if s is None: return None
            st = s['st'] if left else s['st'][::-1]; base = beam_mrd(A(*top), A(*bot), s['h'], 'top', d1); z = [abs(r[0] - st[0][0]) for r in st if r[1] > base]; return min(math.ceil(max(max(z, default=0) + s['h'], 45 * e[0][1] / 1000, .25 * s['ln']) * 20) / 20, s['ln'])
        lf, rt = reach(sp[j - 1] if j else None, False), reach(sp[j] if j < n - 1 else None, True); own = sp[j - 1]['b'] if j else sp[0]['a']; extra.append(dict(j=j, bars=e, left=lf, right=rt, face=(own[1], own[2]), name=own[0]))
    rows = []
    for i, s in enumerate(sp):
        Mt = [beam_mrd(A(*top, *ex[j]), A(*bot), s['h'], 'top', d1 + (.01 if sum(q[0] for q in top + ex[j]) > 4 else 0)) for j in (i, i + 1)]; Mb = beam_mrd(A(*top), A(*bot), s['h'], 'bottom', d1); z = .9 * (s['h'] - d1); V = max(s['Vg'], s['Vs'] + ((max(Mt) + Mb) / s['ln'] if kind == 't' else s['VE'])); vr = {k: 2 * A1[k] / .1 * 1e-6 * FYD * z for k in (8, 10)}; ds = 8 if V <= .97 * vr[8] else 10
        rows.append(dict(V=V, VRd=vr[ds], ds=ds, mid=.15 if V <= vr[ds] / 1.5 else .10, hog=peak(s, 1), sag=peak(s, 2), MRdt=max(Mt), MRdb=Mb, u=max(peak(s, 2) / Mb, s['st'][0][1] / Mt[0], s['st'][-1][1] / Mt[1], V / vr[ds])))
    return dict(top=top, bot=bot, extra=extra, rows=rows, spans=sp, u=max(r['u'] for r in rows))
TB = {k: design_line(v, 't') for k, v in spans_of('t').items() if BHL(k) > H}; RB = {k: design_line(v, 'r') for k, v in spans_of('r').items()}


# ---------------------------------------------------------------- slab, field by field
D_EFF = H - C['slab']['cover'] - .015; BARS = [(8, .20), (8, .15), (10, .20), (10, .15), (12, .15)]; DIST = (8, .25); ASMIN = max(.26 * FCTM / 500, .0013) * D_EFF * 1e6
PAN = {k: cm(v) for k, v in G['panels'].items()}; ETOP = [(dr, cm(r), dd, s / 100) for dr, r, dd, s in G['extra_top']]
def wood(m): mx, my, t = m; t = abs(t); return max(mx + t, 0) * 1.1, max(my + t, 0) * 1.1, max(t - mx, 0), max(t - my, 0)
CORE = unary_union([LineString([l[:2], l[2:]]).buffer(.124, cap_style='square') for l in LINES.values()]); FREE_EL = [e for e in P.els if not CORE.contains(Point(CEN[e]))]
def mrd(As, d=D_EFF): x = As * FYD * 1e-6; return x * (d - x / FCD / 2)
def demand():
    """{element: (bottom x, bottom y, top x, top y)}, each averaged over 1 m across its bars."""
    w = {e: wood(m) for e, m in M['uls'].items()}; lane = [{}, {}]; size = lambda f, k: P.ys[f[1] + 1] - P.ys[f[1]] if k else P.xs[f[0] + 1] - P.xs[f[0]]
    for e in FREE_EL: lane[1].setdefault(e[0], []).append(e); lane[0].setdefault(e[1], []).append(e)
    def avg(e, i): k = 1 - i % 2; near = [f for f in lane[k][e[1 - k]] if abs(CEN[f][k] - CEN[e][k]) <= .5]; return sum(w[f][i] * size(f, k) for f in near) / sum(size(f, k) for f in near)
    return {e: tuple(avg(e, i) for i in range(4)) for e in FREE_EL}
DEM = demand(); RHO = lambda b: A1[b[0]] / b[1]
def clear(r): return r[2] - r[0] - BW, r[3] - r[1] - BW
def fields():
    out = {}
    for n, r in PAN.items():
        el = [e for e in FREE_EL if B_(r).contains(Point(CEN[e]))]; m = [max(DEM[e][i] for e in el) for i in (0, 1)]; b = [next(o for o in BARS if RHO(o) >= ASMIN and mrd(RHO(o)) >= v) for v in m]; out[n] = dict(r=r, l=clear(r), m=m, bars=b, u=max(v / mrd(RHO(o)) for v, o in zip(m, b)))
    return out
FIELD = fields()


def cells():
    """Fields cut by the beams that cross them: [(rectangle, reach of the top bars)]."""
    out = []
    for n, r in PAN.items():
        cut = [l[1] for l in LINES.values() if horiz(l) and l[0] <= r[0] + .01 and l[2] >= r[2] - .01 and r[1] + .1 < l[1] < r[3] - .1]; ys = [r[1], *sorted(cut), r[3]]; out += [((r[0], a, r[2], b), G['top_reach'].get(n, math.ceil(.3 * min(clear(r)) * 20 - 1e-6) / 20)) for a, b in zip(ys, ys[1:])]
    return out
CELLS = cells(); NARROW = 2.0
def supports():
    """Top bars across every beam: side 0 is left or below. A narrow field is crossed to the slab edge."""
    out = []
    for k in (0, 1):
        for c in sorted({round(r[i], 4) for r, _ in CELLS for i in (k, k + 2)}):
            side = [[(r, q) for r, q in CELLS if abs(r[k + 2 - 2 * s] - c) < 1e-3] for s in (0, 1)]; cuts = sorted({round(r[i], 4) for v in side for r, _ in v for i in (1 - k, 3 - k)}); run = []
            for a, b in zip(cuts, cuts[1:]):
                nb = [next(((r, q) for r, q in v if r[1 - k] < (a + b) / 2 < r[3 - k]), None) for v in side]
                if not any(nb): continue
                thin = [n is not None and n[0][k + 2] - n[0][k] - BW < NARROW for n in nb]
                if None in nb and any(thin): continue
                reach = [None if n is None else n[0][k + 2] - n[0][k] - .03 if t else n[1] for n, t in zip(nb, thin)]; hook = [n is None or t for n, t in zip(nb, thin)]; z = run[-1] if run else None
                if z and z['b'] == a and z['hook'] == hook and [p is None for p in z['reach']] == [q is None for q in reach] and all(p is None or abs(p - q) <= .35 for p, q in zip(z['reach'], reach)): z['b'] = b; z['reach'] = [p if p is None else max(p, q) for p, q in zip(z['reach'], reach)]
                else: run.append(dict(dir='xy'[k], c=c, a=a, b=b, reach=reach, hook=hook, i=0))
            out += run
    for g in out: g['ends'] = [g['c'] + (-1, 1)[s] * (BW / 2 - (.03 if q is None else 0) + (q or 0)) for s, q in enumerate(g['reach'])]
    return out
TOP = supports()
def held(d, t): return min(max((t - D_EFF) / (.0403 * d), 0), 1)
def top_steel(e, i):
    """mm2/m of top bars in direction i (0 x, 1 y) at an element, anchorage and tension shift taken off."""
    p = CEN[e]; s = 0
    for g in TOP:
        k = 'xy'.index(g['dir']); u, v = p[k], p[1 - k]; lo, hi = g['ends']
        if not (lo < u < hi and g['a'] - .15 < v < g['b'] + .15): continue
        if k == i: b = BARS[g['i']]; s += RHO(b) * min(9 if h else held(b[0], abs(u - z)) for z, h in zip(g['ends'], g['hook'])) if not all(g['hook']) else RHO(b)
        else: s += RHO(DIST) * held(DIST[0], min(v - g['a'], g['b'] - v) + .15)
    return s + sum(RHO((dd, q)) * held(dd, min(p[i] - r[i], r[i + 2] - p[i])) for dr, r, dd, q in ETOP if 'xy'.index(dr) == i and B_(r).contains(Point(p)))
PLAIN = .8 * .7 * FCTM / 1.5 * 1e3 * H * H / 6     # неармирано сечение, EN 1992-1-1, 12.3.1
def top_design():
    """Raises the bars of each support until the moments beside it are carried."""
    over = lambda g, k: any(DEM[e][2 + k] > mrd(top_steel(e, k)) for e in g['el'])
    for g in TOP:
        k = 'xy'.index(g['dir']); g['el'] = [e for e in FREE_EL if g['a'] < CEN[e][1 - k] < g['b'] and g['ends'][0] < CEN[e][k] < g['ends'][1] and DEM[e][2 + k] > PLAIN / 2 and min(9 if h else held(8, abs(CEN[e][k] - z)) for z, h in zip(g['ends'], g['hook'])) > .95]
        while over(g, k) and g['i'] < len(BARS) - 1: g['i'] += 1
        g['m'], g['u'] = max(((DEM[e][2 + k], DEM[e][2 + k] / mrd(top_steel(e, k))) for e in g['el']), default=(0, 0)); g['u'] = max((DEM[e][2 + k] / mrd(top_steel(e, k)) for e in g['el']), default=0)
top_design()
def top_check():
    """(use where the steel carries, points over 1, largest moment left to plain concrete)"""
    u, over, bare = 0, [], 0
    for e in FREE_EL:
        for i in (0, 1):
            m, r = DEM[e][2 + i], mrd(top_steel(e, i))
            if m <= r: u = max(u, m / max(r, 1e-6))
            elif m <= PLAIN: bare = max(bare, m)
            else: over.append((round(float(m), 1), round(float(r), 1), 'xy'[i], tuple(round(float(v), 2) for v in CEN[e])))
    return u, over, bare
TOPU, OVER, BARE = top_check(); SLABU = {'долу': max(f['u'] for f in FIELD.values()), 'горе': TOPU}
def deflection():
    u = S['qp']['u'][0::3]; i = int(np.argmax(u)); mcr = FCTM * 1e3 * H * H / 6; mf = max(max(m[0], m[1]) for m in M['sls'].values()); z = 0 if mf < mcr else 1 - .5 * (mcr / mf) ** 2; return dict(w=u.max() * 1e3 * (1 + 2.5) * (1 + 3 * z), at=(P.xs[i // len(P.ys)], P.ys[i % len(P.ys)]), lim=5370 / 250, m=mf, mcr=mcr)
DEFL = deflection()


# ---------------------------------------------------------------- shear walls
WB = dict(edge=(6, 16), le=.40, web=(12, .15), hoop=(8, .10), horiz=(10, .15))
def wall_bars(l): c = .046; e = [(c + i * (WB['le'] - 2 * c) / 2, 2 * A1[16]) for i in range(3)]; web = l - 2 * WB['le']; n = max(int(web / WB['web'][1] + .5) - 0, 1); w = [(WB['le'] + web * (i + .5) / n, 2 * A1[WB['web'][0]]) for i in range(n)]; return e + w + [(l - y, a) for y, a in e], n
def walls():
    out = {}
    for n, r in WALLS.items():
        v = r[3] - r[1] > r[2] - r[0]; l = max(r[3] - r[1], r[2] - r[0]); bars, nw = wall_bars(l); iv, im = ((1, (5, 11)) if v else (2, (4, 10))); q = [quake(lambda c: R3[c]['F'][p + n]) for p in 'gc']; V = max(q[0][iv], q[1][iv]) * SE['wall_shear']; Mo = max(max(a[i] for i in im) for a in q); g = r and RE['seis'][n][0]
        Mg = max(abs(R3['seis']['F'][p + n][i]) for p in 'gc' for i in im); lo, hi = g - q[1][0], g + q[1][0] + 40; Mr = min(section(.25, l, bars, max(lo, 0)), section(.25, l, bars, hi)); z = .8 * l
        Vs = 2 * A1[WB["horiz"][0]] / WB['horiz'][1] * 1e-6 * FYD * z; Vmax = .25 * z * .6 * (1 - 25 / 250) * FCD / 2; Np = RE['uls'][n][0]; hw = ZT - FTOP
        q2 = [max(a[i] for i in ((4, 10) if v else (5, 11))) for a in q]; wk = section(l, .25, [(.05, 6 * A1[16] + nw * A1[WB['web'][0]]), (.20, 6 * A1[16] + nw * A1[WB['web'][0]])], max(lo, 0))
        ps, pw = ([max(pair(lambda c: R3[c]['F'][p + n][i])[j] for p in 'gc' for i in ii) for j in (0, 1)] for ii in (im, (4, 10) if v else (5, 11))); comb = max((a + Mg) / Mr + b / wk for a, b in zip(ps, pw))
        slide = min(sum(a for _, a in bars) * 1e-6 * FYD * .7 + .7 * max(lo, 0) * 0, .5 * .54 * FCD * .25 * l); out[n] = dict(l=l, V=V, VRd=min(Vs, Vmax), M=Mo + Mg, MRd=Mr, Mw=max(q2), MRw=wk, N=(lo, hi), nu=max(Np, hi) / (l * .25 * FCD), slide=slide, nw=nw, vert=v, u=max(V / min(Vs, Vmax), comb, V / slide), h=hw)
    return out
WD = walls()


# ---------------------------------------------------------------- columns
def col_bars(r):
    a = round(max(r[2] - r[0], r[3] - r[1]), 3); return a, (8 if a < .35 else 10), (14 if a < .35 else 16)
def columns():
    out = {}
    for n, r in COLS.items():
        a, b = r[2] - r[0], r[3] - r[1]; L, k, d = col_bars(r); c = .045; per = A1[d]
        def rows(depth, long): m = 3 if not long else (k - 2) // 2 if k > 8 else 3; m = m if not long else k // 2 - 1; ends = 3 if long else k // 2 - 1; return [(c, ends * per), (depth - c, ends * per)] + [(c + (depth - 2 * c) * i / (m - 1), 2 * per) for i in range(1, m - 1)]
        q = np.maximum(*[quake(lambda t: R3[t]['F'][p + n]) for p in 'gc']); g = RE['seis'][n][0]; hu, hs = HEADM['uls'][n], HEADM['seis'][n]; Nu = max(RE['uls'][n][0], 0) + 1.35 * a * b * 25 * 3.4; lo, hi = max(g - q[0], 0), g + q[0] + 15; u = []
        for N, mx, my in ((Nu, abs(hu[0]) + Nu * .02, abs(hu[1])), (Nu, abs(hu[0]), abs(hu[1]) + Nu * .02), *[(N, max(q[4], q[10]) * f + abs(hs[0]), max(q[5], q[11]) * e + abs(hs[1])) for N in (lo, hi) for f, e in ((1, .3), (.3, 1))]): Rx, Ry = section(b, a, rows(a, a > b or a == b), N), section(a, b, rows(b, b > a or a == b), N); u.append(mx / Rx + my / Ry)
        lc = SOFFIT - LV['ground_house']; Vc = 1.1 * 2 * max(section(b, a, rows(a, a >= b), hi) / 1, section(a, b, rows(b, b >= a), hi)) / lc; vr = 2 * A1[8] / .10 * 1e-6 * FYD * .9 * (max(a, b) - .05); out[n] = dict(a=L, n=k, d=d, N=Nu, lo=g - q[0], M=max(u), V=Vc, VRd=vr, nu=hi / (a * b * FCD), u=max(max(u), Vc / vr), size=(a, b))
    return out
CD = columns()


# ---------------------------------------------------------------- footings
def foot_type(n): f = FOOT[n]; return round((f[2] - f[0]) * 100), round((f[3] - f[1]) * 100)
FBAR = (12, .15)
def pads():
    out = {}; os_ = SE['overstrength']; KS = C['modulus']; d = FH - .06; rd = Q['soil_resistance']
    for n, r in EL.items():
        f = FOOT[n]; bx, by = f[2] - f[0], f[3] - f[1]; ar = bx * by; U = lambda c: R3[c]['u']['F' + n]; N = {c: -U(c)[2] * KS * ar for c in ('uls', 'sls', 'seis')}; mx = lambda c: U(c)[4] * KS * by * bx ** 3 / 12; my = lambda c: U(c)[3] * KS * bx * by ** 3 / 12
        ne2, ex2, ey2 = ([v * os_ for v in pair(f_)] for f_ in (lambda c: U(c)[2] * KS * ar, mx, my)); ne = max(ne2); edge = N['sls'] / ar + abs(mx('sls')) * 6 / (by * bx ** 2) + abs(my('sls')) * 6 / (bx * by ** 2); cases = [(N['uls'], abs(mx('uls')), abs(my('uls')))] + [(N['seis'] + s * ne2[i], ex2[i] + abs(mx('seis')), ey2[i] + abs(my('seis'))) for s in (-1, 1) for i in (0, 1)]
        pe, ecc = 0, 0
        for V, a, b in cases: u, v = a / max(V, 1), b / max(V, 1); ecc = max(ecc, u / bx, v / by); pe = max(pe, V / (max(bx - 2 * u, .05) * max(by - 2 * v, .05)))
        cx, cy = max(r[0] - f[0], f[2] - r[2]), max(r[1] - f[1], f[3] - r[3]); net = pe - 22; m = net * max(cx, cy) ** 2 / 2; As = m / (.9 * d * FYD) * 1e6; asmin = .0013 * d * 1e6; vc = .035 * min(1 + math.sqrt(200 / d / 1e3), 2) ** 1.5 * 5 * 1e3; v1 = net * max(max(cx, cy) - d, 0) / d; a_, b_ = r[2] - r[0], r[3] - r[1]; up = 2 * (a_ + b_) + 2 * math.pi * d; vp = 1.15 * max(N['uls'], N['seis'] + ne) / (up * d)
        out[n] = dict(bx=bx, by=by, N=N['sls'], p=N['sls'] / ar, edge=edge, pe=pe, ecc=ecc, As=max(As, asmin), prov=A1[FBAR[0]] / FBAR[1], v=max(v1 / vc, vp / (2 * vc)), settle=N['sls'] / ar / KS * 1000, u=max(N['sls'] / ar / rd, edge / (1.2 * rd), pe / (C['soil_uls'] * rd), ecc * 3, max(As, asmin) / (A1[FBAR[0]] / FBAR[1]), v1 / vc, vp / (2 * vc)))
    return out
FD = pads()


def global_checks():
    w = lambda c, i: abs(sum(R3[c]['F']['c' + n][i] for n in WALLS if WD[n]['vert'] == (i == 1))) / VB; ntot = sum(v['p'] * v['bx'] * v['by'] for v in FD.values()); dx, dy = (max(abs(R3[a]['u']['T' + n][i]) + abs(R3[b]['u']['T' + n][i]) for n in EL) for a, b, i in (('X', 'TX', 0), ('Y', 'TY', 1))); h = ZT - ZG
    gx, gy = (max(abs(R3[a]['u']['G' + n][i]) for n in EL) for a, i in (('X', 0), ('Y', 1))); dr = max(dx, dy) * SE['q'] * SE['drift_nu'] / h; T = 2 * math.pi * math.sqrt(MASS['W'] / 9.81 / (VB / max(abs(R3['X']['u']['T' + n][0]) for n in EL)))
    return dict(share=(w('X', 2), w('Y', 1)), d=(dx * 1e3, dy * 1e3), drift=dr, lim=SE['drift'], T=T, slide=sum(R for R in [ntot * .9]) * math.tan(math.radians(25)) / (SE['overstrength'] * VB), theta=MASS['W'] * 1.3 * max(dx, dy) * SE['q'] / (VB * h))
GL = global_checks()

if __name__ == '__main__':
    r = lambda v: round(float(v), 2); print('маса', {k: r(v) for k, v in MASS.items()}, 'V', r(VB)); print({k: (tuple(map(r, v)) if isinstance(v, tuple) else r(v)) for k, v in GL.items()})
    for t, D in (('ГРЕДИ', TB), ('РАНДБАЛКИ', RB)):
        print(t)
        for k, v in D.items(): print(k, 'горе', v['top'], 'долу', v['bot'], 'доп', [(e['name'], e['bars'], e['left'], e['right']) for e in v['extra']], 'u', r(v['u']), 'hog/sag', [(round(x['hog']), round(x['sag'])) for x in v['rows']], 'V', [(round(x['V']), x['ds']) for x in v['rows']])
    for n, f in FIELD.items(): print(n, [r(v) for v in f['m']], f['bars'], r(f['u']))
    for g in TOP: print('горе', g['dir'], [r(g[k]) for k in 'cab'], g['reach'], BARS[g['i']], r(g['m']), r(g['u']))
    print('ПЛОЧА', {k: r(v) for k, v in SLABU.items()}, 'неармирано', r(BARE), 'от', r(PLAIN), OVER, {k: (r(v) if not isinstance(v, tuple) else tuple(map(r, v))) for k, v in DEFL.items()})
    for n, v in WD.items(): print(n, 'u', r(v['u']), 'V', r(v['V']), '/', r(v['VRd']), 'M', r(v['M']), '/', r(v['MRd']), 'слаба', r(v['Mw']), '/', r(v['MRw']), 'N', tuple(map(r, v['N'])), 'slide', r(v['slide']))
    for n, v in CD.items(): print(n, v['size'], v['n'], 'u', r(v['u']), 'M', r(v['M']), 'V', r(v['V']), '/', r(v['VRd']), 'N', r(v['N']), 'lo', r(v['lo']))
    for n, v in FD.items(): print(n, *(f'{k}={r(x)}' for k, x in v.items()))
