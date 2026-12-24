"""Fence layout, structural checks and quantities. Everything downstream reads this module."""
import math
from collections import Counter, defaultdict
from pathlib import Path

import yaml

C = yaml.safe_load((Path(__file__).parent / 'config.yaml').read_text())
W, F, Q, S = C['wall'], C['foundation'], C['loads'], C['steel']
T, H, AXIS, PIL = W['thickness'], W['height'], W['axis'], W['pillar']
FH, BH = F['height'], F['beam_height']
DEPTH = FH + BH
SIDES = ['south', 'east', 'north', 'west']
SIDE_BG = {'south': 'юг', 'east': 'изток', 'north': 'север', 'west': 'запад'}
TWIN = T + W['joint_gap']
MASS = {6: .222, 8: .395, 10: .617, 12: .888, 14: 1.21}


# ---------------------------------------------------------------- layout
def inset_corners():
    """Column axis corners, half a wall inside the boundary."""
    P, out = C['plot'], []
    lines = []
    for i in range(4):
        (x0, y0), (x1, y1) = P[i], P[(i + 1) % 4]
        L = math.hypot(x1 - x0, y1 - y0); u = ((x1 - x0) / L, (y1 - y0) / L); n = (-u[1], u[0])
        lines.append(((x0 + n[0] * T / 2, y0 + n[1] * T / 2), u))
    for i in range(4):
        (p, u), (q, v) = lines[i - 1], lines[i]
        d = u[0] * v[1] - u[1] * v[0]; t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / d
        out.append((p[0] + u[0] * t, p[1] + u[1] * t))
    return out


CORNERS = inset_corners()


def bays(length, joints):
    """Full bays from the start; the remainder is shared by as many last bays as keeps each at 1.8 m or more."""
    usable = length - joints * TWIN; n = int(usable / AXIS + 1e-9); rest = usable - n * AXIS
    if rest < 1e-6: return [AXIS] * n
    k = next(k for k in range(1, n) if ((k - 1) * AXIS + rest) / k >= 1.75)
    return [AXIS] * (n - k + 1) + [((k - 1) * AXIS + rest) / k] * k


def chain(length, joint_after):
    """Positions along a run: (s, kind) with kind column or joint; a joint is a pair of columns."""
    b = bays(length, len(joint_after)); s, out = 0.0, [(0.0, 'end')]
    for i, w in enumerate(b, 1):
        s += w
        if i in joint_after: out.append((s + TWIN / 2, 'joint')); s += TWIN
        else: out.append((s, 'end' if i == len(b) else 'column'))
    return out, b


def joint_plan(length):
    n = len(bays(length, 0))
    if n < 12: return []
    inner = n - 10; k = math.ceil(inner / 10); cuts = [5 + round(inner * j / k) for j in range(k + 1)]
    return cuts


def zone(d, free):
    a, b, c = (3.4, 2.1, 1.7) if free else (2.1, 1.8, 1.4)
    return a if d < .3 * H else b if d < 2 * H else c if d < 4 * H else 1.2


def build():
    """Every support of the fence with its position, type, tributary length and wind coefficient."""
    supports, runs = [], []
    for i, side in enumerate(SIDES):
        a, b = CORNERS[i], CORNERS[(i + 1) % 4]; L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        if side == 'south':
            g = [x - T / 2 for x in C['gate_pillars']]
            west, bw = chain(g[0], []); east, be = chain(L - g[3], [5])
            pts = west[:-1] + [(x, 'pillar') for x in g] + [(L - s, k) for s, k in reversed(east[:-1])]
            runs += [(side, bw), (side, be[::-1])]
            ends = [(0, False), (g[0] + PIL / 2, True), (g[3] - PIL / 2, True), (L, False)]
        else:
            pts, bb = chain(L, joint_plan(L)); runs.append((side, bb)); ends = [(0, False), (L, False)]
        for j, (s, k) in enumerate(pts[:-1]):
            kind = 'corner' if j == 0 else k
            supports.append(dict(side=side, s=s, kind=kind, u=u, n=(-u[1], u[0]), xy=(a[0] + u[0] * s, a[1] + u[1] * s),
                                 left=None if j == 0 else s - pts[j - 1][0], right=pts[j + 1][0] - s, L=L, ends=ends))
    for j, p in enumerate(supports):
        if p['kind'] == 'corner': prev = supports[j - 1]; p['left'] = prev['right']; p['prev_L'] = prev['L']
        p['id'] = j + 1
    for p in supports: load(p)
    return supports, runs


