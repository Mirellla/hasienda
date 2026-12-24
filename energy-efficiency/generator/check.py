"""Checks of the model against the norm, against hand calculations and against the plan. Stops on the first failure."""
import math

import numpy as np

import balance as b
import envelope as e
import junctions as j
import moisture

C, LAST = e.C, []


def ok(name, good, text):
    assert good, f'{name}: {text}'
    LAST.append((name, text)); print('OK ', name, '–', text)


def run():
    built = sum(e.metres(C['boundary'][k]).area for k in ('heated', 'garage'))
    ok('Площ', abs(built - 329.35) < 1, f'отопляема и неотопляема част {built:.2f} м² по зидария; застроената площ в плана е 329,35 м²')
    rooms = 15.40 + 20.90 + 3.19 + 2.66 + 48.60 + 14.05 + 6.08 + 12.62 + 7.50 + 29.65 + 5.55 + 24.50 + 23.87
    ok('Светла площ', abs(rooms - e.FLOOR) < 1, f'модел {e.FLOOR:.2f} м², сбор на стаите в плана {rooms:.2f} м²')
    s = [(-.27, 0, -.25, 1, 'plaster_in'), (-.25, 0, 0, 1, 'brick'), (0, 0, .12, 1, 'eps_wall'), (.12, 0, .127, 1, 'render')]
    f, t = j.solve([-.5, .4], [0, 1], s, [(-.5, 0, -.27, 1, 1, 'in'), (.127, 0, .4, 1, 0, 'out')]); u = 1 / (.17 + e.resistance('wall'))
    ok('Двумерен модел', abs(f - u) < 1e-6, f'права стена {f:.4f}, формула {u:.4f} W/(m²K)')
    for z, x in b.CLIMATE.items():
        n = [b.heating_share(z, m) * b.DAYS[m] for m in range(12)]; dd = sum(d * (19 - t) for d, t in zip(n, x['temp']))
        ok(f'Денградуси, зона {z}', abs(dd / x['degree_days'] - 1) < .12, f'по месечните температури {dd:.0f}, в таблицата {x["degree_days"]}')
    for k in ('wall', 'wall_concrete', 'wall_garage'): ok(C['elements'][k]['name'], e.u_value(k) <= C['elements'][k]['limit'], f'U = {e.u_value(k):.3f} ≤ {C["elements"][k]["limit"]}')
    for k, lim in C['r_limits'].items(): ok(C['elements'][k]['name'], e.resistance(k) >= lim, f'R = {e.resistance(k):.2f} ≥ {lim}')
    ok('Прозорци', max(w['u'] for w in e.WINDOWS) <= C['windows']['limit'], f'най-високо Uw = {max(w["u"] for w in e.WINDOWS):.2f} ≤ {C["windows"]["limit"]}')
    ok('Обобщен коефициент', b.mean_u() <= b.mean_u(True), f'{b.mean_u():.3f} ≤ {b.mean_u(True):.3f}')
    for z in b.CLIMATE:
        r = b.result(z, b.BASE); ok(f'Клас, зона {z}', r['cls'] == 'A' and r['share'] >= C['renewable_min'], f'EP = {r["ep"]:.1f}, клас {r["cls"]}, ВИ {r["share"] * 100:.0f} %')
        for m in range(12): assert r['pv_month'][m][1] <= r['pv_month'][m][0] + 1e-9
        assert abs(r['electricity'] - r['own'] - r['grid']) < 1e-6
    r, z = b.result(b.WORST, b.BASE), b.CLIMATE[b.WORST]; rows = r['demand']['rows']; H = b.H_AIR + b.ventilation(b.C['variants'][0]['vent'])[0]
    days = sum(x['f'] * d for x, d in zip(rows, b.DAYS)); hand = (H * (z['degree_days'] + days) + b.H_GROUND * (20 - np.mean(z['temp'])) * days) * .024; model = sum(x['tr'] + x['ve'] for x in rows)
    ok('Загуби на ръка', abs(hand / model - 1) < .06, f'по денградуси {hand:.0f} kWh, по месеци {model:.0f} kWh')
    dew = 237.3 / (17.269 / math.log(C['indoor']['humidity'] * b.saturation(20) / 610.5) - 1); cold = min(x['design'] for x in b.CLIMATE.values()); low = min(20 - (20 - cold) * (1 - v['f']) for v in j.table().values())
    ok('Оросяване по вътрешните повърхности', low > dew, f'най-студено място {low:.1f} °C при {cold:.0f} °C навън, оросяване {dew:.1f} °C')
    for k, v in moisture.RESULT.items(): ok('Влага: ' + C['elements'][k]['name'], v['dry'] >= v['wet'], f'навлажняване {v["wet"]:.0f} g/m², възможно съхнене {v["dry"]:.0f} g/m²' if v['wet'] else 'без кондензация')
    return LAST


if __name__ == '__main__': run(); print('Всички проверки минават:', len(LAST))
