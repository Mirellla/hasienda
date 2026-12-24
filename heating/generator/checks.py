"""Checks of the heating model against the norm, the plan and hand calculations. Stops on the first failure."""
import itertools
import math

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

import model as m
import sheets

e, C, R, B, F, V, LAST = m.e, m.C, m.R, m.B, m.F, m.V, []


def ok(name, good, text):
    assert good, f'{name}: {text}'
    LAST.append((name, text)); print('OK ', name, '–', text)


def run():
    v, ch, pl, c = m.vessel(), m.chimney(), m.plant(), m.CIRCUIT; extra = sum(x['extra'] for x in m.ROOMS.values())
    ok('Сбор по стаи', abs(m.LOAD - extra - m.BASE_LOAD) < 5, f'стаите без добавката за баните {m.LOAD - extra:.0f} W, цялата къща {m.BASE_LOAD:.0f} W')
    ok('Площ', abs(sum(x['area'] for x in m.ROOMS.values()) - e.FLOOR) < .01, f'{e.FLOOR:.1f} м²')
    ok('Подаваща температура', C['supply'] <= 60, f'{C["supply"]:.0f} °C ≤ 60 °C')
    ok('Радиатори', all(r['given'] >= r['need'] for r in m.RADIATORS), f'най-малък запас {min(r["given"] / r["need"] for r in m.RADIATORS) * 100 - 100:.0f} %')
    log = lambda a, b: (a - b) / math.log(a / b); w = 1216 * (log(35, 25) / log(55, 45)) ** C['radiator']['exponent']
    ok('Пресмятане на отдаването', abs(w / 616 - 1) < .03, f'тип 22/400 при 55/45/20: {w:.0f} W/м, в каталога 616 W/м')
    walls = unary_union(e.WALLS25 + e.WALLS12).difference(unary_union([box(*[q / 100 for q in o[:4]]) for o in e.PLAN['openings25'] + e.PLAN['openings12']]))
    for r in m.RADIATORS:
        q = sheets.body(r); under = [w for w in e.WINDOWS if w['rect'].buffer(.3).intersects(q) and w['z'][0] < 2]
        assert m.ROOMS[r['room']]['poly'].contains(q), r['id']; assert not under or r['top'] <= under[0]['z'][0] + 1e-6, (r['id'], r['top'])
        line = LineString([C['manifolds'][r['from']]['at'], *r['via'], r['at']]); assert line.intersection(walls.buffer(-.01)).length < .01, (r['id'], 'тръбата минава през стена')
    ok('Места на радиаторите', True, 'всички са в стаята си и под перваза, а тръбите минават само през врати')
    speed = max([r['v'] for r in m.RADIATORS] + [x['v'] for x in c['rows'].values()] + [c['v'], pl['v']]); ok('Скорост на водата', speed <= 1, f'най-много {speed:.2f} m/s ≤ 1,0 m/s')
    ok('Мощност на котела', B['power'] * 24 / 1000 * .75 >= pl['day'], f'{pl["day"]:.0f} kWh в най-студения ден, {pl["fires"]:.1f} зареждания')
    ok('Буферен съд', F['volume'] >= max(pl['norm'], pl['per_kw'], pl['per_chamber']), f'{F["volume"]} л ≥ {max(pl["norm"], pl["per_kw"], pl["per_chamber"]):.0f} л')
    ok('Обем на отворения съд', v['usable'] >= v['need'] and v['volume'] >= v['rule'], f'полезни {v["usable"]:.0f} л ≥ {v["need"]:.0f} л, общо {v["volume"]:.0f} л ≥ {v["rule"]:.0f} л')
    ok('Ниво на водата', v['cold'] > max(v['top_radiator'], v['buffer_top'], R['high_pipe']) + .3 and v['hot'] < v['over'], f'студена +{v["cold"]:.2f}, топла +{v["hot"]:.2f}, преливник +{v["over"]:.2f}; най-висока тръба +{R["high_pipe"]:.2f}')
    ok('Предпазни тръби', C['safety']['min'] >= max(v['raw']) and C['pipes']['safety']['di'] >= C['safety']['min'], f'нужни {v["raw"][0]:.1f} и {v["raw"][1]:.1f} mm, приети DN {C["safety"]["min"]}')
    ok('Помпа на връщането', C['loading_head'] < v['middle'] - v['top_radiator'] and pl['boiler_dp'] / 9810 < C['loading_head'], f'напор {C["loading_head"]} м < {v["middle"] - v["top_radiator"]:.2f} м; нужни {pl["boiler_dp"] / 9810:.2f} м')
    ok('Тяга', ch['have'] >= ch['need'], f'има {ch["have"]:.1f} Pa ≥ {ch["need"]:.1f} Pa при +{C["chimney"]["outside"]} °C навън'); weak = m.chimney(None, 150); ok('Тяга при 150 °C димни газове', weak['have'] >= weak['need'], f'{weak["have"]:.1f} Pa')
    ok('Димоотвод', C['chimney']['connector'] <= ch['H'] / 3, f'{C["chimney"]["connector"]} м ≤ {ch["H"] / 3:.2f} м'); ok('Въздух за горене', m.AIR['duct'] >= m.AIR['need'], f'{m.AIR["duct"]:.0f} см² ≥ {m.AIR["need"]:.0f} см²')
    x, y = R['boiler']; bw, bd, _ = B['size']; room = box(*R['box']).difference(box(*R['niche'])); parts = {'котел': box(x, y, x + bw, y + bd), 'буферен съд': Point(R['buffer']).buffer(F['diameter'] / 2 + F['insulation']), 'бойлер': Point(R['dhw']).buffer(C['dhw']['diameter'] / 2)}
    assert all(room.buffer(1e-3).contains(q) for q in parts.values()) and all(a.distance(b) > .02 for a, b in itertools.combinations(parts.values(), 2))
    side, front = parts['котел'].distance(LineString([(R['box'][2], 7), (R['box'][2], 10.6)])), parts['котел'].distance(parts['бойлер'])
    ok('Място в котелното', side >= B['side'] and front >= 1, f'котел до стената {side:.2f} м, пред котела {front:.2f} м, котел до буферния съд {parts["котел"].distance(parts["буферен съд"]):.2f} м')
    r = m.b.result(m.b.WORST, m.b.BASE); ok('Връзка с енергийната част', r['variant']['heat'] == 'wood' and r['cls'] == 'A', f'проектен вариант с котел на дърва, клас {r["cls"]}')
    return LAST


if __name__ == '__main__': run(); print('Всички проверки минават:', len(LAST))
