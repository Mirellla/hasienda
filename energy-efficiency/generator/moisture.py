"""Condensation inside the elements by annex 6: a month and a half of wetting, then drying."""
import envelope as e
from balance import saturation

C = e.C
HOURS = 1440


def outside(design): return 5 if design > -8.5 else -5 if design >= -14.5 else -10


def check(name, design=-17):
    """Vapour pressure line against saturation; returns wetting and drying in g/m2 and the risky plane."""
    x = C['elements'][name]; ti, te = C['indoor']['heating'], outside(design); pi, pe = C['indoor']['humidity'] * saturation(ti), .9 * saturation(te)
    fine = [(m, d / n) for m, d in x['layers'] for n in [max(1, round(d / .005))] for _ in range(n)]          # 5 mm steps
    r = x['rsi'] + sum(d / e.lam(m) for m, d in fine) + x['rse']; q = (ti - te) / r
    t, z, pts = ti - q * x['rsi'], 0, []; pts.append((0, t, None))
    for m, d in fine: t -= q * d / e.lam(m); z += 1.5e6 * C['materials'][m][1] * d; pts.append((z, t, m))
    Z = z; surface = pts[0][1]
    over = [(p, saturation(p[1])) for p in pts if pi - (pi - pe) * p[0] / Z > saturation(p[1]) + 1e-6]
    if not over: return dict(surface=surface, wet=0, dry=0, plane=None, margin=min(saturation(p[1]) - (pi - (pi - pe) * p[0] / Z) for p in pts))
    best = None
    for p, ps in over:                                 # the plane that collects the most water
        if p[0] in (0, Z): continue
        g = (pi - ps) / p[0] - (ps - pe) / (Z - p[0])
        if best is None or g > best[0]: best = (g, p)
    g, p = best; pd, ps18 = .65 * saturation(18), saturation(18); dry = (ps18 - pd) / p[0] + (ps18 - pd) / (Z - p[0])
    return dict(surface=surface, wet=g * HOURS * 1000, dry=dry * HOURS * 1000, plane=p[2], margin=None)


ELEMENTS = ['wall', 'wall_concrete', 'wall_garage', 'ceiling']
RESULT = {k: check(k) for k in ELEMENTS}
if __name__ == '__main__':
    for k, v in RESULT.items(): print(k, v)