# ---------------------------------------------------------------- actions
def wind_pressure():
    z = max(H, Q['terrain_zmin']); lnz = math.log(z / Q['terrain_z0']); cr = .19 * lnz
    return dict(cr=cr, iv=1 / lnz, ce=(1 + 7 / lnz) * cr ** 2, qp=(1 + 7 / lnz) * cr ** 2 * Q['wind_qb'])


QP = wind_pressure()['qp']


def coef_length(p):
    """Integral of cp along the tributary length."""
    lo, hi = p['s'] - (p['left'] or 0) / 2, p['s'] + p['right'] / 2
    if p['kind'] == 'corner': lo = p['s']
    if p['kind'] == 'pillar':   # gate open: the wall side only, up to the free face
        lo, hi = (lo, p['s'] + PIL / 2) if p['pillar'] in (0, 2) else (p['s'] - PIL / 2, hi)
    n = 400; ds = (hi - lo) / n; tot = 0
    for i in range(n):
        x = lo + (i + .5) * ds; tot += max(zone(abs(x - e), fr) for e, fr in p['ends'] if in_run(p, x, e)) * ds
    return tot


def in_run(p, x, e):
    if p['side'] != 'south': return True
    g = [e_ for e_, fr in p['ends'] if fr]
    if x <= g[0]: return e <= g[0]
    if x >= g[1]: return e >= g[1]
    return e in g


def weights(p, size, finishes):
    """(weight, distance from the outer edge, height above the footing base) of every part."""
    B, L = size; tl = ((p['left'] or 0) + p['right']) / 2; gc, gb = Q['gamma_concrete'], Q['gamma_block']
    openings = 0
    if p['kind'] == 'pillar':
        k = p['pillar']; openings = {0: C['gate_opening'] / 2, 1: C['gate_opening'] / 2, 2: C['door_opening'] / 2, 3: C['door_opening'] / 2}[k]
    own = PIL if p['kind'] == 'pillar' else (2 * T if p['kind'] == 'joint' else T)
    wall = max(tl - own - openings, 0); h0 = DEPTH
    parts = [(wall * T * W['masonry_height'] * gb, T / 2, h0 + W['masonry_height'] / 2), (wall * T * W['belt_height'] * gc, T / 2, h0 + 1.8),
             (wall * .3 * .06 * 22, .15, h0 + 1.96), (tl * T * BH * gc, T / 2, FH + BH / 2), (B * L * FH * gc, B / 2, FH / 2),
             (BH * Q['gamma_soil'] * (B - T) * L, (B + T) / 2, FH + BH / 2)]
    parts.append((PIL ** 2 * W['pillar_height'] * gc, PIL / 2, h0 + 1.06) if p['kind'] == 'pillar' else (own * T * 1.92 * gc, T / 2, h0 + .96))
    if finishes: parts.append(((wall + own) * H * Q['finishes'], T / 2, h0 + 1))
    return parts


def load(p):
    if p['kind'] == 'pillar': p['pillar'] = [round(x, 3) for x in C['gate_pillars']].index(round(p['s'] + T / 2, 3))
    h = H + (.2 if p['kind'] == 'pillar' else 0)
    p['cl'] = coef_length(p)
    if p['kind'] == 'pillar': p['cl'] = max(p['cl'], 1.2 * ((p['left'] or 0) + p['right']) / 2)
    p['F'] = QP * p['cl'] * h; p['arm'] = h / 2
    p['type'] = {'column': 'Ф1', 'corner': 'Ф2', 'joint': 'Ф3', 'pillar': 'Ф4'}[p['kind']]; p['r'] = check(p, F['types'][p['type']])
    p['Mcol'] = 1.5 * p['F'] * (p['arm'] + BH)


def seismic_coef(ag=None): return (ag or Q['seismic_ag']) * Q['seismic_importance'] * Q['seismic_soil'] * 2.5 / Q['seismic_q']


