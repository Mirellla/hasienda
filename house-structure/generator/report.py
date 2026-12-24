"""Design note with loads and checks, PDF A4."""
import io
import math
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pymupdf

import model as m
import roof
import slab
from draw import num

C, Q, L = m.C, m.Q, roof.L
pc = lambda v: f'{v * 100:.0f} %'


def maps():
    f, ax = plt.subplots(1, 4, figsize=(15, 4.7), dpi=150); X, Y = np.meshgrid(slab.P.xs, slab.P.ys, indexing='ij'); plt.rcParams['font.family'] = 'DejaVu Sans'
    for a, i, t in zip(ax, range(4), ('Долу, пръти по X', 'Долу, пръти по Y', 'Горе, пръти по X', 'Горе, пръти по Y')):
        Z = np.full((len(slab.P.xs) - 1, len(slab.P.ys) - 1), np.nan)
        for e, d in slab.DES.items(): Z[e] = d[i]
        c = a.pcolormesh(X, Y, Z, cmap='Blues' if i > 1 else 'Reds', vmin=0, vmax=24 if i < 2 else 45); f.colorbar(c, ax=a, fraction=.055, pad=.03); a.set_title(t, fontsize=11); a.set_aspect('equal'); a.set_xticks([]); a.set_yticks([]); a.set_frame_on(False)
        for w in slab.WALLS: a.add_patch(plt.Rectangle((w[0], w[1]), w[2] - w[0], w[3] - w[1], fill=False, ec='#333', lw=.6))
    f.tight_layout(); b = io.BytesIO(); f.savefig(b); plt.close(f); return b.getvalue()


def table(rows, w=None):
    td = lambda t, c, k: f'<{t}{f" width={w[k]}" if w else ""}>{c}</{t}>'
    return '<table>' + ''.join('<tr>' + ''.join(td('th' if i == 0 else 'td', c, k) for k, c in enumerate(r)) + '</tr>' for i, r in enumerate(rows)) + '</table>'


