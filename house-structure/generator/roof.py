"""Hip roof over the eaves outline: skeleton lines, purlin rings, posts, rafters, timber checks. Metres."""
import math
from pathlib import Path

import yaml
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge, unary_union

HERE = Path(__file__).parent
C = yaml.safe_load((HERE / 'config.yaml').read_text()); PLAN = yaml.safe_load((HERE / 'plan.yaml').read_text())
R, Q = C['roof'], C['loads']
EAVES = Polygon([(x / 100, y / 100) for x, y in PLAN['eaves']])
TOP = C['levels']['slab_top']; COS = 1 / math.hypot(1, R['slope'])
inset = lambda d: EAVES.buffer(-d, join_style='mitre', mitre_limit=10) if d else EAVES
polys = lambda g: [p for p in getattr(g, 'geoms', [g]) if not p.is_empty and p.geom_type == 'Polygon']


def verts(poly):
    c = list(poly.simplify(1e-6).exterior.coords)[:-1]
    if not Polygon(c).exterior.is_ccw: c.reverse()
    out = []
    for i, p in enumerate(c):
        a, b = c[i - 1], c[(i + 1) % len(c)]; cross = (p[0] - a[0]) * (b[1] - p[1]) - (p[1] - a[1]) * (b[0] - p[0])
        if abs(cross) > 1e-9: out.append((round(p[0], 4), round(p[1], 4), cross > 0))
    return out


def skeleton(step=.025):
    """Hips and valleys follow the corners of the shrinking outline; a ridge is what vanishes between two steps."""
    hips, valleys, ridges, d = [], [], [], 0.0
    while True:
        P, N = polys(inset(d)), polys(inset(d + step))
        if not P: break
        nxt = [v for p in N for v in verts(p)]
        for p in P:
            for x, y, convex in verts(p):
                t = [v for v in nxt if v[2] == convex and abs(abs(v[0] - x) - step) < 1e-6 and abs(abs(v[1] - y) - step) < 1e-6 and p.buffer(1e-6).contains(LineString([(x, y), v[:2]]))]
                if t: (hips if convex else valleys).append(LineString([(x, y), t[0][:2]]))
        grown = unary_union([q.buffer(step, join_style='mitre', mitre_limit=10) for q in N]) if N else Polygon()
        for p in P:
            for q in polys(p.difference(grown.buffer(1e-7, join_style='mitre'))):
                x0, y0, x1, y1 = q.bounds
                if min(x1 - x0, y1 - y0) < 2 * step - 1e-4 or max(x1 - x0, y1 - y0) < .1: continue
                ln = [(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)] if x1 - x0 > y1 - y0 else [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)]
                ridges.append((LineString(ln), round(d + step, 4)))
        d = round(d + step, 6)
    join = lambda s: [g for g in getattr(linemerge(s), 'geoms', [linemerge(s)]) if g.length > .1] if s else []
    return join(hips), join(valleys), ridges


def loads():
    """Vertical load per square metre of plan: characteristic dead, snow, wind uplift."""
    z = C['levels']['ridge']; z0 = Q['terrain_z0']; ln = math.log(z / z0); qp = (1 + 7 / ln) * (.19 * ln) ** 2 * Q['wind_qb']
    return dict(g=Q['roof_dead'] / COS, s=Q['snow_mu'] * Q['sk'], qp=qp, z=z)


L = loads(); L['d'] = 1.35 * L['g'] + 1.5 * L['s']; L['k'] = L['g'] + L['s']
HIPS, VALLEYS, RIDGES = skeleton()
RISE = max(d for _, d in RIDGES)
RINGS = [d for d in R['rings']]


EDGES = [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for a, b in zip(EAVES.exterior.coords, EAVES.exterior.coords[1:])]


def depth(pt):
    """Distance from the eaves measured square to the edges (largest square that fits)."""
    return min(max(x0 - pt.x, pt.x - x1, y0 - pt.y, pt.y - y1, 0) for x0, y0, x1, y1 in EDGES)


