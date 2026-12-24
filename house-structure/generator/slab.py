"""Floor slab model: walls as line supports with openings, belts and beams, roof through its posts. Metres, kN."""
import math

import numpy as np
from shapely.geometry import Point, Polygon, box

import roof
from slab_fem import E, Plate

C, PLAN, Q = roof.C, roof.PLAN, roof.C['loads']
H = C['slab']['h']; cm = lambda r: [v / 100 for v in r]
WALLS = [cm(w) for w in PLAN['walls25']]; OPEN = [(cm(o[:4]), o[4] / 100, o[5] / 100, o[6]) for o in PLAN['openings25']]
BEAMS = {k: (cm(b['axis']), cm(b['size'])) for k, b in PLAN['beams'].items()}
BEFF = 0.8


def axis(w):
    x0, y0, x1, y1 = w; t = .125
    return (x0 + t, y0 + t, x0 + t, y1 - t) if y1 - y0 > x1 - x0 else (x0 + t, y0 + t, x1 - t, y0 + t)


def stiffness(b, h):
    """T section with the slab as flange, less the slab strip the plate already carries."""
    a1, a2 = BEFF * H, b * (h - H); y = (a1 * H / 2 + a2 * (H + (h - H) / 2)) / (a1 + a2)
    I = BEFF * H ** 3 / 12 + a1 * (y - H / 2) ** 2 + b * (h - H) ** 3 / 12 + a2 * (H + (h - H) / 2 - y) ** 2
    return E * (I - BEFF * H ** 3 / 12)


def grid(must, soft, step):
    v = sorted({round(m, 4) for m in must})
    for s in soft:
        if min(abs(s - a) for a in v) > .06: v = sorted(v + [round(s, 4)])
    out = [v[0]]
    for a, b in zip(v, v[1:]): n = math.ceil((b - a) / step - 1e-6); out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return out


AXES = [axis(w) for w in WALLS]; ring = roof.EAVES.exterior.coords
mx = [p[0] for p in ring] + [v for a in AXES for v in (a[0], a[2])] + [v for b, _ in BEAMS.values() for v in (b[0], b[2])]
my = [p[1] for p in ring] + [v for a in AXES for v in (a[1], a[3])] + [v for b, _ in BEAMS.values() for v in (b[1], b[3])]
fx, fy = [c[0] / 100 for c in PLAN['free_columns']], [c[1] / 100 for c in PLAN['free_columns']]
P = Plate(grid(mx + fx, [v for o in OPEN for v in (o[0][0], o[0][2])], C['mesh']), grid(my + fy, [v for o in OPEN for v in (o[0][1], o[0][3])], C['mesh']), lambda x, y: roof.EAVES.contains(Point(x, y)), H)


def opening_at(x, y):
    return any(o[0] - .01 < x < o[2] + .01 and o[1] + .03 < y < o[3] - .03 if o[3] - o[1] > o[2] - o[0] else o[1] - .01 < y < o[3] + .01 and o[0] + .03 < x < o[2] - .03 for o, *_ in OPEN)


BELT = cm(PLAN['belt']); SUPPORT = {}
free_front = BEAMS['Г1'][0]
for n, a in enumerate(AXES):
    nodes = P.line(*a); SUPPORT[n] = [(i, j) for i, j in nodes if not opening_at(P.xs[i], P.ys[j])]; P.support(SUPPORT[n])
    if abs(a[1] - free_front[1]) > .01 or a[1] != a[3]: P.add_beam(f'П{n}', a, stiffness(*BELT))
for k, (a, s) in BEAMS.items(): P.add_beam(k, a, stiffness(*s))
P.support([(P.ix(x), P.iy(y)) for x, y in zip(fx, fy)])
P.factor()

R1 = roof.RINGS[0]; low = lambda x, y: roof.depth(Point(x, y)) < R1
ring_pts = []
for p in roof.polys(roof.inset(R1)):
    L = p.exterior.length; n = int(L / .2); ring_pts += [p.exterior.interpolate(i * L / n) for i in range(n)]
PLATE_LINE = (roof.PLATE_AREA - (roof.EAVES.area - roof.inset(R1).area)) / len(ring_pts)


def roof_load(p):
    return P.load(lambda x, y: p if low(x, y) else 0, [(q.x, q.y, p * PLATE_LINE) for q in ring_pts] + [(x, y, p * a) for (x, y, _), a in zip(roof.POSTS, roof.AREA)])


