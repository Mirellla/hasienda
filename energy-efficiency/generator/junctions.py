"""Linear thermal bridges by 2D steady heat flow (EN ISO 10211), external dimensions. Each section is a list of rectangles."""
import functools

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

import envelope as e

RS = {'in': .13, 'out': .04, 'up': .10, 'down': .17, 'attic': .10, 'garage': .13}


def grid(cuts, fine, grow=1.35):
    """Coordinates through every cut, fine next to the cuts and growing away from them."""
    cuts = sorted({round(c, 5) for c in cuts}); out = [cuts[0]]
    for a, b in zip(cuts, cuts[1:]):
        half, s, x = [], fine, 0
        while x + s < (b - a) / 2: x += s; half.append(x); s *= grow
        for p in [a + h for h in half] + [b - h for h in half[::-1]]:
            if p - out[-1] > 1e-3 and b - p > 1e-3: out.append(p)
        out.append(b)
    return np.array(out)


def solve(x_cuts, y_cuts, solids, airs, fine=.01):
    """solids: (x0, y0, x1, y1, material), later ones win. airs: (x0, y0, x1, y1, temperature, name of surface resistance)."""
    xs = grid([*x_cuts, *[v for s in solids + airs for v in (s[0], s[2]) if x_cuts[0] <= v <= x_cuts[-1]]], fine)
    ys = grid([*y_cuts, *[v for s in solids + airs for v in (s[1], s[3]) if y_cuts[0] <= v <= y_cuts[-1]]], fine)
    dx, dy = np.diff(xs), np.diff(ys); cx, cy = (xs[1:] + xs[:-1]) / 2, (ys[1:] + ys[:-1]) / 2; n, m = len(cx), len(cy)
    k = np.full((n, m), np.nan); air = np.full((n, m), -1)
    at = lambda r: np.ix_((cx > r[0]) & (cx < r[2]), (cy > r[1]) & (cy < r[3]))
    for i, a in enumerate(airs): air[at(a)] = i
    for s in solids: k[at(s)] = e.lam(s[4]); air[at(s)] = -1
    assert not np.isnan(k[air < 0]).any(), 'hole in the section'
    idx = np.full((n, m), -1); idx[air < 0] = np.arange((air < 0).sum()); N = (air < 0).sum()
    I, J, V, rhs = [], [], [], np.zeros(N); links = []
    def link(p, q, wide, dp, dq):
        a, b = idx[p], idx[q]
        if a < 0 and b < 0: return
        if a >= 0 and b >= 0:
            g = wide / (dp / 2 / k[p] + dq / 2 / k[q]); I.extend((a, b, a, b)); J.extend((a, b, b, a)); V.extend((g, g, -g, -g)); return
        if a < 0: p, q, a, dp = q, p, b, dq
        z = airs[air[q]]; g = wide / (dp / 2 / k[p] + RS[z[5]]); I.append(a); J.append(a); V.append(g); rhs[a] += g * z[4]; links.append((a, g, z, dp / 2 / k[p]))
    for i in range(n):
        for j in range(m):
            if i + 1 < n: link((i, j), (i + 1, j), dy[j], dx[i], dx[i + 1])
            if j + 1 < m: link((i, j), (i, j + 1), dx[i], dy[j], dy[j + 1])
    t = spsolve(coo_matrix((V, (I, J)), shape=(N, N)).tocsr(), rhs)
    warm = [(g * (z[4] - t[a]), z[4] - (z[4] - t[a]) * RS[z[5]] / (RS[z[5]] + r)) for a, g, z, r in links if z[4] == 1]
    cold = sum(g * (t[a] - z[4]) for a, g, z, r in links if z[4] == 0); flow = sum(w[0] for w in warm)
    assert abs(flow - cold) < 1e-6 * max(1, flow)
    return flow, min(w[1] for w in warm)


layer = lambda name: [(m, d) for m, d in e.EL[name]['layers']]
T, TW, TF, TC, R = .25, layer('wall')[2][1], layer('floor')[1][1], layer('ceiling')[2][1], .007
P = .02
U = {k: e.u_value(k) - e.EL[k]['fixings'] for k in e.EL}
OUTER = TW + R                                          # from the masonry face outwards; x = 0 is the masonry face, inside is negative


