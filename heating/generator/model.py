"""Room loads, radiators, hydraulics, boiler plant, open vessel and chimney. SI units unless a name says otherwise."""
import math
import sys
from pathlib import Path

import yaml
from shapely.geometry import LineString, Point, box

HERE = Path(__file__).parent
C = yaml.safe_load((HERE / 'config.yaml').read_text())
sys.path.insert(0, str(HERE / C['energy']))
import balance as b  # noqa: E402
import envelope as e  # noqa: E402

ZONE = max(b.CLIMATE, key=lambda z: b.heat_load(z, 'natural')['total'])
OUTSIDE = b.CLIMATE[ZONE]['design']
WATER, G = 1.163, 9.81                                  # Wh/(kg K)
B, V, F, R = C['boiler'], C['vessel'], C['buffer'], C['room']
rho = lambda t: 1000 * (1 - (t + 288.9414) * (t - 3.9863) ** 2 / (508929.2 * (t + 68.12963)))
nu = lambda t: 1.79e-6 / (1 + .03368 * t + .000221 * t * t)


# ---------------------------------------------------------------- rooms
def rooms():
    out = {}; load = b.heat_load(ZONE, 'natural'); dt = C['indoor']['room'] - OUTSIDE
    ring = e.MASONRY.exterior; shared = ring.intersection(e.GARAGE.buffer(1e-6)); outer = ring.difference(e.GARAGE.buffer(1e-6))
    for r in C['rooms']: out[r['key']] = dict(r, poly=next(g for g in e.CLEAR.geoms if g.contains(Point(r['at']))))
    near = lambda q: min(out, key=lambda k: out[k]['poly'].distance(q))
    for x in out.values(): zone = x['poly'].buffer(.27, join_style='mitre'); x.update(area=x['poly'].area, ext=outer.intersection(zone).length, sh=shared.intersection(zone).length, win=[], door=0)
    for w in e.WINDOWS: out[near(w['rect'].centroid)]['win'].append(w)
    d, g, P = e.ENTRANCE, e.GARAGE_DOOR, b.PARTS; Gb = e.garage()['b']; out['hall']['door'] = d['w'] * d['h'] * e.C['door_entrance']['u'] + g['w'] * g['h'] * e.C['door_garage']['u'] * Gb
    ext, sh = (sum(x[k] for x in out.values()) for k in ('ext', 'sh')); gross = e.WALL + sum(w['area'] for w in e.WINDOWS) + d['w'] * d['h']
    for k, x in out.items():
        glazed = sum(w['area'] for w in x['win']) + (d['w'] * d['h'] if k == 'hall' else 0); share = x['area'] / e.FLOOR
        wall = x['ext'] / ext * gross - glazed; x['wall'] = wall; doors = g['w'] * g['h'] if k == 'hall' else 0
        x['parts'] = dict(wall=wall * e.U_WALL * dt, windows=sum(w['area'] * w['u'] for w in x['win']) * dt + x['door'] * dt, garage=(x['sh'] / sh * (e.SHARED_AREA + g['w'] * g['h']) - doors) * e.u_value('wall_garage') * Gb * dt,
                          ceiling=share * P['Таван под студения покрив']['h'] * dt, floor=share * load['ground'], bridges=(x['ext'] + x['sh']) / (ext + sh) * b.H_BRIDGES * dt, air=share * load['vent'])
        x['t'] = C['indoor']['bath' if x.get('bath') else 'room']; x['extra'] = 0
        if x.get('bath'):
            up = x['t'] - C['indoor']['room']; inner = max(0, x['poly'].length - x['ext'] - x['sh']) * e.C['boundary']['clear_height']
            x['extra'] = up * (inner * C['u_partition'] + .34 * C['bath_air_change'] * x['area'] * e.C['boundary']['clear_height'] + sum(x['parts'].values()) / dt)
        x['load'] = sum(x['parts'].values()) + x['extra']
    for x in out.values():
        if x.get('to'): out[x['to']]['load'] += x['load']; x['served'] = 0
    return out


ROOMS = rooms()
BASE_LOAD = b.heat_load(ZONE, 'natural')['total']
HEATED = {k: x for k, x in ROOMS.items() if not x.get('to')}
LOAD = sum(x['load'] for x in HEATED.values())


# ---------------------------------------------------------------- radiators
def output(size, t):
    s, r = C['supply'] - t, C['return'] - t; log = (s - r) / math.log(s / r); s0, r0 = 55, 45; log0 = (s0 - r0) / math.log(s0 / r0)
    return C['radiator']['output'][size] * (log / log0) ** C['radiator']['exponent']


def friction(pipe, kg_h, length, t=52):
    p = C['pipes'][pipe]; d = p['di'] / 1000; v = kg_h / 3600 / rho(t) / (math.pi * d * d / 4); re = v * d / nu(t)
    lam = 64 / re if re < 2320 else .25 / math.log10(p['k'] / 1000 / d / 3.7 + 5.74 / re ** .9) ** 2
    return lam * length / d * rho(t) * v * v / 2, v


