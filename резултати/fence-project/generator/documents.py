"""Bill of quantities (xlsx and pdf), calculation note (pdf) and the joined project file."""
import glob
import os
import subprocess
import sys

import pymupdf
import xlsxwriter

import model as m

OUT = sys.argv[1]
CHROME = os.environ.get('CHROME') or sorted(glob.glob(os.path.expanduser('~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell')))[-1]
Q, F, PR = m.QTY, m.F['types'], m.C['prices']
num = lambda v, d=2: f'{v:,.{d}f}'.replace(',', ' ').replace('.', ',')

# ---------------------------------------------------------------- quantity sheet: label, unit, factors, value
n = Q['n']; W = m.W; T = m.T
VOL = [('v_' + t, f'Бетон фундамент {t}', 'м³', [n[t], *F[t], m.FH]) for t in F]
VOL += [('l_' + t, f'Подложен бетон под {t}', 'м³', [n[t], F[t][0] + .1, F[t][1] + .2, m.F['lean']]) for t in F]
VOL += [('beam', 'Бетон рандбалка РБ', 'м³', [Q['line'], T, m.BH]), ('rail', 'Бетон основа за релса РР', 'м³', [Q['rail'], .4, .4]), ('belt', 'Бетон пояс П', 'м³', [Q['clear'], T, W['belt_height']]),
        ('k1', 'Бетон колони К1', 'м³', [Q['cols'], T, T, 1.92]), ('k2', 'Бетон колони К2', 'м³', [Q['pillars'], m.PIL, m.PIL, W['pillar_height']]),
        ('mas', 'Зидария между колоните', 'м²', [Q['clear'], W['masonry_height']]), ('dpc', 'Хидроизолация под зида', 'м²', [Q['net'], T]),
        ('exc', 'Изкоп, общо', 'м³', [Q['excavation']]), ('ffoot', 'Кофраж фундаменти, три страни', 'м²', [Q['f_foot']]), ('fbeam', 'Кофраж РБ, РР и пояс, две страни', 'м²', [Q['f_beam']]), ('fcol', 'Кофраж колони, откритите страни', 'м²', [Q['f_col']]),
        ('stone', 'Каменен цокъл към двете улици', 'м²', [Q['stone'] / .4, .4]), ('plaster', 'Мазилка от двете страни, без цокъла', 'м²', [Q['plaster']]), ('cap', 'Шапка на зида', 'м', [Q['cap']]), ('joint', 'Деформационни фуги', 'м', [Q['joints'], m.H])]
VROW = {k: i + 3 for i, (k, *_) in enumerate(VOL)}
VVAL = {}
for k, _, _, fs in VOL:
    v = 1
    for x in fs: v *= round(x, 3)
    VVAL[k] = v