def eaves():
    """External wall, belt, slab and the attic insulation thinning under the rafters."""
    w, h = 1.6, 1.4; y0 = -h                            # y = 0 is the slab top
    s = [(-w, -.20, 0, 0, 'concrete'), (-T, -.40, 0, 0, 'concrete'), (-T, y0, 0, -.40, 'brick'), (-T - P, y0, -T, -.20 - .015, 'plaster_in'), (-w, -.215, -T, -.20, 'plaster_in'), (0, y0, TW, .06, 'eps_wall'), (TW, y0, OUTER, .06, 'render')]
    a = [(-w, y0, -T - P, -.215, 1, 'in'), (OUTER, y0, OUTER + .3, .5, 0, 'out'), (-w, 0, OUTER, .5, 0, 'attic')]
    for i in range(16):
        x = -i * .05; t = min(TC, .17 + .33 * max(0, i * .05 - .13)) if i * .05 > .13 else .127
        s.append((x - .05, 0, x, round(t, 3), 'wool_attic'))
    s += [(-w, 0, -.80, TC, 'wool_attic'), (-.19, 0, -.07, .08, 'timber')]
    f, t = solve([-w, OUTER + .3], [y0, .5], s, a)
    return f - U['wall'] * (h - .40) - U['wall_concrete'] * .40 - U['ceiling'] * (w + OUTER), t


def window(core='concrete'):
    """Jamb in plan: the frame stands at the outer face of the masonry, the insulation covers it by 4 cm."""
    w, f = 1.0, .115; s = [(-T, 0, 0, w, core), (-T - P, 0, -T, w, 'plaster_in'), (-T, -.01, -.08, 0, 'plaster_in'), (0, -.04, TW, w, 'eps_wall'), (TW, -.04, OUTER, w, 'render'), (-.08, -f, 0, 0, 'frame')]
    a = [(-1, -f, -T - P, w, 1, 'in'), (-T - P, -f, -.08, 0, 1, 'in'), (0, -f, 1, -.04, 0, 'out'), (OUTER, -.04, 1, w, 0, 'out')]
    fl, t = solve([-T - P - .2, OUTER + .2], [-f, w], s, a)
    uw = U['wall_concrete'] if core == 'concrete' else U['wall']
    return fl - uw * w - 1 / (.13 + .08 / e.lam('frame') + .04) * f, t


def corner(convex=True):
    """Plan of a wall corner with a 25/25 column."""
    L = 1.2; q = lambda x0, y0, x1, y1, m: (x0, y0, x1, y1, m)
    if convex:                                          # inside is x < 0, y < 0 of the masonry faces
        s = [q(-L, -T, 0, 0, 'brick'), q(-T, -L, 0, 0, 'brick'), q(-T, -T, 0, 0, 'concrete'), q(-L, -T - P, -T, -T, 'plaster_in'), q(-T - P, -L, -T, -T, 'plaster_in'), q(-L, 0, TW, TW, 'eps_wall'), q(0, -L, TW, TW, 'eps_wall'), q(-L, TW, OUTER, OUTER, 'render'), q(TW, -L, OUTER, OUTER, 'render')]
        a = [(-L, -L, -T - P, -T - P, 1, 'in'), (-L, OUTER, OUTER + .2, OUTER + .2, 0, 'out'), (OUTER, -L, OUTER + .2, OUTER + .2, 0, 'out')]
        f, t = solve([-L, OUTER + .2], [-L, OUTER + .2], s, a); return f - 2 * U['wall'] * (L + OUTER), t
    s = [q(-T - P, 0 - T - P, L, 0, 'plaster_in'), q(-T - P, -T - P, 0, L, 'plaster_in'), q(-T, -T, L, 0, 'brick'), q(-T, -T, 0, L, 'brick'), q(-T, -T, 0, 0, 'concrete'), q(0, 0, L, OUTER, 'render'), q(0, 0, OUTER, L, 'render'), q(0, 0, L, TW, 'eps_wall'), q(0, 0, TW, L, 'eps_wall')]
    a = [(-1, -1, L, -T - P, 1, 'in'), (-1, -1, -T - P, L, 1, 'in'), (OUTER, OUTER, L, L, 0, 'out')]
    f, t = solve([-T - P - .2, L], [-T - P - .2, L], s, a); return f - 2 * U['wall'] * (L - OUTER), t


