"""Monthly energy balance by annex 1 of the ordinance: demand, delivered energy, primary energy, class. kWh unless noted."""
import functools
import math

import numpy as np

import envelope as e
import junctions

C, CLIMATE = e.C, e.CLIMATE
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MONTHS = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII']
DECL = [-20.8, -13.3, -2.4, 9.5, 18.8, 23.1, 21.1, 13.3, 2.0, -9.8, -19.1, -23.1]      # Annex 1, part 5, table 1
SUMMER = [4, 5, 6, 7, 8]
KEY = {'N': 'north', 'E': 'east_west', 'W': 'east_west', 'S': 'south'}
AZ = {'S': 0, 'E': 90, 'N': 180, 'W': -90}
rad = math.radians


# ---------------------------------------------------------------- sun
@functools.lru_cache(None)
def sun(m):
    """Hourly (altitude sine, east-positive azimuth from south, altitude tangent) for the middle day of the month."""
    f, d = rad(C['latitude']), rad(DECL[m]); out = []
    for q in range(4 * 24):
        w = rad((q / 4 + .125 - 12) * 15); s = math.sin(f) * math.sin(d) + math.cos(f) * math.cos(d) * math.cos(w)
        if s <= .02: continue
        a = math.atan2(-math.cos(d) * math.sin(w), math.cos(w) * math.cos(d) * math.sin(f) - math.sin(d) * math.cos(f)); out.append((q / 4, s, a, s / math.sqrt(1 - s * s)))
    return out


def overhang(side, m, depth, gap, height):
    """Shading factor of a long overhang: beam by geometry, diffuse unshaded share as in formula (3.48)."""
    seen = full = 0
    for _, s, a, t in sun(m):
        c = math.cos(a - rad(AZ[side]))
        if c <= .01: continue
        beam = c * math.sqrt(1 - s * s) * s; drop = depth * t / c                      # beam strength taken as proportional to sin(altitude)
        full += beam; seen += beam * (1 - min(1, max(0, (drop - gap) / height)))
    return C['diffuse'] + (1 - C['diffuse']) * (seen / full if full else 1)


def solar(zone, m, summer=False):
    """Gains through glass and walls less the radiation to the sky, for the whole month."""
    z = CLIMATE[zone]; h = DAYS[m] * 24 / 1000; W = C['windows']; total = 0
    for w in e.WINDOWS:
        depth = .57 - e.OUT + (1.5 if w['terrace'] else 0); F = overhang(w['side'], m, depth, 3.60 - w['z'][1], w['h'])
        if w['pergola']: F *= W['pergola']
        if summer and not w['pergola'] and not w['terrace']: F *= 1 - W['shutter_use'] * (1 - W['shutter'])
        total += W['fw'] * W['g'] * w['area'] * w['glass'] * F * z[KEY[w['side']]][m] * h - .5 * .04 * w['u'] * w['area'] * C['sky']['hr'] * C['sky']['dt'] * h
    for s, a in e.OPAQUE.items(): total += .04 * e.U_WALL * a * (C['sky']['absorption'] * z[KEY[s]][m] - .5 * C['sky']['hr'] * C['sky']['dt']) * h
    return total


# ---------------------------------------------------------------- losses
def transmission():
    G = e.garage()['b']; d = e.ENTRANCE; g = e.GARAGE_DOOR; J = junctions.table()
    rows = {'Външни стени': (e.WALL, e.U_WALL, 1), 'Прозорци и остъклени врати': (sum(w['area'] for w in e.WINDOWS), sum(w['area'] * w['u'] for w in e.WINDOWS) / sum(w['area'] for w in e.WINDOWS), 1),
            'Входна врата': (d['w'] * d['h'], C['door_entrance']['u'], 1), 'Таван под студения покрив': (e.AREA, e.U_CEILING, 1),
            'Стена към гаража, склада и котелното': (e.SHARED_AREA, e.u_value('wall_garage'), G), 'Врата към гаража': (g['w'] * g['h'], C['door_garage']['u'], G)}
    parts = {k: dict(area=a, u=u, b=b, h=a * u * b) for k, (a, u, b) in rows.items()}
    bridges = sum(v['psi'] * v['length'] for v in J.values())
    return parts, bridges, e.AREA * e.ground_u()


PARTS, H_BRIDGES, H_GROUND = transmission()
H_AIR = sum(p['h'] for p in PARTS.values()) + H_BRIDGES


