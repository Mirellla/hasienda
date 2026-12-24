"""Heated volume, envelope areas and U-values. Geometry comes from the structural project."""
import math
import os
import sys
from pathlib import Path

import yaml
from shapely.geometry import LineString, Point, Polygon, box

HERE = Path(__file__).parent
C = yaml.safe_load(Path(os.environ.get('EE_CONFIG', HERE / 'config.yaml')).read_text())
CLIMATE = yaml.safe_load((HERE / 'climate.yaml').read_text())
SRC = HERE / C['structure']
PLAN = yaml.safe_load((SRC / 'plan.yaml').read_text())
LV = yaml.safe_load((SRC / 'config.yaml').read_text())['levels']
MAT, EL, WIN = C['materials'], C['elements'], C['windows']
SIDES = {'S': 'юг', 'E': 'изток', 'N': 'север', 'W': 'запад'}

lam = lambda m: MAT[m][0]
resistance = lambda e: sum(d / lam(m) for m, d in EL[e]['layers'])
insulation = lambda e: sum(d for m, d in EL[e]['layers'] if m.split('_')[0] in ('eps', 'wool', 'xps'))


def u_value(e):
    x = EL[e]
    return 1 / (x['rsi'] + resistance(e) + x['rse']) + x['fixings']


metres = lambda pts: Polygon([(x / 100, y / 100) for x, y in pts])
MASONRY, GARAGE = metres(C['boundary']['heated']), metres(C['boundary']['garage'])
OUT = sum(d for m, d in EL['wall']['layers'] if m in ('eps_wall', 'render'))    # insulation and render outside the masonry
HEATED = MASONRY.buffer(OUT, join_style='mitre').difference(box(-9, -9, 7.575, 10.875))
AREA = HEATED.area
HEIGHT = LV['slab_top'] - LV['house_wall_base']         # external height, slab underside to slab top
VOLUME = AREA * HEIGHT
WALLS25 = [box(*[v / 100 for v in w]) for w in PLAN['walls25']]
WALLS12 = [box(*[v / 100 for v in w]) for w in PLAN['walls12']]
CLEAR = MASONRY
for w in WALLS25 + WALLS12: CLEAR = CLEAR.difference(w)
FLOOR = CLEAR.area                                      # clear floor area
AIR = FLOOR * C['boundary']['clear_height']