kv = lambda kg_h, k: (kg_h / 1000 / k) ** 2 * 1e5


def radiators():
    out = []; h = C['hydraulics']
    for i, r in enumerate(C['radiators'], 1):
        x = ROOMS[r['room']]; n = sum(q['room'] == r['room'] for q in C['radiators']); same = [q for q in C['radiators'] if q['room'] == r['room']]
        cap = [min(q['max'], 3) * output(q['size'], x['t']) for q in same]; need = x['load'] * r['max'] * output(r['size'], x['t']) / sum(cap)
        w = output(r['size'], x['t']); L = next((v for v in C['radiator']['lengths'] if v * w >= need), None); assert L and L <= r['max'] + 1e-9, (r['room'], need, L)
        ty, hh = r['size'].split('/'); kind = int(ty); H = int(hh) / 1000; M = C['manifolds'][r['from']]; flow = need / (WATER * (C['supply'] - C['return']))
        route = LineString([M['at'], *r['via'], r['at']]).length * 2 + 2 * (.3 + C['radiator']['z0']); dp, v = friction('loop', flow, route)
        dp += h['radiator_zeta'] * rho(52) * v * v / 2 + kv(flow, h['valve_kv'])
        out.append(dict(r, id=f'Р{i}', need=need, length=L, given=L * w, kind=kind, height=H, depth=C['radiator']['depth'][kind], water=C['radiator']['water'][kind] * L * H / .5, flow=flow, pipe=route, v=v, dp=dp, top=e.LV['house_floor'] + C['radiator']['z0'] + H, share=n))
    return out


RADIATORS = radiators()
GIVEN = {k: sum(r['given'] for r in RADIATORS if r['room'] == k) for k in HEATED}


def circuit():
    """Index run of the radiator circuit: buffer, mixing valve, pump, main, manifold, radiator."""
    total = sum(r['flow'] for r in RADIATORS); rows = {}
    trunk, vt = friction('trunk', total, 2 * C['pipes']['trunk']['length'])
    for k, m in C['manifolds'].items():
        q = sum(r['flow'] for r in RADIATORS if r['from'] == k); L = 2 * LineString(m['main']).length; dp, v = friction('main', q, L); worst = max((r for r in RADIATORS if r['from'] == k), key=lambda r: r['dp'])
        rows[k] = dict(flow=q, length=L, v=v, dp=dp * 1.3, worst=worst, total=dp * 1.3 + worst['dp'])
    mix = kv(total, C['hydraulics']['mixing_kvs']); need = max(x['total'] for x in rows.values()) + trunk * 1.5 + mix
    return dict(flow=total, trunk=trunk * 1.5, v=vt, mix=mix, rows=rows, need=need, head=need * C['hydraulics']['reserve'] / 1000 / G)


CIRCUIT = circuit()


# ---------------------------------------------------------------- boiler plant
def plant():
    r = b.result(b.WORST, 'wood_pv'); day = LOAD * 24 / 1000 + b.hot_water()[0][0] / 31; fill = B['burn_hours'] * B['power'] / 1000
    jan = b.heat_load(ZONE, 'natural'); cold = max(b.result(z, 'wood_pv')['fuel_month'][0] / 31 * e.C['systems']['wood']['efficiency'] for z in b.CLIMATE)
    store = F['volume'] * rho(65) / 1000 * WATER * (F['hot'] - F['cold']) / 1000
    norm = 15 * B['burn_hours'] * B['power'] / 1000 * (1 - .3 * LOAD / B['min_power']); flow = B['power'] / (WATER * (F['hot'] - B['return_min'])); loop, v = friction('boiler', flow, C['pipes']['boiler']['length'], 75)
    kg = r['fuel'] / C['wood']['gross']
    return dict(day=day, fill=fill, fires=day / fill, jan=cold, jan_fires=cold / fill, store=store, hours=store / (LOAD / 1000), norm=norm, per_kw=F['per_kw'] * B['power'] / 1000, per_chamber=F['chamber_factor'] * B['chamber'],
                flow=flow, v=v, boiler_dp=loop * 2 + kv(flow, C['hydraulics']['loading_kvs']), fuel=r['fuel'], kg=kg, stacked=kg / C['wood']['stacked'], day_kg=day / B['efficiency'] / C['wood']['net'], zone=b.WORST, gravity=jan['total'])


def water():
    p = C['pipes']; loops = sum(r['pipe'] for r in RADIATORS) * p['loop']['water']; mains = sum(x['length'] for x in CIRCUIT['rows'].values()) * p['main']['water']
    return {'Котел': B['water'], 'Буферен съд': F['volume'], 'Серпентина на бойлера': C['dhw']['coil_water'], 'Радиатори': sum(r['water'] for r in RADIATORS), 'Тръби в къщата': loops + mains, 'Тръби в котелното': 2 * p['trunk']['length'] * p['trunk']['water'] + sum(p[k]['length'] * p[k]['water'] for k in ('boiler', 'safety'))}