def check(p, size):
    B, L = size; w = weights(p, size, False); N = sum(a for a, _, _ in w); Ro = sum(a * x for a, x, _ in w); Ri = sum(a * (B - x) for a, x, _ in w)
    M = p['F'] * (p['arm'] + DEPTH)
    if p['kind'] == 'corner':   # the return wall stands across the overturning direction
        w2 = weights(dict(p, left=0, right=p['right']), size, False); Ro = sum(a * x for a, x, _ in w2) + sum(a for a, _, _ in weights(p, size, False)[:4]) / 2 * B / 2; N = N
    r = dict(N=N, M=M, out=.9 * Ro / (1.5 * M), inn=.9 * Ri / (1.5 * M), slide=.9 * N * math.tan(math.radians(Q['soil_friction_deg'])) / (1.5 * p['F']))
    press = lambda m, arm_edge: N / (2 * max(arm_edge, 1e-3) * L)
    r['p_out'] = press(M, min((Ro - M) / N, B / 2)); r['p_in'] = press(M, min((Ri - M) / N, B / 2)); r['p_perm'] = press(0, min(Ro / N, B / 2))
    bm = B - T; m = 0   # footing strip bent upwards when the load tips it into the yard
    we = weights(p, size, True); k = seismic_coef(); R = sum(a * x for a, x, _ in we)
    if p['kind'] == 'corner': R = Ro
    Me = sum(a * z for a, _, z in we[:4] + we[4:5] + we[6:]); r['seis'] = R / (k * Me); Ne = sum(a for a, _, _ in we); r['p_seis'] = Ne / (2 * max(min((R - k * Me) / Ne, B / 2), 1e-3) * L); r['ag_max'] = Q['seismic_ag'] * r['seis']
    r['Mcol_e'] = k * sum(a * (z - FH) for a, _, z in we if z > FH and a is not we[5][0])
    for n_, res, act in ((N, Ri, 1.5 * M), (Ne, sum(a * (B - x) for a, x, _ in we), k * Me)):
        a2 = min(2 * (res - act) / n_, B); b2 = min(a2, bm); m = max(m, n_ / (a2 * L) * b2 * (bm - b2 / 2))
    r['m_foot'] = m; r['m_top'] = (FH * Q['gamma_concrete'] + BH * Q['gamma_soil']) * bm ** 2 / 2
    r['ok'] = r['out'] >= 1 and r['inn'] >= 1 and r['slide'] >= 1 and max(r['p_out'], r['p_in'], r['p_perm']) <= Q['soil_resistance'] and r['seis'] >= 1 and r['p_seis'] <= Q['soil_seismic_factor'] * Q['soil_resistance']
    return r


def steel_area(M, d): return M * 1e6 / (S['fyd'] * .9 * d * 1000)


def member_checks(sup):
    d = T - S['cover'] - .008 - .007; col = max((p for p in sup if p['kind'] != 'pillar'), key=lambda p: max(p['Mcol'] / (2 if p['kind'] == 'joint' else 1), p['r']['Mcol_e'] / (2 if p['kind'] == 'joint' else 1)))
    twin = 2 if col['kind'] == 'joint' else 1; mc = max(col['Mcol'], col['r']['Mcol_e']) / twin
    pil = max((p for p in sup if p['kind'] == 'pillar'), key=lambda p: p['Mcol']); mp = max(pil['Mcol'], pil['r']['Mcol_e']); dp = PIL - S['cover'] - .008 - .007
    g = T * W['masonry_height'] * Q['gamma_block'] + T * .24 * 25 + .4 + H * Q['finishes'] + T * BH * 25
    mb = 1.35 * g * AXIS ** 2 / 8; db = BH - S['cover'] - .008 - .006
    mf = max(p['r']['m_foot'] for p in sup); mt = max(p['r']['m_top'] for p in sup); df = FH - S['cover_foundation'] - .012
    wz = 1.5 * QP * 1.8; l = AXIS - T; m1 = .023 * wz * l ** 2; m2 = .046 * wz * l ** 2; z = T ** 2 / 6 * 1e3
    return dict(col=dict(M=mc, As=steel_area(mc, d), have=2 * 154, id=col['id']), pil=dict(M=mp, As=steel_area(mp, dp), have=3 * 154, id=pil['id']),
                beam=dict(g=g, M=mb, As=steel_area(mb, db), Asmin=.0013 * T * db * 1e6, have=2 * 113), foot=dict(M=mf, As=steel_area(mf, df), Asmin=.0013 * 1000 * df * 1000, have=754, top=mt, sig=mt * 6 / FH ** 2 / 1000),
                wall=dict(w=wz, m1=m1, r1=.1 / 2.2 * z, m2=m2, r2=.2 / 2.2 * z))