def posts():
    """Posts under every purlin line: corners first, then no wider than post_step. (x, y, d, tributary area)."""
    out = []; lines = []
    for d in RINGS[1:]:
        for p in polys(inset(d)): c = verts(p); lines += [(LineString([c[i][:2], c[(i + 1) % len(c)][:2]]), d) for i in range(len(c))]
    lines += RIDGES
    for g, d in lines:
        n = max(1, math.ceil(g.length / R['post_step'] - 1e-6))
        for i in range(n + 1):
            p = g.interpolate(i / n, normalized=True)
            if all(math.hypot(p.x - q[0], p.y - q[1]) > .6 for q in out): out.append((round(p.x, 3), round(p.y, 3), d))
    return out, lines


POSTS, PURLINS = posts()


def shares(res=.1):
    """Roof area carried by each post and, for the lowest band, by the wall plate; a cell goes to the nearer support line."""
    import numpy as np
    x0, y0, x1, y1 = EAVES.bounds; area = [0.0] * len(POSTS); plate = 0.0; P = np.array([(p[0], p[1], p[2]) for p in POSTS])
    for i in range(int(round((x1 - x0) / res))):
        for j in range(int(round((y1 - y0) / res))):
            pt = Point(x0 + (i + .5) * res, y0 + (j + .5) * res)
            if not EAVES.contains(pt): continue
            d = depth(pt)
            if d < (RINGS[0] + RINGS[1]) / 2: plate += res * res; continue
            near = np.hypot(P[:, 0] - pt.x, P[:, 1] - pt.y) + 1.0 * abs(P[:, 2] - d); area[int(near.argmin())] += res * res
    return area, plate


def timber():
    """C24, service class 2, snow governs (kmod 0.9)."""
    fm, fv, E, k = 24 * .9 / 1.3, 4 * .67 * .9 / 1.3, 11e6, .8; out = {}
    def member(name, b, h, q, qk, l, n=1):
        M = q * l * l / 8; W = b * h * h / 6; s = M / W / 1000; t = 1.5 * q * l / 2 / (b * h) / 1000; w = 5 * qk * (1 + .6 * .5) * l ** 4 / (384 * E * b * h ** 3 / 12) * 1000
        out[name] = dict(q=q, l=l, M=M, sigma=s, fm=fm, tau=t, fv=fv, w=w, wlim=l * 1000 / 200, u=max(s / fm, t / fv, w / (l * 5)))
    gaps = [b - a for a, b in zip([*RINGS], [*RINGS[1:], RISE])]; l = max(gaps); step = R['rafter_step']
    member('ребро', *R['rafter'], L['d'] * step, L['k'] * step, l)
    trib = max((a + b) / 2 for a, b in zip(gaps, gaps[1:])); member('столица', *R['purlin'], L['d'] * trib, L['k'] * trib, R['post_step'])
    lh = l * math.sqrt(2); qh = L['d'] * l / 2 * 2 ** .5 / 2; member('маия', *R['hip'], qh * 1.0, qh * L['k'] / L['d'], lh)
    N = max(A for A in AREA) * L['d']; h = max(R['slope'] * d for _, _, d in POSTS); b = R['post'][0]; lam = h / (b / 12 ** .5); lr = lam / math.pi * math.sqrt(21 / 7400); kk = .5 * (1 + .2 * (lr - .3) + lr * lr); kc = min(1, 1 / (kk + math.sqrt(max(kk * kk - lr * lr, 0))))
    s = N / b ** 2 / 1000; out['стойка'] = dict(N=N, l=h, sigma=s, kc=kc, fm=21 * .9 / 1.3, u=s / (kc * 21 * .9 / 1.3)); c90 = N / (b * R['purlin'][0]) / 1000
    out['смачкване'] = dict(sigma=c90, fm=1.5 * 2.5 * .9 / 1.3, u=c90 / (1.5 * 2.5 * .9 / 1.3))
    return out