KG = sum(round(r['n'] * r['l'], 3) * m.MASS[r['d']] for r in m.BARS); BLAST = len(m.BARS) + 3
under = [*('v_' + t for t in F), *('l_' + t for t in F), 'beam', 'rail']
ref = lambda k: f'Количества!H{VROW[k]}'
tot = lambda ks: ('+'.join(ref(k) for k in ks), sum(VVAL[k] for k in ks))
lit = lambda v: (str(v), v)
part = lambda k, c: (f'{ref(k)}*{c}', VVAL[k] * c)
sub = lambda k, ks: (f'{ref(k)}-({tot(ks)[0]})', VVAL[k] - tot(ks)[1])
BOQ = [
    ('Подготовка', [('Геодезическо трасиране на границите и осите', 'бр.', lit(1), 'survey')]),
    ('Земни работи', [('Машинен изкоп за фундаменти и рандбалка', 'м³', part('exc', .9), 'excavation'), ('Ръчно дооформяне на изкопа', 'м³', part('exc', .1), 'excavation_hand'),
                      ('Обратен насип с уплътняване', 'м³', sub('exc', under), 'backfill'), ('Извозване на излишната пръст', 'м³', tot(under), 'haul')]),
    ('Кофраж', [('Кофраж за фундаменти', 'м²', tot(['ffoot']), 'formwork_foundation'), ('Кофраж за рандбалка, основа за релса и пояс', 'м²', tot(['fbeam']), 'formwork_beam'), ('Кофраж за колони', 'м²', tot(['fcol']), 'formwork_column')]),
    ('Бетон', [('Подложен бетон C12/15, 10 см', 'м³', tot(['l_' + t for t in F]), 'lean_concrete'), ('Бетон C25/30 за фундаменти', 'м³', tot(['v_' + t for t in F]), 'concrete'),
               ('Бетон C25/30 за рандбалка, основа за релса и пояс', 'м³', tot(['beam', 'rail', 'belt']), 'concrete'), ('Бетон C25/30 за колони', 'м³', tot(['k1', 'k2']), 'concrete'), ('Бетон помпа', 'курс', lit(5), 'pump')]),
    ('Армировка', [('Стомана B500B, доставка и монтаж', 'кг', (f'Армировка!H{BLAST}', KG), 'rebar')]),
    ('Зидария', [('Зид от бетонни тухли 20/25/40 на разтвор M5', 'м²', tot(['mas']), 'masonry'), ('Хидроизолация между рандбалка и зид', 'м²', tot(['dpc']), 'damp_proof'), ('Запълване на деформационни фуги', 'м', tot(['joint']), 'joint')]),
    ('Довършителни работи', [('Циментова мазилка от двете страни', 'м²', tot(['plaster']), 'plaster'), ('Светла фасадна мазилка', 'м²', tot(['plaster']), 'finish'), ('Каменна облицовка на цокъла към улиците', 'м²', tot(['stone']), 'stone'),
                             ('Керемидена шапка на зида', 'м', tot(['cap']), 'cap'), ('Шапка на колона 60/60', 'бр.', lit(Q['pillars']), 'pillar_cap')]),
    ('Портал и врата', [('Плъзгащ портал 4,00/2,00 м, плътен', 'бр.', lit(1), 'gate'), ('Автоматика за портала', 'бр.', lit(1), 'gate_motor'), ('Входна врата 1,10/2,05 м с брава', 'бр.', lit(1), 'door')]),
]


def boq_values():
    out, total = [], 0
    for g, items in BOQ:
        rows = [(name, u, round(q[1], 2), PR[k][0], round(round(q[1], 2) * PR[k][0], 2), PR[k][1]) for name, u, q, k in items]; s = sum(r[4] for r in rows); total += s; out.append((g, rows, s))
    cont = round(total * m.C['contingency'], 2); vat = round((total + cont) * m.C['vat'], 2)
    return out, dict(total=total, cont=cont, net=total + cont, vat=vat, gross=total + cont + vat)


VALUES, SUM = boq_values()