def mean_u(reference=False):
    """Overall U of article 51; the reference takes the limits of tables 2 and 4 and the resistances of table 3."""
    floor = e.ground_u(); area = sum(p['area'] for p in PARTS.values()) + e.AREA
    if not reference: return (H_AIR + H_GROUND) / area
    g, r = e.lam('ground'), C['r_limits']; df = .25 + e.OUT + .02 + g * (.17 + r['floor'] + .04); floor = 2 * g / (math.pi * e.B + df) * math.log(math.pi * e.B / df + 1)
    ceil = 1 / (.10 + r['ceiling'] + .10 + e.AREA / e.attic()['loss']); lim = [e.EL['wall']['limit'], C['windows']['limit'], C['door_entrance']['limit'], ceil, e.EL['wall_garage']['limit'], C['door_garage']['limit']]
    return (sum(p['area'] * u * p['b'] for p, u in zip(PARTS.values(), lim)) + e.AREA * floor) / area


def ventilation(kind, summer=False):
    v = C['ventilation'][kind]
    if kind == 'natural': return .34 * v['n'] * e.AIR, v['fan']
    return .34 * (v['rate'] * (1 - (0 if summer else v['efficiency'])) + v['leakage'] * e.AIR), v['rate'] * v['fan']


def gains():
    """Mean inside heat gains, W."""
    p, L = C['people'], C['lighting']
    return p['count'] * p['sensible'] * p['presence'] + (sum(C['appliances'].values()) * C['appliance_heat'] + L['power'] * L['hours'] * e.FLOOR / 1000) / 8.76


def heating_share(zone, m):
    """Part of the month inside the heating season."""
    s, t = ([int(v) for v in x.split('.')] for x in CLIMATE[zone]['season']); n = m + 1
    if n == s[1]: return (DAYS[m] - s[0] + 1) / DAYS[m]
    if n == t[1]: return t[0] / DAYS[m]
    return float(n > s[1] or n < t[1])


def utilisation(g, a): return a / (a + 1) if abs(g - 1) < 1e-9 else (1 - g ** a) / (1 - g ** (a + 1))


def saturation(t): return 610.5 * math.exp((17.269 * t / (237.3 + t)) if t >= 0 else (21.875 * t / (265.5 + t)))
def moisture(t, rh): p = rh * saturation(t); return .622 * p / (101325 - p)


def demand(zone, vent):
    """Monthly heat and cold needed in the rooms."""
    z, I = CLIMATE[zone], C['indoor']; te = z['temp']; mean = float(np.mean(te)); Hv, fan = ventilation(vent); Hvs, _ = ventilation(vent, True); cap = C['capacity'] * e.FLOOR / 3600; heat, cold, rows = [], [], []
    for m in range(12):
        h = DAYS[m] * 24 / 1000; f = heating_share(zone, m)
        tr, ve = (H_AIR * (I['heating'] - te[m]) + H_GROUND * (I['heating'] - mean)) * h, Hv * (I['heating'] - te[m]) * h; g, s = gains() * h, solar(zone, m)
        a = 1 + cap / (H_AIR + H_GROUND + Hv) / 15; r = (g + s) / (tr + ve); eta = utilisation(r, a) if r > 0 else 1
        q = max(0, tr + ve - eta * (g + s)) * f; heat.append(q); rows.append(dict(tr=tr * f, ve=ve * f, gain=g * f, sun=s * f, eta=eta, q=q, f=f))
        if m not in SUMMER: cold.append((0, 0)); continue
        s = solar(zone, m, True); ht = (H_AIR * (I['cooling'] - te[m]) + H_GROUND * (I['cooling'] - mean) + Hvs * (I['cooling'] - te[m])) * h; a = 1 + cap / (H_AIR + H_GROUND + Hvs) / 15; y = (g + s) / ht if ht > 0 else 99
        eta = utilisation(1 / y, a) if y > 0 else 0
        sens = max(0, g + s - eta * ht); x = moisture(te[m], z['rh_may_sep'][m - 4] / 100); xi = moisture(I['cooling'], I['humidity'])
        damp = max(0, Hvs / .34 * 1.2 * (x - xi) + C['people']['count'] * C['people']['presence'] * C['people']['moisture']) * 2500 / 3.6 * h if sens > 0 else 0
        cold.append((sens, damp * min(1, sens / 300)))
    return dict(heat=heat, cold=cold, rows=rows, fan=fan)