def vessel():
    total = sum(water().values()); grow = rho(10) / rho(F['hot']) - 1; need = V['reserve'] * total * grow; a = V['size'][0] * V['size'][1] * 1000
    q = B['power'] / 1000; full = V['bottom'] + V['cold'] + total * grow / a
    return dict(total=total, grow=grow, need=need, usable=a * (V['overflow'] - V['cold']), volume=a * V['size'][2], rule=V['share'] * total, cold=V['bottom'] + V['cold'], hot=full, over=V['bottom'] + V['overflow'],
                supply=max(C['safety']['supply'] * q ** (1 / 3), C['safety']['min']), back=max(C['safety']['return'] * q ** (1 / 3), C['safety']['min']), raw=(C['safety']['supply'] * q ** (1 / 3), C['safety']['return'] * q ** (1 / 3)),
                top_radiator=max(r['top'] for r in RADIATORS), middle=V['bottom'] + V['size'][2] / 2, buffer_top=R['floor'] + F['height'])


# ---------------------------------------------------------------- chimney, EN 13384-1 for one appliance
def chimney(outside=None, temp=None):
    c = C['chimney']; to = (c['outside'] if outside is None else outside); tg = temp or B['flue_temp']; w = C['wood']; fuel = B['power'] / B['efficiency'] / (w['net'] * 3.6e6); dry = 1 - w['moisture'] / 100
    m = fuel * (1 + 6.0 * dry * w['air_ratio']); H = c['top'] - entry(); D = c['diameter']; cp, Rg = 1090, 300; pl = 97000 * math.exp(-H / 8000); T0 = to + 273.15
    U = 1 / (1 / 8 + c['resistance'] + 1 / 23); cool = lambda K, t: T0 + (t - T0) * math.exp(-K); mean = lambda K, t: T0 + (t - T0) * (1 - math.exp(-K)) / K
    Kc = 2.0 * math.pi * B['flue'] * c['connector'] / (m * cp); t1 = cool(Kc, tg + 273.15); K = U * math.pi * D * H / (m * cp); tm, te = mean(K, t1), cool(K, t1)
    air = pl / (288 * T0); gas = pl / (Rg * tm); v = m / gas / (math.pi * D * D / 4); lam = .25 / math.log10(c['roughness'] / D / 3.7 + 5.74 / (v * D / 2.6e-5) ** .9) ** 2
    lift = G * H * (air - gas); loss = 1.5 * (lam * H / D + c['zeta']) * gas * v * v / 2
    gc = pl / (Rg * mean(Kc, tg + 273.15)); vc = m / gc / (math.pi * B['flue'] ** 2 / 4); rise = c['connector_rise']; conn = 1.5 * (.04 * c['connector'] / B['flue'] + c['connector_zeta']) * gc * vc * vc / 2 - G * rise * (air - gc)
    return dict(m=m, H=H, lift=lift, loss=loss, conn=conn, have=lift - loss, need=B['draught'][0] + max(conn, 0) + c['supply'], v=v, exit=te - 273.15, at_boiler=lift - loss - conn - c['supply'])


def entry(): return R['floor'] + R['base'] + B['flue_height'] + C['chimney']['connector_rise']


AIR = dict(need=B['air_opening'] * B['power'] / 1000, duct=math.pi * (C['air']['duct'] * 100) ** 2 / 4 * C['air']['net'])

if __name__ == '__main__':
    print('зона', ZONE, OUTSIDE, 'къща', BASE_LOAD, 'сбор', LOAD, 'допълнително', sum(x['extra'] for x in ROOMS.values()))
    for x in ROOMS.values(): print(f"{x['name']:22s} {x['area']:5.1f} {x['load']:6.0f} W {x['load'] / x['area']:4.0f} W/m2 ext {x['ext']:5.1f} sh {x['sh']:4.1f}", {k: round(v) for k, v in x['parts'].items()}, round(x['extra']))
    for r in RADIATORS: print(r['id'], r['room'], r['size'], r['length'], f"need {r['need']:.0f} given {r['given']:.0f} flow {r['flow']:.0f} pipe {r['pipe']:.1f} v {r['v']:.2f} dp {r['dp']:.0f}")
    print({k: v for k, v in CIRCUIT.items() if k != 'rows'}, {k: {a: (c if a != 'worst' else c['id']) for a, c in x.items()} for k, x in CIRCUIT['rows'].items()}); print(plant()); print(water()); print(vessel()); print(chimney()); print('−17', chimney(-17)); print('слаб', chimney(None, 150)); print(entry(), AIR)
