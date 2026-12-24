"""python check.py PLAN.dxf OUT: geometry against the architectural plan, every design check, bill against the drawings."""
import sys
from pathlib import Path

import ezdxf
from openpyxl import load_workbook
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import boq
import model as m
import roof

bad = 0
def ok(name, cond, info=''):
    global bad; bad += not cond; print('OK  ' if cond else 'FAIL', name, info)


plan, out = sys.argv[1], Path(sys.argv[2]); d = ezdxf.readfile(plan); rings = [Polygon([p[:2] for p in e.get_points()]) for e in d.modelspace().query('LWPOLYLINE[layer=="WALLS"]')]; rings.sort(key=lambda r: -r.area); arch = Polygon()
for r in rings: arch = arch.symmetric_difference(r)
P = m.PLAN; B = lambda k: unary_union([box(*r[:4]) for r in P[k]]); ours = unary_union([B('walls25'), B('walls12')]).difference(unary_union([B('openings25'), B('openings12')])).union(unary_union([box(*c) for c in P['columns'] if c[0] == 372.5 or c[:2] == [1050, -30]]))
diff = ours.symmetric_difference(arch).area / 1e4; ok('стени и отвори съвпадат с плана', diff < .02, f'разлика {diff:.4f} м² от {arch.area / 1e4:.2f} м²')
ok('застроена площ 329,35 м²', abs(m.OUTLINE.area - 329.35) < .01, f'{m.OUTLINE.area:.2f}'); ok('колоните са в стените', m.COL_AREA.difference(m.WALL_AREA).area < .125 + .0625 + 1e-6); ok('колоните не влизат в отвори', m.COL_AREA.intersection(unary_union([m.B_(o[0]) for o in m.OPEN])).area < 1e-6)
ok('колони от двете страни на отвори над 1,5 м²', all(m.COL_AREA.intersection(m.B_(o[0]).buffer(.155)).area > .01 and sum(1 for c in m.COLS if m.B_(c).distance(m.B_(o[0])) < .21) >= 2 for o in m.OPEN if m.OPEN_W(o) * (o[2] - o[1]) > 1.5))
for a in m.AXES:
    v = abs(a[0] - a[2]) < 1e-9; t = sorted({round(((c[1] + c[3]) if v else (c[0] + c[2])) / 2, 3) for c in m.COLS if abs(((c[0] + c[2]) if v else (c[1] + c[3])) / 2 - (a[0] if v else a[1])) < .13 and (a[1] if v else a[0]) - .2 < ((c[1] + c[3]) if v else (c[0] + c[2])) / 2 < (a[3] if v else a[2]) + .2}); g = max((y - x for x, y in zip(t, t[1:])), default=9)
    if g > 5: ok(f'колони през до 5 м, ос {a}', False, g)
ok('било +6,44', abs(m.LV['slab_top'] + roof.RISE * roof.R['slope'] - 6.44) < .005)
ok('равновесие на плочата', all(abs(s['f'].reshape(-1, 3)[:, 0].sum() + s['r'].reshape(-1, 3)[:, 0].sum()) < 1 for s in m.S.values()))
for k, v in m.SLAB.items(): ok('плоча ' + k, v[0] <= 1, f'{v[0]:.2f}')
ok('прогиб', m.DEFL['w'] < m.DEFL['lim']); A = lambda t: t[0] * m.A1[t[1]]
for n, (t, b) in m.STEEL.items(): v = m.BEAM[n]; ok('греда ' + n, A(t) >= max(v['At'], v['Amin']) and A(b) >= max(v['As'], v['Amin']) and v['V'] <= v['VRds'])
for n, v in m.BEAM.items():
    if n[0] == 'П' and (v['At'] > 308 or v['As'] > 308): k, dd, *_ = m.BELT_EXTRA.get(n, (0, 8)); ok('пояс ' + n, v['As'] <= 308 and v['At'] <= 308 + k * m.A1[dd], f'{v["At"]:.0f}')
for n, v in m.HAND.items(): ok('ръчна сверка ' + n, v['M'] <= v['MRd'], f'{v["M"]:.0f} / {v["MRd"]:.0f} kNm')
ok('край на конзолата', m.TIP['w'] <= m.TIP['lim'], f'{m.TIP["w"]:.1f} / {m.TIP["lim"]:.1f} мм')
s = m.SEIS; ok('земетръс', s['ag_max'] >= s['ag'] and s['uV'] <= 4 / 3, f'uV {s["uV"]:.2f}, ag_max {s["ag_max"]:.2f}'); ok('стени, вертикално', max(x['uN'] for x in m.SEG) < 1); ok('почва', m.PMAX[1] <= m.Q['soil_resistance'], f'{m.PMAX[1]:.0f}'); ok('фундаменти', all(p['p'] <= m.Q['soil_resistance'] and 754 >= max(p['As'], p['Asmin']) for p in m.PADS.values()))
for k, v in roof.TIMBER.items(): ok('дърво ' + k, v['u'] <= 1, f'{v["u"]:.2f}')
wb = load_workbook(out / 'KSS-house-structure.xlsx'); ws = wb['КСС']; t = 0; kg = round(sum(r['kg'] for r in m.ROWS) * 1.03)
for r in ws.iter_rows(min_row=6, values_only=True):
    if r[4]: t += round((kg if isinstance(r[3], str) else r[3]) * r[4], 2)
ok('сбор на КСС', abs(t - boq.total()) < 1, f'{t:.0f} EUR без ДДС'); names = [p.stem for p in out.glob('K*-*.dxf')]; ok('9 листа', len(names) == 9)
for n in names: ok('DXF ' + n, not ezdxf.readfile(out / f'{n}.dxf').audit().has_errors)
print('ГРЕШКИ:', bad); sys.exit(bool(bad))