# ---------------------------------------------------------------- quantities
def quantities(sup, runs):
    P = C['plot']; perim = sum(math.dist(P[i], P[(i + 1) % 4]) for i in range(4)); net = perim - C['gate_opening'] - C['door_opening']
    line = sum(math.dist(CORNERS[i], CORNERS[(i + 1) % 4]) for i in range(4))
    n = Counter(p['type'] for p in sup); joints = n['Ф3']; pillars = n['Ф4']; cols = n['Ф1'] + n['Ф2'] + 2 * joints
    q = dict(n=dict(n), perim=perim, net=net, line=line, joints=joints, pillars=pillars, cols=cols)
    clear = line - cols * T - pillars * PIL - joints * W['joint_gap'] - C['gate_opening'] - C['door_opening']
    q['panels'] = sum(len(b) for _, b in runs) + 1; q['clear'] = clear; q['masonry'] = clear * W['masonry_height']; q['blocks'] = math.ceil(q['masonry'] / (.21 * (AXIS - T) / 5.5) * 1.03)
    q['v_foot'] = sum(n[k] * F['types'][k][0] * F['types'][k][1] * FH for k in n)
    q['v_lean'] = sum(n[k] * (F['types'][k][0] + .1) * (F['types'][k][1] + .2) * F['lean'] for k in n)
    q['rail'] = 2 * C['gate_opening'] + .8
    q['v_beam'] = line * T * BH; q['v_rail'] = q['rail'] * .4 * .4
    q['v_col'] = cols * T * T * 1.92 + pillars * PIL ** 2 * W['pillar_height']; q['v_belt'] = clear * T * W['belt_height']
    pit = 0; pit_len = 0
    for p in sup:
        B, L = F['types'][p['type']]; room = ((p['left'] or 0) + p['right']) / 2; l = min(L + .8, room); pit += (B + .5) * l * (DEPTH + F['lean']); pit_len += l
    q['excavation'] = pit + max(line - pit_len, 0) * (T + .5) * BH + q['v_rail']
    q['exc_hand'] = .1 * q['excavation']; q['exc_machine'] = .9 * q['excavation']
    under = q['v_foot'] + q['v_lean'] + q['v_beam'] + q['v_rail']; q['backfill'] = q['excavation'] - under; q['haul'] = under
    q['f_foot'] = sum(n[k] * (2 * F['types'][k][0] + F['types'][k][1]) * FH for k in n)
    q['f_beam'] = 2 * line * BH + 2 * q['rail'] * .4 + 2 * clear * W['belt_height']
    q['f_col'] = (cols - 2 * joints) * 2 * T * 1.92 + 2 * joints * 3 * T * 1.92 + 4 * .5 * T * 1.92 + pillars * (3 * PIL + T) * W['pillar_height']
    street = sum(math.dist(P[i], P[(i + 1) % 4]) - (C['gate_opening'] + C['door_opening'] if s == 'south' else 0) for i, s in enumerate(SIDES) if s in C['street_sides'])
    q['stone'] = street * .4; wall_len = net - pillars * PIL
    q['plaster'] = 2 * wall_len * 1.92 + pillars * (4 * PIL - 2 * T) * W['pillar_height'] - q['stone']
    q['cap'] = wall_len; q['dpc'] = net * T; q['joint_m'] = joints * H
    return q