def html():
    s, p, B, T = m.SEIS, m.PADS, m.BEAM, roof.TIMBER; g1 = slab.H * 25; q_uls = 1.35 * (g1 + Q['slab_finish'] + L['g']) + 1.05 * Q['attic'] + 1.5 * L['s']; sw = [x for x in m.SEG if x['shear']]; worst = max(sw, key=lambda x: x['uV']); un = max(m.SEG, key=lambda x: x['uN'])
    ax = 'по посока север-юг' if worst['vert'] else 'по посока изток-запад'; fs = lambda c: sum(-v for v in slab.S[c]['r'].reshape(-1, 3)[:, 0]); span = 5.62; U = roof.uplift(); soil = m.PMAX[1]; topmax = max(m.SLAB['top x'][0], m.SLAB['top y'][0]); botmax = max(m.SLAB['bottom x'][0], m.SLAB['bottom y'][0])
    lt = max(r['l'] for r in m.ROWS); o = []
    hall = max(d[3] for e, d in slab.DES.items() if 9 < slab.CENTRE[e][0] < 15 and .12 < slab.CENTRE[e][1] - 7.375 < .3)
    mid = max(d[1] for e, d in slab.DES.items() if 9 < slab.CENTRE[e][0] < 15 and 9 < slab.CENTRE[e][1] < 12) / 1.1
    o.append(f'''<h1>Обяснителна записка и изчисления</h1><p class=sub>Част „Конструктивна“. Едноетажна къща, УПИ 1.43. Декември 2026, по разпределение v23.</p>
<p class=box><b>Документът е за проверка.</b> Проектът става валиден за разрешение и строеж след подпис и печат на конструктор с пълна проектантска правоспособност (КИИП) и на лице за технически контрол. Три неща не са известни и са приети: населеното място, почвата и наклонът на терена.</p>
<h2>1. Сграда и коти</h2>''')
    o.append(table([('Показател', 'Стойност'), ('Застроена площ', '329,35 м², с терасата и верандата 369,23 м²'), ('Терен / под гараж / под къща', '±0,00 / +0,26 / +0,60'), ('Плоча, долен и горен ръб', '+3,60 / +3,80, долен ръб на гредите +3,40'), ('Било / комини', '+6,44 / +6,94, наклон на покрива 33 %'), ('Дъно на основите', '−1,00, под дълбочината на замръзване 0,80 до 1,00 м')], ('40%', '60%')))
    o.append(f'''<h2>2. Конструктивна система</h2>
<p>Носещи стени от зидария 25 см, обрамчени със стоманобетонни колони и пояс (EN 1998-1, глава 9). Неармирана носеща зидария не се допуска в България (БДС EN 1998-1/NA, т. NA.2.44). Таванът е монолитна плоча 20 см върху стените, пояса и седем греди 25/40. Покривът е дървен и стъпва на стойки върху плочата. Основите са ивични, със стоманобетонна основна стена 25 см.</p>
<ul><li>{m.QTY["n_col"]} колони: в ъгли, пресичания, през до 5 м и от двете страни на отвори над 1,5 м².</li><li>Преградните стени 12 см не носят и не участват в изчислението.</li><li>Плочата излиза 50 см като стреха и до 2,30 м като конзола над площадката при кабинета.</li><li>Таваните на хола, спалнята, детската и кабинета са без греди. Над терасата плочата стъпва и на Г13.</li></ul>
<h2>3. Материали</h2>''')
    o.append(table([('Материал', 'Клас', 'Изчислителна стойност'), ('Бетон', 'C25/30, подложен C12/15', 'fcd = 16,7 MPa'), ('Армировка', 'B500B', 'fyd = 435 MPa'), ('Зидария', f'блокове fb ≥ {C["masonry"]["fb"]} MPa, разтвор М{C["masonry"]["fm"]}, пълни фуги', f'fk = {num(m.fk)} MPa, fd = {num(m.fd)} MPa, fvk0 = {num(C["masonry"]["fvk0"])} MPa'), ('Дървесина', 'C24, клас на експлоатация 2', 'fm,d = 16,6 MPa')], ('20%', '45%', '35%')))
    o.append(f'<p>При ag ≥ 0,2g блокове от група 2 (25 до 45 % кухини) се допускат само с изпитване на зидарията (т. NA.2.40). Без изпитване се ползват блокове от група 1.</p><h2>4. Натоварвания</h2><p>Мястото на имота не е записано в документите. Приети са най-високите стойности за градовете в страната, за да важи проектът навсякъде, освен в планински места и в зоната с ag = 0,32g.</p>')
    o.append(table([('Въздействие', 'Стойност', 'Откъде е'), ('Плоча и покрития', f'{num(g1)} + {num(Q["slab_finish"])} kN/m²', '20 см бетон, изолация, мазилка'), ('Покрив', f'{num(L["g"])} kN/m² в план', 'керемиди, обшивка, дърво'), ('Подпокривно пространство', f'{num(Q["attic"])} kN/m²', 'достъп само за поддръжка'), ('Сняг', f'sk = {num(Q["sk"])}, на покрива {num(L["s"])} kN/m²', 'Силистра; стойност от вторичен източник, да се свери с NA.F.1'), ('Вятър', f'qb,0 = {num(Q["wind_qb"])}, qp = {num(L["qp"])} kN/m²', 'Сливен, таблица NA.G'), ('Земетръс', f'ag = {num(Q["seismic_ag"])}g, S = {num(Q["seismic_soil"], 1)}, q = {num(Q["seismic_q"], 1)}, γI = 1,0', 'таблици NA.3.2, NA.9.1'), ('Почва', f'{Q["soil_resistance"]} kPa', 'прието до геоложки доклад')], ('24%', '40%', '36%')))
    o.append(f'''<h2>5. Плоча</h2><p>Изчислена е по метода на крайните елементи с мрежа 25 см. Стените са линейни опори с прекъсвания при отворите. Поясите и гредите са включени с коравината си, а покривът натоварва плочата през {len(roof.POSTS)} стойки и леглото. Моментите в полето са увеличени с 10 % за товар през поле.</p><img src="maps.png" width="510"><p class=sub>Изчислителни моменти, kNm на метър. Червено: опън долу. Синьо: опън горе.</p>''')
    o.append(table([('Проверка', 'Момент', 'Вложено', 'Използване')] + [(n, f'{num(m.SLAB[k][2], 1)} kNm/m', f'{m.SLAB[k][3]:.0f} mm²/m', pc(m.SLAB[k][0])) for n, k in (('Долна по X', 'bottom x'), ('Долна по Y', 'bottom y'), ('Горна по X', 'top x'), ('Горна по Y', 'top y'))] + [('Прогиб с пълзене', f'{num(m.DEFL["w"], 1)} мм', f'допустим {num(m.DEFL["lim"], 0)} мм', pc(m.DEFL['w'] / m.DEFL['lim'])), ('Край на конзолата, напукана', f'{num(m.TIP["w"], 1)} мм', f'допустим {num(m.TIP["lim"], 0)} мм', pc(m.TIP['w'] / m.TIP['lim']))], ('30%', '24%', '26%', '20%')))
    o.append(f'''<p><b>Ръчна сверка.</b> Изчислителният товар е {num(q_uls, 1)} kN/m². За ивица в хола с отвор {num(span)} м моментът над опората е q·l²/12 = {num(q_uls * span ** 2 / 12, 1)} kNm/m, а в полето между q·l²/24 = {num(q_uls * span ** 2 / 24, 1)} и q·l²/10 = {num(q_uls * span ** 2 / 10, 1)}. Моделът дава {num(hall, 1)} при ръба на стената по ос Г и {num(mid, 1)} в полето. Сборът на опорните реакции е {fs("uls"):.0f} kN и е равен на товара.</p><h2>6. Греди</h2>''')
    rows = [('Греда', 'M поле/опора, kNm', 'V, kN', 'Нужно, mm²', 'Вложено, mm²', 'Срязване')]
    for n in m.BEAMS: v, (t, b) = B[n], m.STEEL[n]; rows.append((f'{n} 25/{v["h"] * 100:.0f}', f'{num(max(v["sag"], 0), 0)} / {num(v["hog"], 0)}', num(v['V'], 0), f'{max(v["At"], v["Amin"]):.0f} / {max(v["As"], v["Amin"]):.0f}', f'{t[0] * m.A1[t[1]]:.0f} / {b[0] * m.A1[b[1]]:.0f}', pc(v['V'] / v['VRds'])))
    o.append(table(rows, ('17%', '23%', '11%', '18%', '18%', '13%'))); o.append(f'<p>Армировката е дадена горе / долу. Поясът П 25/40 с 2Ø14 горе и 2Ø14 долу (308 mm²) покрива отворите. При Г3 и в пояса по ос 5, където са нужни до {m.BELT_MAX["At"]:.0f} mm², поясът има още по два пръта горе.</p><p><b>Ръчна сверка на гредите.</b> Полето е сметнато и като проста греда с товар от плочата под 45°, намалено с половината опорен момент: ' + '; '.join(f'{n} {num(v["M"], 0)} kNm при носимоспособност {num(v["MRd"], 0)}' for n, v in m.HAND.items()) + '.</p>')
    o.append(f'''<h2>7. Стени</h2><p>Най-натоварената стена носи {un["N_uls"]:.0f} kN при носимоспособност {un["NRd"]:.0f} kN, използване {pc(un["uN"])}. Гъвкавостта е {num(m.HW / .25, 1)} при допустима 15. Вятърът напречно на стената е {num(m.WIND["wd"], 1)} kN/m² при носимоспособност {num(m.WIND["arch"], 1)} kN/m² (арково действие между основа и пояс).</p><!--page--><h2>8. Земетръс</h2>''')
    o.append(table([('Величина', 'Стойност'), ('Маса над средата на стените', f'{s["W"]:.0f} kN'), ('Хоризонтална сила', f'{num(s["coef"], 3)} × {s["W"]:.0f} = {s["V"]:.0f} kN'), ('Носимоспособност на срязване изток-запад', f'{s["capx"]:.0f} kN, използване {pc(s["V"] / s["capx"])}'), ('Носимоспособност на срязване север-юг', f'{s["capy"]:.0f} kN, използване {pc(s["V"] / s["capy"])}'), ('Най-натоварена единична стена', f'{pc(worst["uV"])} {ax}, допустимо до 133 % с преразпределение по т. 9.4(6)'), ('Огъване в равнината на стената', pc(s['uM'])), ('Най-голямо ag, което конструкцията поема', f'{num(s["ag_max"])}g')], ('48%', '52%')))
    o.append(f'''<p>Силата е разпределена по коравина между {s["n"]} стени, със случаен ексцентрицитет 5 % и усукване. Стените заемат {num(s["px"] * 100, 1)} % от площта в едната посока и {num(s["py"] * 100, 1)} % в другата. Ако имотът е в зоната с ag = 0,32g, част от стените стават стоманобетонни и проектът се преработва.</p>
<h2>9. Основи</h2><p>Най-голямото налягане под ивиците е {soil:.0f} kPa при прието съпротивление {Q["soil_resistance"]} kPa ({pc(soil / Q["soil_resistance"])}). Под фундамента на колоната в гаража е {p["garage"]["p"]:.0f} kPa, под този при входа {p["porch"]["p"]:.0f} kPa. Запасът срещу плъзгане при земетръс е {num(s["slide"], 1)}.</p><h2>10. Покрив</h2>''')
    nm = {'ребро': 'Ребро 8/16 през 75 см', 'столица': 'Столица 14/16, стойки през 2,50 м', 'маия': 'Маия и улама 12/20', 'стойка': 'Стойка 12/12', 'смачкване': 'Смачкване на столица върху стойка'}
    o.append(table([('Елемент', 'Отвор', 'Напрежение / допустимо, MPa', 'Използване')] + [(nm[k], num(v['l']) + ' м' if 'l' in v else '', f'{num(v["sigma"], 1)} / {num(v["fm"] * v.get("kc", 1), 1)}', pc(v['u'])) for k, v in T.items()], ('42%', '14%', '28%', '16%')))
    o.append(f'''<p>Вятърът може да отлепи покрива с до {num(U["net"], 1)} kN/m² по ръба. Затова всяко ребро се закотвя за {num(U["per_rafter"], 1)} kN, а леглото с анкери М12 през 1,00 м.</p>
<h2>11. Какво решава конструкторът преди подпис</h2><ul><li>Населено място: сняг, вятър и сеизмична зона.</li><li>Геоложки доклад: съпротивление, вода и дълбочина на основите.</li><li>Наклон на терена. Чертежите са за равен терен.</li><li>Вид на блоковете, спрямо изискването в т. 3.</li><li>Отвори за инсталации през плочата и основните стени.</li></ul>
<p>Приетите опростявания: плочата е еластична и ненапукана при определяне на моментите, ивиците са проверени със средно налягане в ивица 3 м, а земята не е моделирана като пружини.</p>
<h2>12. Нормативи</h2><p>Наредба № РД-02-20-19 от 2011 г. и БДС EN 1990, 1991, 1992, 1995, 1996, 1997 и 1998 с националните приложения. Стойностите за вятър, зидария и земетръс са прочетени от текстовете на приложенията, публикувани от МРРБ.</p>''')
    return ''.join(o)