def write_xlsx(path):
    wb = xlsxwriter.Workbook(path); f = lambda **k: wb.add_format({'font_name': 'Arial', 'font_size': 10, 'valign': 'vcenter', **k}); line = dict(bottom=1, bottom_color='#D0D0D0')
    title, head, cell, wrap, grp = f(bold=True, font_size=14), f(bold=True, bottom=2, text_wrap=True), f(**line), f(text_wrap=True, **line), f(bold=True, bg_color='#EEF1F5')
    n2, n3, inp, big = f(num_format='#,##0.00', **line), f(num_format='#,##0.000', **line), f(num_format='#,##0.00', font_color='#0000FF', **line), f(bold=True, num_format='#,##0.00', top=1)
    s = wb.add_worksheet('КСС'); vs = wb.add_worksheet('Количества'); b = wb.add_worksheet('Армировка')
    s.set_column('A:A', 6); s.set_column('B:B', 52); s.set_column('C:C', 8); s.set_column('D:D', 12); s.set_column('E:E', 13); s.set_column('F:F', 15); s.set_column('G:G', 48)
    s.write('A1', 'Количествено-стойностна сметка: масивна ограда, УПИ 1.43', title); s.write('A2', 'Цени в евро без ДДС към декември 2026 г. Сините клетки са единичните цени и се сменят свободно.', f())
    for c, t in enumerate(('№', 'Вид работа', 'Мярка', 'Количество', 'Ед. цена, €', 'Стойност, €', 'Откъде е цената')): s.write(3, c, t, head)
    r, subs, i = 4, [], 0
    for (g, items), (_, vals, gs) in zip(BOQ, VALUES):
        for c in range(7): s.write_blank(r, c, None, grp)
        s.write(r, 1, g, grp); gr = r; r += 1; a = r + 1
        for (name, u, q, k), v in zip(items, vals):
            i += 1; s.write(r, 0, i, cell); s.write(r, 1, name, wrap); s.write(r, 2, u, cell); s.write_formula(r, 3, f'=ROUND({q[0]},2)', n2, v[2]); s.write(r, 4, v[3], inp); s.write_formula(r, 5, f'=ROUND(D{r + 1}*E{r + 1},2)', n2, v[4]); s.write(r, 6, v[5], wrap); r += 1
        s.write_formula(gr, 5, f'=SUM(F{a}:F{r})', f(bold=True, bg_color='#EEF1F5', num_format='#,##0.00'), gs); subs.append(f'F{gr + 1}')
    r += 1; pct = f(num_format='0%', font_color='#0000FF')
    lab = f(bold=True, top=1); s.write(r, 1, 'Сума', lab); s.write_formula(r, 5, '=' + '+'.join(subs), big, SUM['total']); a = r + 1; r += 1
    s.write(r, 1, 'Непредвидени разходи', f()); s.write(r, 4, m.C['contingency'], pct); s.write_formula(r, 5, f'=ROUND(F{a}*E{r + 1},2)', f(num_format='#,##0.00'), SUM['cont']); r += 1
    s.write(r, 1, 'Общо без ДДС', lab); s.write_formula(r, 5, f'=F{a}+F{r}', big, SUM['net']); c = r + 1; r += 1
    s.write(r, 1, 'ДДС', f()); s.write(r, 4, m.C['vat'], pct); s.write_formula(r, 5, f'=ROUND(F{c}*E{r + 1},2)', f(num_format='#,##0.00'), SUM['vat']); r += 1
    s.write(r, 1, 'Общо с ДДС', lab); s.write_formula(r, 5, f'=F{c}+F{r}', big, SUM['gross'])
    s.freeze_panes(4, 0); s.set_landscape(); s.set_paper(9); s.fit_to_pages(1, 0)
    vs.write('A1', 'Количества по елементи', title)
    for c, t in enumerate(('Елемент', 'Мярка', 'Брой или дължина', 'Размер 1', 'Размер 2', 'Размер 3', '', 'Количество')): vs.write(1, c, t, head)
    vs.set_column('A:A', 42); vs.set_column('B:B', 8); vs.set_column('C:F', 13); vs.set_column('G:G', 2); vs.set_column('H:H', 13)
    for k, name, u, fs in VOL:
        r = VROW[k]; vs.write(r - 1, 0, name, cell); vs.write(r - 1, 1, u, cell)
        for c, x in enumerate(fs): vs.write(r - 1, 2 + c, round(x, 3), n3)
        vs.write_formula(r - 1, 7, f'=PRODUCT(C{r}:F{r})', n3, VVAL[k])
    b.write('A1', 'Спецификация на армировката', title)
    for c, t in enumerate(('Поз.', 'Елемент', 'Ø, мм', 'Брой', 'Дължина, м', 'Общо, м', 'кг/м', 'Тегло, кг')): b.write(1, c, t, head)
    b.set_column('A:H', 12)
    for i, x in enumerate(m.BARS):
        r = i + 3
        for c, v in enumerate((x['pos'], x['el'], x['d'], x['n'])): b.write(r - 1, c, v, cell)
        b.write(r - 1, 4, x['l'], n2); b.write_formula(r - 1, 5, f'=D{r}*E{r}', n2, x['n'] * x['l']); b.write(r - 1, 6, m.MASS[x['d']], n3); b.write_formula(r - 1, 7, f'=F{r}*G{r}', n2, x['n'] * x['l'] * m.MASS[x['d']])
    b.write(BLAST - 1, 1, 'Всичко', lab); b.write_formula(BLAST - 1, 7, f'=SUM(H3:H{BLAST - 1})', big, KG)
    for w in (vs, b): w.freeze_panes(2, 0); w.set_landscape(); w.set_paper(9); w.fit_to_pages(1, 0)
    wb.close()


# ---------------------------------------------------------------- html
CSS = '''@page{size:A4;margin:16mm 16mm 16mm 18mm}body{font:10.5pt/1.45 "DejaVu Sans",sans-serif;color:#111}h1{font-size:19pt;margin:0 0 4pt}h2{font-size:13pt;margin:16pt 0 5pt;break-after:avoid}p{margin:0 0 7pt}
table{border-collapse:collapse;width:100%;margin:4pt 0 9pt;font-size:9pt}th{text-align:left;border-bottom:1.2pt solid #111;padding:3pt 5pt 3pt 0;vertical-align:bottom}td{border-bottom:.4pt solid #bbb;padding:3pt 5pt 3pt 0;vertical-align:top}tr{break-inside:avoid}
.r{text-align:right;white-space:nowrap}.g td{font-weight:bold;background:#eef1f5}.t td{font-weight:bold;border-top:1pt solid #111}.box{border:1pt solid #111;padding:7pt 9pt;margin:8pt 0 10pt}ul{margin:0 0 7pt;padding-left:15pt}li{margin:0 0 3pt}.k{break-inside:avoid}'''