def plinth(garage=False):
    """Wall, foundation wall, floor and ground; the floor term is EN ISO 13370 for the same slab."""
    top = TF + layer('floor')[0][1]; b = e.B; w, h = b / 2, 1.2; far, deep = 2.5 * b, 2.5 * b; z = lambda v: v - .44        # y = 0 is the top of the foundation wall, +0.44
    ter = z(0.26 if garage else 0)
    ins, ot, m2 = ('wool_garage', layer('wall_garage')[2][1], 'garage') if garage else ('eps_wall', TW, 'out'); xps = .08
    s = [(-w, -deep, far, z(0), 'ground'), (0, z(0), far, ter, 'ground')] if garage else [(-w, -deep, far, ter, 'ground')]
    s += [(-w, -.30, -T, -.12, 'ground'), (-w, z(-.2), 0, -.12, 'ground'), (-T, z(-.60), 0, 0, 'concrete'), (-.425, z(-1), .175, z(-.60), 'concrete'), (-T, 0, 0, h, 'brick'), (-T - P, top, -T, h, 'plaster_in'),
          (-w, -.12, -T, 0, 'concrete'), (-w, 0, -T, TF, 'eps_floor'), (-w, TF, -T - .01, top, 'screed'), (-T - .01, TF, -T, top, 'eps_floor')]
    s += [(0, 0, ot, h, ins), (ot, 0, ot + R, h, 'render')]
    if garage: s += [(0, ter, .08, 0, 'wool_garage'), (.08, ter - .15, far, ter, 'concrete')]
    else: s += [(0, z(-.60), xps, 0, 'xps')]
    a = [(-w, top, -T - P, h, 1, 'down'), (0, ter, far, h, 0, m2)]
    f, t = solve([-w, far], [-deep, h], s, a, .02)
    u = U['wall_garage' if garage else 'wall'] * h
    return f - u - e.ground_u() * (w + (R + ot if not garage else 0)), t


def garage_ceiling():
    """Slab running from the house over the garage; both sides carry the attic insulation, the garage side for one metre."""
    w, h = 1.4, 1.4; ot = layer('wall_garage')[2][1]
    s = [(-w, -.20, w, 0, 'concrete'), (-T, -.40, 0, 0, 'concrete'), (-T, -h, 0, -.40, 'brick'), (-T - P, -h, -T, -.215, 'plaster_in'), (-w, -.215, -T, -.20, 'plaster_in'), (0, -h, ot, -.20, 'wool_garage'), (ot, -h, ot + R, -.20, 'render'), (-w, 0, 1.0, TC, 'wool_attic')]
    a = [(-w, -h, -T - P, -.215, 1, 'in'), (ot + R, -h, w, -.20, 0, 'garage'), (-w, 0, w, .6, 0, 'attic')]
    f, t = solve([-w, w], [-h, .6], s, a); uc = 1 / (1 / U['wall_garage'] - T / e.lam('brick') + T / e.lam('concrete'))
    return f - U['wall_garage'] * (h - .40) - uc * .40 - U['ceiling'] * (w - T / 2), t


def terrace():
    """Slab running out over the terrace or the entrance: 8 cm wool below it and the attic insulation above it for one metre."""
    w, h, g = 1.6, 1.4, 1.35
    s = [(-w, -.20, g, 0, 'concrete'), (-T, -.40, 0, 0, 'concrete'), (-T, -h, 0, -.40, 'brick'), (-T - P, -h, -T, -.215, 'plaster_in'), (-w, -.215, -T, -.20, 'plaster_in'), (0, -h, TW, -.20, 'eps_wall'), (TW, -h, OUTER, -.20, 'render'), (OUTER, -.28, 1.0, -.20, 'wool_garage'), (-w, 0, 1.0, TC, 'wool_attic')]
    a = [(-w, -h, -T - P, -.215, 1, 'in'), (OUTER, -h, g + .3, .6, 0, 'out'), (-w, 0, g + .3, .6, 0, 'attic')]
    f, t = solve([-w, g + .3], [-h, .6], s, a); return f - U['wall'] * (h - .40) - U['wall_concrete'] * .40 - U['ceiling'] * (w + OUTER), t


@functools.lru_cache
def table():
    """name: (psi, length, lowest inside surface factor fRsi, adjacent to the garage)"""
    jamb = sum(2 * (v['w'] + v['h']) for v in e.WINDOWS) + e.ENTRANCE['w'] + 2 * e.ENTRANCE['h']
    out_slab = 5.25 + 1.50 + 3.05; ext = sum(l.length for _, l in e.FACADES)
    rows = {'Стреха: стена, пояс и таван': (*eaves(), ext - out_slab), 'Плоча над терасата и входа': (*terrace(), out_slab), 'Прозорци и врати по контура': (*window(), jamb),
            'Цокъл: стена, основа и под': (*plinth(), ext), 'Външни ъгли': (*corner(True), e.CORNERS['convex'] * e.HEIGHT), 'Вътрешни ъгли на чупките': (*corner(False), e.CORNERS['concave'] * e.HEIGHT),
            'Таван до гаража': (*garage_ceiling(), e.SHARED_LENGTH), 'Под до гаража': (*plinth(True), e.SHARED_LENGTH)}
    return {k: dict(psi=v[0], f=v[1], length=v[2]) for k, v in rows.items()}


if __name__ == '__main__':
    for k, v in table().items(): print(f"{k:34s} psi {v['psi']:7.3f}  l {v['length']:6.1f}  H {v['psi'] * v['length']:6.2f}  fRsi {v['f']:.3f}")