# ---------------------------------------------------------------- systems
def interpolate(table, t):
    x = sorted(table); return float(np.interp(t, x, [table[v] for v in x])) if t <= x[-1] else table[x[-1]]


def hot_water():
    """Monthly heat for hot water with tank and circulation losses, and the part that is only the water."""
    w = C['hot_water']; q = w['litres'] * C['people']['count'] / 1000 * 1.161 * (w['hot'] - w['cold'])
    return [(q + w['tank_loss'] + w['circulation'] / 365) * d for d in DAYS], q * 365


def pv_profile(zone, m):
    """Mean day of the photovoltaic roof, kWh per quarter hour."""
    p = C['pv']; tilt = rad(p['slope']); I = CLIMATE[zone]['horizontal'][m] * 24 / 1000; hor = sum(s * s for _, s, _, _ in sun(m)); up = [0.] * 96
    for t, s, a, _ in sun(m):
        for x in p['arrays']:
            inc = max(0, s * math.cos(tilt) + math.sqrt(1 - s * s) * math.cos(a - rad(x['azimuth'])) * math.sin(tilt))
            up[int(t * 4)] += x['count'] * p['module'] * p['performance'] * I * ((1 - C['diffuse']) * inc * s / hor + C['diffuse'] * (1 + math.cos(tilt)) / 2 * s * s / hor)
    return up


KWP = C['pv']['module'] * sum(x['count'] for x in C['pv']['arrays'])


def load_profile(kind):
    """Share of the daily use in each quarter hour. Hot water is heated from 10 to 15 h, when the sun is up."""
    h = np.arange(96) / 4
    if kind == 'flat': w = np.ones(96)
    elif kind == 'heating': w = np.where((h >= 9) & (h < 17), 1.3, .85)
    elif kind == 'cooling': w = np.where((h >= 11) & (h < 20), 3., .4)
    elif kind == 'water': w = np.where((h >= 10) & (h < 15), 1., 0.)
    elif kind == 'lighting': w = np.where((h >= 17) | ((h >= 6) & (h < 8)), 1., 0.05)
    else: w = np.where((h >= 7) & (h < 23), 1., .3) + np.where((h >= 18) & (h < 21), 1., 0.)
    return w / w.sum()