AREA, PLATE_AREA = shares()
TIMBER = timber()


def uplift():
    """Net design suction on the edge zone and the strap force per rafter at the wall plate."""
    net = 1.5 * L['qp'] * (1.2 + .2) - .9 * L['g']; return dict(net=net, per_rafter=max(net, 0) * R['rafter_step'] * (RINGS[0] + RINGS[1]) / 2, per_m=max(net, 0) * (RINGS[0] + RINGS[1]) / 2)


def rafters():
    """Rafter lines in plan, square to every eaves edge, from the eaves to the first ridge, hip or valley."""
    c = verts(EAVES); out = []
    stop = unary_union([*HIPS, *VALLEYS, *[g for g, _ in RIDGES]])
    for i in range(len(c)):
        a, b = c[i], c[(i + 1) % len(c)]; l = math.dist(a[:2], b[:2]); u = ((b[0] - a[0]) / l, (b[1] - a[1]) / l); n = (-u[1], u[0]); k = max(1, math.ceil(l / R['rafter_step'])); 
        lo = -0 if a[2] else -RISE; hi = l if b[2] else l + RISE
        j = math.ceil(lo / (l / k))
        while j * l / k <= hi + 1e-9:
            t = j * l / k; p = (a[0] + u[0] * t, a[1] + u[1] * t); j += 1
            ray = LineString([(p[0] + n[0] * 1e-3, p[1] + n[1] * 1e-3), (p[0] + n[0] * (RISE + .01), p[1] + n[1] * (RISE + .01))]); 
            seg = face_part(ray, p, n)
            if seg and seg.length > .15: out.append(seg)
    return out


def face_part(ray, p, n, m=40):
    """Part of a line where its own eaves edge is the one that sets the roof height."""
    s = []; L_ = ray.length
    for i in range(m * 2):
        t = L_ * (i + .5) / (m * 2); q = Point(p[0] + n[0] * t, p[1] + n[1] * t)
        if EAVES.contains(q) and abs(depth(q) - t) < 5e-3: s.append(t)
    if not s: return None
    e = L_ / (m * 4); return LineString([(p[0] + n[0] * (s[0] - e), p[1] + n[1] * (s[0] - e)), (p[0] + n[0] * (s[-1] + e), p[1] + n[1] * (s[-1] + e))])


RAFTERS = rafters()

if __name__ == '__main__':
    print('loads', L); print('hips', [[tuple(round(v, 2) for v in p) for p in (g.coords[0], g.coords[-1])] for g in HIPS]); print('valleys', [[tuple(round(v, 2) for v in p) for p in (g.coords[0], g.coords[-1])] for g in VALLEYS])
    print('ridges', [([tuple(round(v, 2) for v in p) for p in g.coords], d) for g, d in RIDGES]); print('rise', RISE, 'ridge level', TOP + RISE * R['slope'])
    print('area plan', EAVES.area, 'slope', EAVES.area / COS, 'posts', len(POSTS), 'max share', max(AREA), 'sum', sum(AREA) + PLATE_AREA, 'plate', PLATE_AREA)
    for k, v in TIMBER.items(): print(k, {a: round(b, 2) for a, b in v.items()})
    print('uplift', uplift(), 'rafters', len(RAFTERS), sum(g.length for g in RAFTERS))
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, sys
    f, a = plt.subplots(figsize=(9, 11)); a.plot(*EAVES.exterior.xy, 'k')
    for g in RAFTERS: a.plot(*g.xy, color='.75', lw=.6)
    for g in HIPS: a.plot(*g.xy, 'r')
    for g in VALLEYS: a.plot(*g.xy, 'b')
    for g, _ in RIDGES: a.plot(*g.xy, 'g', lw=3)
    for g, _ in PURLINS: a.plot(*g.xy, 'm--', lw=.8)
    for p in POSTS: a.plot(p[0], p[1], 'ks', ms=3)
    a.set_aspect('equal'); f.savefig(sys.argv[1], dpi=70)