F = dict(g=P.load(lambda x, y: H * Q['gamma_concrete'] + Q['slab_finish']), a=P.load(lambda x, y: Q['attic']), r=roof_load(roof.L['g']), s=roof_load(roof.L['s']))
F['b'] = P.load(None, lines=[(a, s[0] * (s[1] - H) * 25) for a, s in BEAMS.values()] + [(a, BELT[0] * (BELT[1] - H) * 25) for a in AXES])
FAC = dict(uls=dict(g=1.35, b=1.35, r=1.35, a=1.05, s=1.5), sls=dict(g=1, b=1, r=1, a=.7, s=1), qp=dict(g=1, b=1, r=1, a=.3), seis=dict(g=1, b=1, r=1, a=.3))
S = {k: P.solve(sum(f * F[n] for n, f in v.items())) for k, v in FAC.items()}
M = {k: P.moments(s) for k, s in S.items()}
CENTRE = {e: ((P.xs[e[0]] + P.xs[e[0] + 1]) / 2, (P.ys[e[1]] + P.ys[e[1] + 1]) / 2) for e in P.els}


def wood(m, pattern=1.1):
    """Design moments (bottom x, bottom y, top x, top y); bottom raised for alternate-span loading."""
    mx, my, t = m; t = abs(t); return max(mx + t, 0) * pattern, max(my + t, 0) * pattern, max(t - mx, 0), max(t - my, 0)


DES = {e: wood(m) for e, m in M['uls'].items()}
D_EFF = H - C['slab']['cover'] - .015
FYD = C['materials']['fyd'] * 1e3; FCD = C['materials']['fck'] / 1.5 * 1e3
area = lambda m, d, b=1: b * d * FCD / FYD * (1 - math.sqrt(max(1 - 2 * m / (b * d * d * FCD), 0))) * 1e6   # mm2
ASMIN = max(.26 * C['materials']['fctm'] / 500, .0013) * 1000 * D_EFF * 1000


def beam_design(name):
    """Largest sagging and hogging moment and shear of the T section: beam element plus the slab strip over its width."""
    h = (BEAMS.get(name) or (None, BELT))[1][1]; F_ = P.beam_forces(S['uls'], name); horiz = name in BEAMS and BEAMS[name][0][1] == BEAMS[name][0][3] or name.startswith('П') and AXES[int(name[1:])][1] == AXES[int(name[1:])][3]
    out = []
    for (i, j), m, v in F_:
        el = [e for e in ((i - 1, j - 1), (i, j - 1), (i - 1, j), (i, j)) if e in M['uls']]; ms = np.mean([M['uls'][e][0 if horiz else 1] for e in el]) * BEFF
        out.append((P.xs[i], P.ys[j], m + ms, abs(v)))
    return dict(sag=max(o[2] for o in out), hog=-min(o[2] for o in out), V=max(o[3] for o in out), h=h, pts=out)


if __name__ == '__main__':
    import sys, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    for k, s in S.items(): print(k, 'load', round(s['f'].reshape(-1, 3)[:, 0].sum()), 'reaction', round(-s['r'].reshape(-1, 3)[:, 0].sum()))
    for i, n in enumerate(('bottom x', 'bottom y', 'top x', 'top y')):
        e = max(DES, key=lambda e: DES[e][i]); print(n, round(DES[e][i], 1), 'at', [round(v, 2) for v in CENTRE[e]], 'As', round(area(DES[e][i], D_EFF)))
    print('Asmin', round(ASMIN)); w = S['qp']['u'][0::3]; ws = S['sls']['u'][0::3]; k = int(np.argmax(w)); print('w elastic qp mm', w.max() * 1e3, 'at', P.xs[k // len(P.ys)], P.ys[k % len(P.ys)], 'sls', ws.max() * 1e3, 'uplift', w.min() * 1e3)
    for n in P.beams: b = beam_design(n); print(n, {k: round(v, 1) for k, v in b.items() if k != 'pts'}, 'As', round(area(b['sag'], b['h'] - .05, .25)), round(area(max(b['hog'], 0), b['h'] - .05, .25)))
    f, ax = plt.subplots(2, 3, figsize=(20, 17)); X, Y = np.meshgrid(P.xs, P.ys, indexing='ij')
    for a, i, t in zip(ax.flat, range(6), ('bottom x', 'bottom y', 'top x', 'top y', 'w qp', 'w sls')):
        Z = np.full((len(P.xs) - 1, len(P.ys) - 1), np.nan)
        if i < 4:
            for e, d in DES.items(): Z[e] = d[i]
        else:
            u = (S['qp'] if i == 4 else S['sls'])['u'][0::3].reshape(len(P.xs), len(P.ys)) * 1e3
            for e in P.els: Z[e] = u[e]
        c = a.pcolormesh(X, Y, Z, cmap='turbo'); f.colorbar(c, ax=a); a.set_title(t); a.set_aspect('equal')
        for w_ in WALLS: a.add_patch(plt.Rectangle((w_[0], w_[1]), w_[2] - w_[0], w_[3] - w_[1], fill=False, ec='k', lw=.6))
    f.tight_layout(); f.savefig(sys.argv[1], dpi=55)