def table(head, rows, right=()):
    c = lambda i: ' class=r' if i in right else ''
    return '<table class=k><thead><tr>' + ''.join(f'<th{c(i)}>{h}</th>' for i, h in enumerate(head)) + '</tr></thead>' + ''.join('<tr>' + ''.join(f'<td{c(i)}>{v}</td>' for i, v in enumerate(r)) + '</tr>' for r in rows) + '</table>'


def pdf(html, path):
    src = path[:-4] + '.html'; open(src, 'w').write(f'<!doctype html><html lang=bg><meta charset=utf-8><style>{CSS}</style><body>{html}</body></html>')
    subprocess.run([CHROME, '--no-sandbox', '--no-pdf-header-footer', f'--print-to-pdf={path}', 'file://' + os.path.abspath(src)], check=True, capture_output=True, timeout=90); os.remove(src)


def boq_html():
    h = '<h1>Количествено-стойностна сметка</h1><p>Масивна ограда, УПИ 1.43. Цени в евро без ДДС към декември 2026 г.</p><table><thead><tr><th>№<th>Вид работа<th>Мярка<th class=r>Количество<th class=r>Ед. цена<th class=r>Стойност</tr></thead>'; i = 0
    for g, rows, s in VALUES:
        h += f'<tr class=g><td><td colspan=4>{g}<td class=r>{num(s)}</tr>'
        for name, u, q, p, v, _ in rows: i += 1; h += f'<tr><td>{i}<td>{name}<td>{u}<td class=r>{num(q)}<td class=r>{num(p)}<td class=r>{num(v)}</tr>'
    for t, k, c in (('Сума', 'total', 't'), (f'Непредвидени разходи, {m.C["contingency"]:.0%}', 'cont', ''), ('Общо без ДДС', 'net', 't'), (f'ДДС, {m.C["vat"]:.0%}', 'vat', ''), ('Общо с ДДС', 'gross', 't')): h += f'<tr class="{c}"><td><td colspan=4>{t}<td class=r>{num(SUM[k])}</tr>'
    return h + f'''</table><p>Излиза по {num(SUM["net"] / Q["net"], 0)} € на метър ограда без ДДС, с портала и вратата.</p><h2>Какво не е включено</h2><ul><li>Такси, разрешение за строеж, геоложки доклад, проектантски подпис и надзор.</li><li>Ток до портала, осветление и домофон.</li><li>Разрушаване на стара ограда и укрепване на съседни постройки.</li></ul>
    <p>Част от цените са публикувани в интернет ценоразписи за 2026 г., а останалите са оценка. В Excel файла до всяка цена пише откъде е. Преди договор се искат поне три оферти.</p>'''