SERVICES = ('heating', 'cooling', 'ventilation', 'water', 'lighting')
@functools.lru_cache(None)
def result(zone, key):
    v = next(x for x in C['variants'] if x['key'] == key); S, P = C['systems'], C['primary']; te = CLIMATE[zone]['temp']; D = demand(zone, v['vent']); chain = S['emission'][v['emission']] * S['distribution'] * S['control']; dhw, net = hot_water()
    use = {k: [0.] * 12 for k in (*SERVICES, 'appliances')}; ambient = fuel = 0; fuel_month = [0.] * 12
    for m in range(12):
        q = D['heat'][m] / chain; w = dhw[m]; f = D['rows'][m]['f']; hp = S['heat_pump']
        if v['heat'] == 'heat_pump':
            a, b = interpolate(hp['cop35'], te[m]) * hp['cycling'], interpolate(hp['cop55'], te[m]) * hp['cycling']; use['heating'][m] = q / a; use['water'][m] = w / b; ambient += q * (1 - 1 / a) + w * (1 - 1 / b)
        else:                                         # outside the heating season a log boiler rests and the tank is heated by electricity
            k = S[v['heat']]; summer = 1 - f if v['heat'] == 'wood' else 0; n = (q + w * (1 - summer) + k.get('standby', 0) * f * DAYS[m]) / k['efficiency']; fuel += n; fuel_month[m] = n; use['heating'][m] = q * k['electricity']; use['water'][m] = w * (1 - summer) * k['electricity'] + w * summer
        use['heating'][m] += S['pumps'] * f * DAYS[m] * .024; use['cooling'][m] = sum(D['cold'][m]) / S['control'] / hp['seer']
        use['ventilation'][m] = D['fan'] * DAYS[m] * .024; use['lighting'][m] = C['lighting']['power'] * C['lighting']['hours'] * e.FLOOR / 1000 * DAYS[m] / 365; use['appliances'][m] = sum(C['appliances'].values()) * DAYS[m] / 365
    made = own = own_services = 0; pv_month = []
    prof = {'heating': 'heating', 'cooling': 'cooling', 'ventilation': 'flat', 'water': 'water', 'lighting': 'lighting', 'appliances': 'appliances'}
    for m in range(12):
        if not v['pv']: pv_month.append((0, 0)); continue
        sun_day = np.array(pv_profile(zone, m)); loads = {k: use[k][m] / DAYS[m] * load_profile(prof[k]) for k in use}; load = sum(loads.values()); used = np.minimum(load, sun_day) * C['pv']['use']; share = used / np.maximum(load, 1e-12)
        made += sun_day.sum() * DAYS[m]; own += used.sum() * DAYS[m]; own_services += sum((loads[k] * share).sum() for k in SERVICES) * DAYS[m]; pv_month.append((sun_day.sum() * DAYS[m], used.sum() * DAYS[m]))
    total = {k: sum(x) for k, x in use.items()}; electricity = sum(total.values()); grid = electricity - own; services = sum(total[k] for k in SERVICES)
    fp = P.get(v['heat'], [0, 0, 0]); ren = lambda full: ((ambient if full else 0) + own_services + fuel * fp[1]) / (services + fuel * (1 if not fp[1] else fp[1]) + (ambient if full else 0))
    primary = grid * P['grid'][0] + fuel * fp[0]; ep = primary / e.AREA
    tot = grid * sum(P['grid'][:2]) + fuel * (fp[0] + fp[1]) + own + ambient
    return dict(zone=zone, variant=v, demand=D, use=use, total=total, electricity=electricity, grid=grid, fuel=fuel, fuel_month=fuel_month, ambient=ambient, made=made, own=own, own_services=own_services, pv_month=pv_month, services=services, dhw=sum(dhw), dhw_net=net,
                heat=sum(D['heat']), cold=sum(sum(c) for c in D['cold']), primary=primary, ep=ep, cls=next((k for k, x in C['classes'].items() if ep < x), 'G'), share=ren(True), share_strict=ren(False), rer=(own + ambient + fuel * fp[1] + grid * P['grid'][1]) / tot,
                co2=(grid * P['grid'][2] + fuel * fp[2]) / 1e6, scop=(sum(D['heat']) / chain / (total['heating'] - sum(S['pumps'] * r['f'] * DAYS[i] * .024 for i, r in enumerate(D['rows'])))) if v['heat'] == 'heat_pump' else None)


def heat_load(zone, vent):
    """Design heat loss, W, at the outside design temperature of the zone."""
    I, z = C['indoor']['heating'], CLIMATE[zone]; dt = I - z['design']; Hv = ventilation(vent)[0]
    return dict(air=H_AIR * dt, ground=H_GROUND * (I - float(np.mean(z['temp']))), vent=Hv * dt, total=(H_AIR + Hv) * dt + H_GROUND * (I - float(np.mean(z['temp']))))


BASE = C['variants'][0]['key']
WORST = max(CLIMATE, key=lambda z: result(z, BASE)['ep'])

if __name__ == '__main__':
    for k, p in PARTS.items(): print(f"{k:40s} {p['area']:7.1f} {p['u']:.3f} {p['b']:.2f} {p['h']:6.1f}")
    print('мостове', H_BRIDGES, 'земя', H_GROUND, 'въздух', H_AIR, 'Uоб', mean_u(), mean_u(True), 'вент', ventilation('recovery'), ventilation('natural'), 'печалби W', gains())
    print('най-лоша зона', WORST)
    for x in C['variants']:
        for z in (CLIMATE if x['key'] == BASE else [WORST]):
            r = result(z, x['key']); print(f"{x['key']:11s} з{z} Qh {r['heat']:6.0f} Qc {r['cold']:5.0f} ел {r['electricity']:6.0f} гор {r['fuel']:6.0f} PV {r['made']:5.0f}/{r['own']:5.0f} EP {r['ep']:5.1f} {r['cls']} ВИ {r['share']:.2f} строго {r['share_strict']:.2f} RER {r['rer']:.2f} CO2 {r['co2']:.2f} SCOP {r['scop'] and round(r['scop'], 2)} P {heat_load(z, x['vent'])['total']:.0f}")
    r = result(WORST, BASE); print({k: round(v) for k, v in r['total'].items()}, 'БГВ', r['dhw'], r['dhw_net'])
    for m, x in enumerate(r['demand']['rows']): print(MONTHS[m], {k: round(float(v), 2) for k, v in x.items()}, [round(float(c)) for c in r['demand']['cold'][m]], [round(float(c)) for c in r['pv_month'][m]])