def edges(poly):
    """Sides of an outline as (orientation, line); the outline is walked counter-clockwise."""
    c = list(poly.simplify(1e-6).exterior.coords)
    if not poly.exterior.is_ccw: c.reverse()
    for a, b in zip(c, c[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        yield ('S' if dx > 0 else 'N') if abs(dx) > abs(dy) else ('E' if dy > 0 else 'W'), LineString([a, b])


on_garage = lambda l: l.distance(GARAGE) < 1e-6 and l.intersection(GARAGE.buffer(1e-6)).length > l.length * .9
FACADES = [(o, l) for o, l in edges(HEATED) if not on_garage(l)]
SHARED = [l for _, l in edges(HEATED) if on_garage(l)]
SHARED_LENGTH = sum(l.length for l in SHARED)
CORNERS = {'convex': 0, 'concave': 0}
_c = [p for p in HEATED.simplify(1e-6).exterior.coords][:-1]
if not HEATED.exterior.is_ccw: _c.reverse()
for i, p in enumerate(_c):
    a, b = _c[i - 1], _c[(i + 1) % len(_c)]
    if Point(p).distance(GARAGE) < 1e-6: continue
    CORNERS['convex' if (p[0] - a[0]) * (b[1] - p[1]) - (p[1] - a[1]) * (b[0] - p[0]) > 0 else 'concave'] += 1


def window_u(w, h):
    """EN ISO 10077-1 for one opening: frame, glass and spacer."""
    f, n = WIN['frame_width'], 2 if w > WIN['sash_max'] else 1
    gw, gh = (w - (n + 1) * f) / n, h - 2 * f
    glass = n * gw * gh
    return (glass * WIN['ug'] + (w * h - glass) * WIN['uf'] + 2 * n * (gw + gh) * WIN['psi_spacer']) / (w * h), glass / (w * h)


def openings():
    win, doors = [], []
    ring = MASONRY.exterior
    for x0, y0, x1, y1, z0, z1, kind in PLAN['openings25']:
        r = box(x0 / 100, y0 / 100, x1 / 100, y1 / 100); w = max(x1 - x0, y1 - y0) / 100; h = (z1 - z0) / 100
        if ring.intersection(r.buffer(1e-6)).length < w * .9: continue
        side = min(FACADES, key=lambda f: f[1].distance(r.centroid))
        near_garage = GARAGE.distance(r) < .2 and x0 < 770 and y0 < 1100
        if near_garage: doors.append(dict(kind='garage', w=w, h=h, rect=r)); continue
        if side[0] == 'S' and kind == 'врата': doors.append(dict(kind='entrance', w=w, h=h, side='S', rect=r)); continue
        u, glass = window_u(w, h)
        terrace, pergola = x0 == 1525, x0 == 1675
        win.append(dict(side=side[0], w=w, h=h, area=w * h, u=u, glass=glass, z=(z0 / 100, z1 / 100), door=kind == 'врата', terrace=terrace, pergola=pergola, rect=r))
    return win, doors


WINDOWS, DOORS = openings()
ENTRANCE = next(d for d in DOORS if d['kind'] == 'entrance')
GARAGE_DOOR = next(d for d in DOORS if d['kind'] == 'garage')


def concrete_share():
    """Columns, belt and lintels in the external walls of the heated part, m2."""
    strip = MASONRY.exterior.difference(GARAGE.buffer(.01)).buffer(.02)
    cols = sum(max(v[2] - v[0], v[3] - v[1]) if min(v[2] - v[0], v[3] - v[1]) == 25 else 0 for v in PLAN['columns'] if strip.intersects(box(*[t / 100 for t in v]))) / 100
    length = sum(l.length for _, l in FACADES); belt = PLAN['belt'][1] / 100
    lintels = sum(w['w'] + .5 for w in WINDOWS + [ENTRANCE]) * .20
    return length * belt + cols * (HEIGHT - belt) + lintels


GROSS = {s: sum(l.length for o, l in FACADES if o == s) * HEIGHT for s in SIDES}
GLAZED = {s: sum(w['area'] for w in WINDOWS if w['side'] == s) for s in SIDES}
OPAQUE = {s: GROSS[s] - GLAZED[s] - (ENTRANCE['w'] * ENTRANCE['h'] if s == 'S' else 0) for s in SIDES}
CONCRETE = concrete_share()
WALL = sum(OPAQUE.values())
U_WALL = (u_value('wall') * (WALL - CONCRETE) + u_value('wall_concrete') * CONCRETE) / WALL
SHARED_AREA = SHARED_LENGTH * HEIGHT - GARAGE_DOOR['w'] * GARAGE_DOOR['h']
PERIMETER = sum(l.length for _, l in FACADES) + SHARED_LENGTH
B = AREA / (PERIMETER / 2)


def ground_u():
    """EN ISO 13370, slab on ground with all-over insulation."""
    g = lam('ground'); r = EL['floor']['layers']; rf = sum(d / lam(m) for m, d in r if m != 'concrete')
    dw = .25 + OUT + .02; df = dw + g * (.17 + rf + .04)
    return 2 * g / (math.pi * B + df) * math.log(math.pi * B / df + 1) if df < B else g / (.457 * B + df)


def roof_space():
    """Sloped area over the slab, m2, and the air volume between slab and boarding, m3, from the chosen roof."""
    sys.path.insert(0, str(HERE / C['roof'])); import roof
    v = roof.VARIANTS[C['roof_variant']]; slab = v['covered']; sloped = volume = whole = 0; south = 0
    for key, face in v['faces']:
        for g in roof.parts(face.intersection(slab)):
            sloped += g.area / 1e4 * math.hypot(1, roof.S); whole += g.area / 1e4
            volume += g.area / 1e4 * max(0, (roof.plane(key, v['z0'])(*g.centroid.coords[0]) / 100 - LV['slab_top'] - .30))
        if key[0] == 'S': south = max(south, face.area / 1e4 * math.hypot(1, roof.S))
    sys.path.pop(0); del sys.modules['roof']
    return dict(sloped=sloped, volume=volume, slab=whole, south=south)


ROOF = roof_space()


def attic():
    """Annex 1, 3.9.4, formula (3.50), with the starting resistances of 3.9.5 (a), which give the higher U."""
    t = C['attic']; u1 = u_value('ceiling'); u2 = 1 / (.17 + t['roof_r'] + .04)
    loss = ROOF['sloped'] * u2 + .33 * t['air_change'] * ROOF['volume']
    return dict(u1=u1, u2=u2, loss=loss, u=1 / (1 / u1 + AREA / loss))


U_CEILING = attic()['u']


def garage():
    """Reduction factor of the unheated garage, store and boiler room."""
    length = GARAGE.exterior.difference(MASONRY.buffer(.01)).length; h = LV['slab_top'] - LV['garage_wall_base']
    doors = 2 * 3.0 * 2.4; win = sum((o[3] - o[1]) * (o[5] - o[4]) / 1e4 for o in PLAN['openings25'] if o[6] == 'прозорец' and o[0] == 0)
    wall = length * h - doors - win; ceil = 1 / (.10 + .015 / .7 + .2 / 1.63 + .10)
    vol = GARAGE.area * .9 * 3.34
    he = wall * u_value('garage_wall') + doors * C['garage_doors']['u'] + win * C['garage_windows']['u'] + GARAGE.area * ceil + .34 * C['garage_air_change'] * vol
    hi = SHARED_AREA * u_value('wall_garage') + GARAGE_DOOR['w'] * GARAGE_DOOR['h'] * C['door_garage']['u']
    return dict(he=he, hi=hi, b=he / (he + hi), wall=wall)


if __name__ == '__main__':
    print('Аклим', AREA, 'светла', FLOOR, 'обем', VOLUME, AIR, 'P', PERIMETER, 'B', B, 'обща стена', SHARED_LENGTH)
    print('фасади', GROSS, GLAZED, 'бетон', CONCRETE, 'плътна', WALL, CORNERS)
    for e in EL: print(e, round(u_value(e), 3), round(resistance(e), 2))
    print('покрив', ROOF)
    print('Uw стена', U_WALL, 'таван', attic(), 'под', ground_u(), 'гараж', garage())
    for w in WINDOWS: print({k: v for k, v in w.items() if k != 'rect'})
    print(DOORS)