def note_html():
    w, q, mem = m.wind_pressure(), m.Q, m.MEM; g = {t: [p['r'] for p in m.SUP if p['type'] == t] for t in F}; k = m.seismic_coef()
    lo = lambda t, x: min(r[x] for r in g[t]); hi = lambda t, x: max(r[x] for r in g[t])
    foot = [(t, '/'.join(f'{v * 100:g}' for v in (*F[t], m.FH)), n[t], num(lo(t, 'out')), num(lo(t, 'slide')), num(max(hi(t, 'p_out'), hi(t, 'p_in'), hi(t, 'p_perm')), 0), num(lo(t, 'seis')), num(hi(t, 'p_seis'), 0)) for t in F]
    parts = [('Колона К1 25/25', f'M = {num(mem["col"]["M"], 1)} kNm', num(mem['col']['As'], 0), '308 (2Ø14)'), ('Колона К2 50/50', f'M = {num(mem["pil"]["M"], 1)} kNm', num(mem['pil']['As'], 0), '462 (3Ø14)'),
             ('Рандбалка РБ 25/40', f'M = {num(mem["beam"]["M"], 1)} kNm', f'{num(max(mem["beam"]["As"], mem["beam"]["Asmin"]), 0)} (минимум)', '226 (2Ø12)'), ('Фундамент, 1 м ивица', f'M = {num(mem["foot"]["M"], 1)} kNm', f'{num(max(mem["foot"]["As"], mem["foot"]["Asmin"]), 0)} (минимум)', '754 (Ø12 през 15 см)')]
    s = m.CALM; calm = f'<li>Ако мястото е в по-спокойна зона (земетръс до {num(s["ag"])} g и вятър до {num(s["qb"])} kN/m²), за Ф1 стига {s["size"][0] * 100:g}/{s["size"][1] * 100:g}/50. Това спестява около {num(n["Ф1"] * (F["Ф1"][0] * F["Ф1"][1] - s["size"][0] * s["size"][1]) * m.FH, 0)} м³ бетон.</li>' if s['ok'] else ''
    return f'''<h1>Конструктивен проект на масивна ограда</h1><p>Обяснителна записка и изчисления. УПИ 1.43, жилищно застрояване.</p>
<div class=box><b>Проектът не е подписан.</b> Преди подаване в общината го проверява и подписва инженер конструктор с пълна проектантска правоспособност (КИИП).<br><br>Конструктор: ........................................ &nbsp; Подпис и печат: ....................</div>
<h2>1. Какво се строи</h2><p>Масивна ограда по четирите страни на имота, {num(Q["net"], 0)} м без отворите. Височината е 2,00 м, а при портала и вратата колоните са 2,20 м. На юг има плъзгащ портал 4,00 м и врата 1,10 м.</p>
<p>Стоманобетонни колони през 2,50 м стъпват на единични фундаменти. Рандбалка свързва фундаментите и носи зида. Между колоните се зида с бетонни тухли 20/25/40, а отгоре минава стоманобетонен пояс. През около 25 м има деформационна фуга с двойна колона.</p>
<p>Фундаментите са изместени към двора, за да не излизат извън границата. Затова са по-дълги в тази посока.</p>
<h2>2. Приети данни</h2><p>Населеното място, почвата и точните граници не са известни. Приети са стойности, които конструкторът потвърждава или сменя.</p>
{table(('Данни', 'Прието', 'Защо', 'Кой потвърждава'), (('Базов натиск на вятъра', f'{num(q["wind_qb"])} kN/m²', 'Най-високата стойност за 30-те града в проекта за БДС EN 14351-1/NA (Варна, Шумен, Свищов)', 'Конструктор'),
 ('Терен', 'категория II', 'Открито място с ниски препятствия', 'Конструктор'), ('Земетръс', f'{num(q["seismic_ag"])} g', f'Приета зона. Официалното приложение не беше достъпно. Фундаментите издържат до {num(m.AG_LIMIT)} g', 'Конструктор'),
 ('Почва', f'{q["soil_resistance"]} kPa, φ = {q["soil_friction_deg"]}°', 'Средна глина или пясък без подпочвена вода', 'Геолог'), ('Дълбочина на фундиране', '0,90 м', 'Под обичайното замръзване', 'Геолог'),
 ('Граници', 'от снимка на скицата', 'Точност около ±3 %', 'Геодезист'), ('Терен по оградата', 'равен', 'Няма заснемане на височини', 'Геодезист')))}
<h2>3. Натоварвания</h2><p>Вятър по БДС EN 1991-1-4. При височина 2 м коефициентът на изложение е {num(w["ce"])}, а върховият натиск е q<sub>p</sub> = {num(w["ce"])} × {num(q["wind_qb"])} = {num(w["qp"])} kN/m².</p>
{table(('Зона от края на стената', 'До 0,6 м', '0,6 до 4 м', '4 до 8 м', 'Над 8 м'), (('c<sub>p</sub> при ъгъл', '2,1', '1,8', '1,4', '1,2'), ('c<sub>p</sub> при свободен край (портал)', '3,4', '2,1', '1,7', '1,2'), ('Натиск при ъгъл, kN/m²', *(num(w['qp'] * c) for c in (2.1, 1.8, 1.4, 1.2)))), (1, 2, 3, 4))}
<p>Земетръс по БДС EN 1998-1: a<sub>g</sub> = {num(q["seismic_ag"])} g, коефициент на значимост {num(q["seismic_importance"], 1)}, почва S = {num(q["seismic_soil"])}, поведение q = {num(q["seismic_q"], 1)}. Хоризонталната сила е {num(k)} от теглото.</p>
<p>Обемни тегла: стоманобетон 25, зид от бетонни тухли 13, насип 17 kN/m³. Мазилката тежи 0,8 kN/m² и е включена само при земетръс.</p>
<h2>4. Фундаменти</h2><p>Преобръщането е проверено спрямо външния ръб, с 0,9 за теглото и 1,5 за вятъра. Земният натиск отпред не е отчетен, което е в полза на сигурността. Показана е най-неблагоприятната опора от всеки тип.</p>
{table(('Тип', 'Размер, см', 'Брой', 'Преобръщане, вятър', 'Хлъзгане, вятър', 'Натиск, kPa', 'Преобръщане, земетръс', 'Натиск, земетръс, kPa'), foot, (2, 3, 4, 5, 6, 7))}
<p>Числата за преобръщане и хлъзгане са запаси и трябва да са поне 1,00. Натискът трябва да е до {q["soil_resistance"]} kPa, а при земетръс до {q["soil_resistance"] * q["soil_seismic_factor"]:g} kPa. Всички {len(m.SUP)} опори отговарят на условията.</p>
<h2>5. Армировка</h2><p>Бетон C25/30 и стомана B500B (f<sub>yd</sub> = {m.S["fyd"]} MPa).</p>{table(('Елемент', 'Изчислителен момент', 'Нужна стомана, мм²', 'Вложена, мм²'), parts, (2, 3))}
<p>В горната част на фундамента опънът от собственото тегло е {num(mem["foot"]["sig"])} MPa. Той се поема от бетона, затова горна мрежа няма.</p>
<h2>6. Зид</h2><p>Най-натовареното поле е 2,25 × 1,68 м, подпряно по четирите страни, с натиск {num(mem["wall"]["w"])} kN/m². По хоризонталната фуга моментът е {num(mem["wall"]["m1"])} при носимост {num(mem["wall"]["r1"])} kNm/m, а по вертикалната {num(mem["wall"]["m2"])} при {num(mem["wall"]["r2"])} kNm/m. Приети са f<sub>xk1</sub> = 0,10 и f<sub>xk2</sub> = 0,20 MPa и γ<sub>M</sub> = 2,2. На всеки два реда във фугата влизат 2Ø6, закотвени в колоните.</p>
<h2>7. Изпълнение</h2><ul><li>Геодезист трасира границите и осите преди изкоп.</li><li>До съседите се копае на участъци до 5 м, които се бетонират веднага.</li><li>Конструкторът приема почвата под фундаментите преди подложния бетон.</li><li>Прътите на колоните се поставят в цяла дължина преди бетониране на фундамента.</li><li>Първо се зида, после се бетонират колоните и поясът.</li><li>До набиране на якост зидът се укрепва срещу вятър.</li></ul>
<h2>8. Преди подаване в общината</h2><ul><li>Масивна ограда към улицата над 0,60 м иска отделен проект и разрешение от главния архитект (ЗУТ, чл. 48, ал. 7 и 9).</li><li>Към съседите плътната част е до 2,20 м, изцяло в собствения имот (ЗУТ, чл. 48).</li><li>Нужни са геодезическо заснемане, геоложко становище и подпис на конструктор.</li>{calm}</ul>
<h2>9. Норми</h2><p>БДС EN 1990, 1991-1-4, 1992-1-1, 1996-1-1, 1997-1 и 1998-1. Коефициентите за вятъра са препоръчителните от EN 1991-1-4, таблица 7.9. Националните приложения се проверяват от конструктора.</p>'''


if __name__ == '__main__':
    assert all(p['r']['ok'] for p in m.SUP), 'a support fails its checks'
    write_xlsx(f'{OUT}/KSS.xlsx'); pdf(boq_html(), f'{OUT}/KSS.pdf'); pdf(note_html(), f'{OUT}/calculation-note.pdf')
    d = pymupdf.open()
    for f in ('calculation-note', 'K1-foundation-plan', 'K2-reinforcement', 'K3-bar-schedule', 'KSS'): d.insert_pdf(pymupdf.open(f'{OUT}/{f}.pdf'))
    d.save(f'{OUT}/fence-project.pdf', garbage=4, deflate=True)
    for g, _, s in VALUES: print(f'{g:24}{s:12.2f}')
    print(SUM, 'per metre', round(SUM['net'] / Q['net'], 1), 'kg', round(KG, 1), 'pages', len(d))
