"""Class and energy when one assumption changes. Each row runs the whole model on an altered copy of config.yaml."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
ROWS = [('Проектно решение', []),
        ('Стени с 10 см EPS', [('[eps_wall, 0.12]', '[eps_wall, 0.10]')]), ('Стени с 14 см EPS', [('[eps_wall, 0.12]', '[eps_wall, 0.14]')]), ('Стени с 16 см EPS', [('[eps_wall, 0.12]', '[eps_wall, 0.16]')]),
        ('Таван с 20 см вата', [('[wool_attic, 0.25]', '[wool_attic, 0.20]')]), ('Таван с 30 см вата', [('[wool_attic, 0.25]', '[wool_attic, 0.30]')]),
        ('Под с 15 см EPS', [('[eps_floor, 0.10]', '[eps_floor, 0.15]')]), ('Двоен стъклопакет, Ug = 1,1', [('ug: 0.60', 'ug: 1.10'), ('g: 0.50 ', 'g: 0.60 ')]),
        ('Въздухообмен 0,8 вместо 0,5 на час', [('{n: 0.50', '{n: 0.80')]), ('Въздухообмен 1,0 на час, неуплътнена къща', [('{n: 0.50', '{n: 1.00')]),
        ('22 °C вместо 20 °C', [('heating: 20.0', 'heating: 22.0')]), ('Шестима обитатели', [('count: 4', 'count: 6')]), ('Котел с к.п.д. 0,75 вместо 0,85', [('wood: {efficiency: 0.85', 'wood: {efficiency: 0.75')]),
        ('Без щори през лятото', [('shutter_use: 0.70', 'shutter_use: 0.0')])]
RUN = '''import json, balance as b
r = b.result(b.WORST, b.BASE); L = max(b.heat_load(z, b.C['variants'][0]['vent'])['total'] for z in b.CLIMATE)
print(json.dumps(dict(u=[b.e.U_WALL, b.e.U_CEILING, b.e.ground_u()], heat=r['heat'], cold=max(b.result(z, b.BASE)['cold'] for z in b.CLIMATE), electricity=r['electricity'], ep=r['ep'], cls=r['cls'], share=r['share'], load=L)))'''


def run():
    base = (HERE / 'config.yaml').read_text(); out = []
    for name, changes in ROWS:
        text = base
        for a, b in changes:
            assert a in text, f'{name}: {a} is not in config.yaml'
            text = text.replace(a, b)
        with tempfile.NamedTemporaryFile('w', suffix='.yaml') as f:
            f.write(text); f.flush(); r = subprocess.run([sys.executable, '-c', RUN], cwd=HERE, env={**os.environ, 'EE_CONFIG': f.name}, capture_output=True, text=True, check=True)
        out.append((name, json.loads(r.stdout)))
    return out


if __name__ == '__main__':
    for n, r in run(): print(f"{n:45s} U {r['u'][0]:.3f} {r['u'][1]:.3f} {r['u'][2]:.3f} Qh {r['heat']:6.0f} Qc {r['cold']:5.0f} ел {r['electricity']:6.0f} EP {r['ep']:5.1f} {r['cls']} ВИ {r['share']:.2f} P {r['load']:.0f}")