def rebar(sup, q):
    """Bar schedule rows: element, position, shape, diameter, count, length."""
    rows = []; n = q['n']; cf, c = S['cover_foundation'], S['cover']; lap = lambda L: L * (1 + .6 / 12)
    pos = 1
    def add(el, shape, d, count, length, dims):
        nonlocal pos; rows.append(dict(pos=pos, el=el, shape=shape, d=d, n=int(count), l=round(length, 2), dims=dims)); pos += 1
    for k in F['types']:
        B, L = F['types'][k]
        nb = math.ceil((L - 2 * cf) / .15 - 1e-9) + 1; nl = math.ceil((B - 2 * cf) / .15 - 1e-9) + 1
        if B == L: add(k, 'U', 12, n[k] * (nb + nl), B - 2 * cf + .3, (.15, B - 2 * cf, .15))
        else:
            add(k, 'U', 12, n[k] * nb, B - 2 * cf + .3, (.15, B - 2 * cf, .15)); add(k, 'U', 12, n[k] * nl, L - 2 * cf + .3, (.15, L - 2 * cf, .15))
    v = DEPTH - .09 + 1.88
    add('К1', 'L', 14, q['cols'] * 4, v + .4, (v, .4)); add('К1', 'O', 8, q['cols'] * 14, 4 * (T - 2 * c) + .2, (T - 2 * c, T - 2 * c))
    v = DEPTH - .09 + W['pillar_height'] - .04
    add('К2', 'L', 14, q['pillars'] * 8, v + .4, (v, .4)); add('К2', 'O', 8, q['pillars'] * 15, 4 * (PIL - 2 * c) + .2, (PIL - 2 * c, PIL - 2 * c)); add('К2', 'S', 8, q['pillars'] * 30, PIL - 2 * c + .2, (PIL - 2 * c,))
    add('РБ', 'I', 12, math.ceil(4 * lap(q['line']) / 12), 12.0, (12.0,)); add('РБ', 'O', 8, math.ceil(q['line'] / .2), 2 * (T - 2 * c + BH - 2 * c) + .2, (T - 2 * c, BH - 2 * c)); add('РБ ъгъл', 'L', 12, 16, 1.2, (.6, .6))
    belt = q['net'] - q['pillars'] * PIL
    add('П', 'I', 10, math.ceil(4 * lap(belt) / 12), 12.0, (12.0,)); add('П', 'O', 8, math.ceil(belt / .25), 2 * (T - 2 * c + .24 - 2 * c) + .2, (T - 2 * c, .24 - 2 * c)); add('П ъгъл', 'L', 10, 16, 1.0, (.5, .5))
    add('РР', 'I', 12, 4, q['rail'] - .1, (q['rail'] - .1,)); add('РР', 'O', 8, math.ceil(q['rail'] / .25) + 1, 4 * .33 + .2, (.33, .33))
    add('Зид', 'I', 6, q['panels'] * 6, AXIS + .1, (AXIS + .1,))
    for r in rows: r['total'] = r['n'] * r['l']; r['kg'] = r['total'] * MASS[r['d']]
    return rows


SUP, RUNS = build()
QTY = quantities(SUP, RUNS)
BARS = rebar(SUP, QTY)
MEM = member_checks(SUP)

def passes(qb, ag, size=None):
    """Do the ordinary supports still hold with another wind pressure, ground acceleration or footing size?"""
    keep = Q['seismic_ag']; Q['seismic_ag'] = ag
    try: return all(check(dict(p, F=p['F'] * qb / Q['wind_qb']), size or F['types'][p['type']])['ok'] for p in SUP if size is None or p['kind'] == 'column')
    finally: Q['seismic_ag'] = keep


AG_LIMIT = max((a / 100 for a in range(5, 60) if passes(Q['wind_qb'], a / 100)), default=0)
CALM = dict(qb=.48, ag=.15, size=[1.4, 1.0])
CALM['ok'] = passes(CALM['qb'], CALM['ag'], CALM['size'])

if __name__ == '__main__':
    print('ag limit', AG_LIMIT, CALM)
    print('wind', {k: round(v, 3) for k, v in wind_pressure().items()}, 'seismic coef', round(seismic_coef(), 3))
    for s in SIDES:
        P = [p for p in SUP if p['side'] == s]; print(s, round(P[0]['L'], 2), len(P), ' '.join(f"{p['s']:.2f}{p['type']}" for p in P))
    print([(s, [round(x, 2) for x in b if abs(x - AXIS) > 1e-6]) for s, b in RUNS])
    for t in F['types']:
        g = [p for p in SUP if p['type'] == t]
        if g: print(t, len(g), {k: (round(min(p['r'][k] for p in g), 2) if k in ('out', 'inn', 'slide', 'seis', 'ag_max') else round(max(p['r'][k] for p in g), 1)) for k in ('out', 'inn', 'slide', 'seis', 'ag_max', 'p_out', 'p_in', 'p_perm', 'p_seis', 'm_foot', 'm_top', 'N', 'M')}, 'ok', all(p['r']['ok'] for p in g), 'Fmax', round(max(p['F'] for p in g), 2))
    print(MEM); print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in QTY.items()})
    for r in BARS: print(r['pos'], r['el'], r['d'], r['n'], r['l'], round(r['kg'], 1))
    print('kg', round(sum(r['kg'] for r in BARS)))
