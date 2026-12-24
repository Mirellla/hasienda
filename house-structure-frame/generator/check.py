"""python check.py PLAN.dxf OUT: geometry against the architectural plan and every design check."""
import sys
from pathlib import Path

import ezdxf

from bars import *

bad = 0
def ok(name, cond, info=''):
    global bad; bad += not cond; print('OK  ' if cond else 'FAIL', name, info)


plan, out = sys.argv[1], Path(sys.argv[2]); rings = sorted((Polygon([p[:2] for p in e.get_points()]) for e in ezdxf.readfile(plan).modelspace().query('LWPOLYLINE[layer=="WALLS"]')), key=lambda r: -r.area); arch = Polygon()
for r in rings: arch = arch.symmetric_difference(r)
raw = lambda k: unary_union([box(*r[:4]) for r in roof.PLAN[k]]); holes = unary_union([raw('openings25'), raw('openings12')]); ours = raw('walls25').union(raw('walls12')).difference(holes).union(unary_union([box(*c) for c in roof.PLAN['columns']])); solid = unary_union([box(*r) for r in [*G['walls'].values(), *G['columns'].values()]])
ok('зидове и отвори като в плана', (d := ours.symmetric_difference(arch).area / 1e4) < .02, f'разлика {d:.4f} м²'); ok('шайби и колони лежат в зидовете и пилоните', (d := solid.difference(arch.buffer(.1)).area / 1e4) < 1e-3, f'извън тях {d:.4f} м²')
bm = unary_union([LineString([l[:2], l[2:]]).buffer(.126, cap_style='square') for l in LINES.values()]); ok('греда по всеки зид 25 см без отбелязания', (d := MAS_AREA.difference(LOOSE_AREA).difference(bm).area) < .01, f'непокрит зид {d:.4f} м²'); ok('рандбалка под всеки зид 25 см', MAS_AREA.difference(LOOSE_AREA).difference(GBA.union(VERT).buffer(.002)).area < .01)
ok('фундаментите не се застъпват', all(B_(a).intersection(B_(b)).area < 1e-9 for i, a in enumerate(FOOT.values()) for b in list(FOOT.values())[:i])); ok('всеки елемент стъпва на фундамента си', all(B_(FOOT[n]).contains(B_(EL[n])) for n in EL))
for c, s in S.items(): f, r = s['f'].reshape(-1, 3)[:, 0].sum(), s['r'].reshape(-1, 3)[:, 0].sum(); ok('равновесие ' + c, abs(f + r) < 1, f'товар {f:.0f} kN, опори {-r:.0f} kN')
U = lambda D: max(((v['u'], n) for n, v in D.items()))
for t, D in (('греди', TB), ('рандбалки', RB), ('шайби', WD), ('колони', CD), ('фундаменти', FD)): u, n = U(D); ok(t, u <= 1, f'най-много {u:.3f} при {n}')
ok('срязване в гредите', all(r['V'] <= r['VRd'] for D in (TB, RB) for v in D.values() for r in v['rows'])); ok('срязване в средата, стремена през 15', all(r['V'] <= r['VRd'] / 1.5 for D in (TB, RB) for v in D.values() for r in v['rows'] if r['mid'] == .15))
for k, v in SLABU.items(): ok('плоча ' + k, v <= 1, f'{v:.2f}')
ok('плоча, горе: армировка или неармиран бетон', not OVER, f'извън зоните до {BARE:.1f} от {PLAIN:.1f} kNm/m {OVER}'); ok('полетата покриват плочата', abs(sum((r[2] - r[0]) * (r[3] - r[1]) for r in PAN.values()) - unary_union([B_(r) for r in PAN.values()]).area) < 1e-6 and SLAB.difference(unary_union([B_(r) for r in PAN.values()]).buffer(.126, join_style='mitre')).area < .01); ok('минимална армировка', min(RHO(b) for f in FIELD.values() for b in f['bars']) >= ASMIN, f'{ASMIN:.0f} mm²/m'); ok('прогиб', DEFL['w'] < DEFL['lim'], f'{DEFL["w"]:.1f} / {DEFL["lim"]:.1f} мм'); ok('шайбите поемат над 65 %', min(GL['share']) >= .65, f'{GL["share"][0]:.2f} / {GL["share"][1]:.2f}'); ok('междуетажно преместване', GL['drift'] <= GL['lim'], f'{GL["drift"] * 100:.2f} %'); ok('плъзгане', GL['slide'] >= 1, f'{GL["slide"]:.2f}'); ok('ефекти от втори ред', GL['theta'] < .1, f'{GL["theta"]:.3f}')
ok('пръти до 12 м', max(r['l'] for r in ROWS) <= 12); names = sorted(p.stem for p in out.glob('KR*.dxf')); ok('11 листа', len(names) == 11)
for n in names: ok('DXF ' + n, not ezdxf.readfile(out / f'{n}.dxf').audit().has_errors)
print('ГРЕШКИ:', bad); sys.exit(bool(bad))