CSS = '''@font-face{font-family:D;src:url(DejaVuSans.ttf)} @font-face{font-family:D;font-weight:bold;src:url(DejaVuSans-Bold.ttf)}
body{font-family:D;font-size:8.6px;line-height:1.35} h1{font-size:17px;margin:0 0 2px} h2{font-size:11.5px;margin:11px 0 3px} p{margin:3px 0} li{margin:1px 0} .sub{color:#555;font-size:7.8px} .box{background-color:#f3ead2;padding:5px}
table{margin:4px 0;width:100%} th{text-align:left;font-size:8px;background-color:#e3e8ef;padding:2px 4px} td{font-size:8px;padding:2px 4px;border-bottom:0.5px solid #bbb}'''


def pdf(path, body, footer, images=()):
    a = pymupdf.Archive('/usr/share/fonts/truetype/dejavu'); [a.add(b, n) for b, n in images]; page = pymupdf.paper_rect('a4'); b = io.BytesIO(); w = pymupdf.DocumentWriter(b)
    for part in body.split('<!--page-->'):
        st = pymupdf.Story(part, user_css=CSS, archive=a); more = 1
        while more: dev = w.begin_page(page); more, _ = st.place(page + (45, 42, -45, -46)); st.draw(dev); w.end_page()
    w.close(); d = pymupdf.open('pdf', b.getvalue())
    for i, pg in enumerate(d, 1): pg.insert_text((45, 820), f'{footer}, стр. {i} от {len(d)}', fontname='D', fontfile='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', fontsize=7)
    d.subset_fonts(); d.save(path, garbage=4, deflate=True); print(footer, len(d), 'стр.')


if __name__ == '__main__': pdf(sys.argv[1], html(), 'Обяснителна записка, част „Конструктивна“', [(maps(), 'maps.png')])
