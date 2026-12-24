"""Explanatory note with calculations (article 54, paragraph 3). python note.py OUT.pdf"""
import io
import sys

import pymupdf

import balance as b
import drawings
import envelope as e
import junctions
import moisture
import sensitivity
from draw import num

C = e.C
FONTS = '/usr/share/fonts/truetype/dejavu'
CSS = '''@font-face{font-family:D;src:url(DejaVuSans.ttf)} @font-face{font-family:D;font-weight:bold;src:url(DejaVuSans-Bold.ttf)}
body{font-family:D;font-size:8.6px;line-height:1.35} h1{font-size:17px;margin:0 0 2px} h2{font-size:11.5px;margin:11px 0 3px} p{margin:3px 0} li{margin:1px 0} .sub{color:#555;font-size:7.8px} .box{background-color:#f3ead2;padding:5px}
table{margin:4px 0;width:100%} th{text-align:left;font-size:7.8px;background-color:#e3e8ef;padding:2px 3px} td{font-size:7.8px;padding:2px 3px;border-bottom:0.5px solid #bbb}'''
FOOTER = 'Обяснителна записка, част „Енергийна ефективност“'


def table(rows, w):
    td = lambda t, c, k: f'<{t} width="{w[k]}%">{c}</{t}>'
    return '<table>' + ''.join('<tr>' + ''.join(td('td' if i else 'th', c, k) for k, c in enumerate(r)) + '</tr>' for i, r in enumerate(rows)) + '</table>'


def pdf(path, body):
    page = pymupdf.paper_rect('a4'); buf = io.BytesIO(); w = pymupdf.DocumentWriter(buf)
    for part in body.split('<!--page-->'):
        st = pymupdf.Story(part, user_css=CSS, archive=pymupdf.Archive(FONTS)); more = 1
        while more: dev = w.begin_page(page); more, _ = st.place(page + (45, 42, -45, -46)); st.draw(dev); w.end_page()
    w.close(); d = pymupdf.open('pdf', buf.getvalue())
    for i, pg in enumerate(d, 1): pg.insert_text((45, 820), f'{FOOTER}, стр. {i} от {len(d)}', fontname='D', fontfile=f'{FONTS}/DejaVuSans.ttf', fontsize=7)
    d.subset_fonts(); d.save(path, garbage=4, deflate=True); print('note', len(d), 'pages')


n0 = lambda v: f'{v + 0 if abs(v) >= .5 else 0:,.0f}'.replace(',', '\u00a0').replace('-', '−')
pct = lambda v: f'{v * 100:.0f}\u00a0%'
items = lambda rows: '<ul>' + ''.join(f'<li>{r}</li>' for r in rows) + '</ul>'


def html():
    r = b.result(b.WORST, b.BASE); z = b.CLIMATE[b.WORST]; J = junctions.table(); S, pv, hw, W = C['systems'], C['pv'], C['hot_water'], C['windows']; g = e.garage(); all_z = {k: b.result(k, b.BASE) for k in b.CLIMATE}; load = {k: b.heat_load(k, r['variant']['vent']) for k in b.CLIMATE}; top = max(load, key=lambda k: load[k]['total'])
    mm = lambda n: {m: d for m, d in C['elements'][n]['layers']}; sens = sensitivity.run(); leaky = next(x for n, x in sens if '1,0 на час' in n); o = []; A = o.append; panels = ' и '.join(f'{a["count"]} модула на {a["face"]}' for a in pv['arrays']); cool = max(x['cold'] for x in all_z.values()); fresh = C['ventilation']['natural']['n']
    A(f'<h1>Част „Енергийна ефективност“</h1><p class="sub">Едноетажна къща, УПИ 1.43, по разпределение v23 и избрания покрив с дървена стреха. Фаза технически проект. Декември 2026.<br/>За проверка. Документът важи след подпис и печат на проектант по част ОВК с пълна проектантска правоспособност (чл. 48 от наредбата).</p>')
    A(f'<div class="box"><p><b>Клас {r["cls"]}: {num(r["ep"], 1)} kWh/m² първична енергия на година, при граница {C["classes"]["A"]}.</b> Възобновяемата енергия е {pct(r["share"])} от доставената, при изискване поне {pct(C["renewable_min"])}. Къщата отговаря на определението за сграда с близко до нулево потребление (чл. 21 от наредбата, § 1, т. 28 от ЗЕЕ).</p>'
      f'<p>Числата са за климатична зона {b.WORST}, най-неблагоприятната от деветте, защото мястото на имота не е записано в проекта. В останалите зони резултатът е по-добър (точка 10).</p></div>')
    A('<h2>1. Решение</h2>' + items([
        f'Стени: графитен EPS {mm("wall")["eps_wall"] * 100:.0f} см. Към гаража, склада и котелното: каменна вата {mm("wall_garage")["wool_garage"] * 100:.0f} см от студената страна.',
        f'Таван: минерална вата {mm("ceiling")["wool_attic"] * 100:.0f} см върху плочата. Под: EPS 150, {mm("floor")["eps_floor"] * 100:.0f} см под замазката. По основите: XPS 8 см до −0,60.',
        f'Прозорци с троен стъклопакет, монтирани в равнината на зида. Външни щори на прозорците без козирка или пергола.',
        'Котел на дърва с буферен съд, отворен разширителен съд и радиатори, по част „Отопление“. Бойлер 300 л в котелното. През лятото водата се грее с ток, а охлаждането е с климатици.',
        f'Фотоволтаик {num(b.KWP, 2)} kWp: {panels}.',
        f'Естествено проветряване и вентилатори в баните. Рекуперацията е вариант: сваля първичната енергия до {num(b.result(b.WORST, "wood_pv_mvhr")["ep"], 1)} kWh/m² (точка 11).']))
    A('<h2>2. Сграда</h2>' + table([('Показател', 'Стойност', 'Показател', 'Стойност'),
        ('Предназначение', 'жилищна, еднофамилна', 'Етажи', '1'), ('Отопляема площ по външни размери, А<sub>клим</sub>', f'{num(e.AREA, 1)} м²', 'Светла площ на отопляемата част', f'{num(e.FLOOR, 1)} м²'),
        ('Охлаждана площ', f'{num(e.AREA, 1)} м²', 'Неотопляема част: гараж, склад, котелно', f'{num(e.GARAGE.area, 1)} м²'), ('Брутен отопляем обем', f'{num(e.VOLUME, 1)} м³', 'Нетен обем', f'{num(e.AIR, 1)} м³'),
        ('Обитатели', f'{C["people"]["count"]}, едновременно дневно присъствие {num(C["people"]["count"] * C["people"]["presence"], 1)}', 'Главен вход', 'от юг')], (32, 20, 30, 18)))
    A('<p>Отопляемата част е една зона. Границата ѝ е на лист Е1.</p>' + table([('Фасада', 'Обща площ, м²', 'Прозорци, м²', 'Плътна стена, м²', 'Дял на прозорците')] + [(n.capitalize(), num(e.GROSS[s], 1), num(e.GLAZED[s], 1), num(e.OPAQUE[s], 1), pct(e.GLAZED[s] / e.GROSS[s])) for s, n in e.SIDES.items()] + [('Общо', num(sum(e.GROSS.values()), 1), num(sum(e.GLAZED.values()), 1), num(e.WALL, 1), pct(sum(e.GLAZED.values()) / sum(e.GROSS.values())))], (20, 20, 20, 20, 20)))
    A(f'<h2>3. Климат и вътрешни условия</h2><p>Зона {b.WORST}, {z["name"]}: отоплителен сезон от {z["season"][0]} до {z["season"][1]}, {n0(z["degree_days"])} денградуса при 19 °C, изчислителна температура {n0(z["design"])} °C (Приложение № 3).</p>'
      f'<p>Отопление {C["indoor"]["heating"]:.0f} °C, охлаждане {C["indoor"]["cooling"]:.0f} °C, влажност {pct(C["indoor"]["humidity"])}. Пресен въздух {num(fresh)} обема на час, {n0(fresh * e.AIR)} м³/ч. Вътрешни печалби средно {n0(b.gains())} W: хора, уреди {n0(sum(C["appliances"].values()))} kWh/г и осветление {num(C["lighting"]["power"], 1)} W/м² за {n0(C["lighting"]["hours"])} часа. Гореща вода {hw["litres"]} л на човек на ден от {hw["cold"]} до {hw["hot"]} °C.</p>')
    A('<!--page--><h2>4. Ограждащи елементи</h2>' + table([('Елемент', 'Слоеве отвътре навън, см', 'Получено', 'Изискване')] + [(C['elements'][k]['name'], ', '.join(f'{drawings.NAME[m]} {num(d * 100, 1).replace(",0", "")}' for m, d in C['elements'][k]['layers']), f'U = {num(e.u_value(k), 3)}', f'U ≤ {num(C["elements"][k]["limit"])}') for k in ('wall', 'wall_concrete', 'wall_garage')] + [(C['elements'][k]['name'], ', '.join(f'{drawings.NAME[m]} {num(d * 100, 1).replace(",0", "")}' for m, d in C['elements'][k]['layers']), f'R = {num(e.resistance(k))}, U = {num(u, 3)}', f'R ≥ {num(C["r_limits"][k])}') for k, u in (('ceiling', e.U_CEILING), ('floor', e.ground_u()))], (24, 46, 17, 13)))
    A(f'<p class="sub">U в W/(m²K), R в m²K/W. Към стените са добавени {num(C["elements"]["wall"]["fixings"], 3)} за дюбелите. U на пода е със съпротивлението на земята, а на тавана с подпокривния въздух.</p>')
    A(table([('Знак', 'Размер, см', 'Брой', 'Вид', 'Uw', 'Изискване')] + [(*x, f'≤ {num(W["limit"])}') for x in drawings.window_rows()] + [('ВВ', '110/210', 1, 'входна врата', f'до {num(C["door_entrance"]["u"])}', f'≤ {num(C["door_entrance"]["limit"])}'), ('ВГ', '80/210', 1, 'врата към гаража', f'до {num(C["door_garage"]["u"])}', f'≤ {num(C["door_garage"]["limit"])}')], (10, 18, 10, 26, 18, 18)))
    A(f'<p class="sub">Uw е по EN ISO 10077-1 с Ug = {num(W["ug"], 1)}, Uf = {num(W["uf"], 1)}, ψ = {num(W["psi_spacer"])} и g = {num(W["g"])}.</p>')
    A('<h2>5. Топлинни мостове</h2>' + table([('Възел', 'ψ, W/(mK)', 'Дължина, м', 'Загуба, W/K', 'Най-студено място вътре')] + [(k, num(v['psi'], 3).replace('-', '−'), num(v['length'], 1), num(v['psi'] * v['length'], 1).replace('-', '−'), f'{num(20 - 37 * (1 - v["f"]), 1)} °C') for k, v in J.items()] + [('Общо', '', '', num(b.H_BRIDGES, 1), '')], (34, 14, 14, 15, 23)))
    A(f'<p>Възлите са смятани с двумерен модел спрямо външните размери. Най-студеното място е при −17 °C навън. Оросяването започва при 12,0 °C ({pct(C["indoor"]["humidity"])} влажност), така че няма условия за конденз по повърхностите. Най-близо до границата е ъгълът на тавана до гаража, затова ватата над него продължава един метър навън.</p>')
    A('<!--page--><h2>6. Коефициент на загубите</h2>' + table([('Граница', 'Площ, м²', 'U', 'Множител b', 'H, W/K')] + [(k, num(p['area'], 1), num(p['u'], 3), num(p['b']), num(p['h'], 1)) for k, p in b.PARTS.items()] + [('Топлинни мостове', '', '', '', num(b.H_BRIDGES, 1)), ('Под върху земята', num(e.AREA, 1), num(e.ground_u(), 3), '', num(b.H_GROUND, 1)), ('Проветряване', '', '', '', num(b.ventilation('natural')[0], 1)), ('Общо', '', '', '', num(b.H_AIR + b.H_GROUND + b.ventilation('natural')[0], 1))], (40, 15, 15, 15, 15)))
    A(f'<p>Обобщеният коефициент на топлопреминаване е {num(b.mean_u(), 3)} W/(m²K), а с референтните стойности на наредбата е {num(b.mean_u(True), 3)}.</p>')
    rows = r['demand']['rows']; A(f'<h2>7. Баланс по месеци, kWh</h2>' + table([('Месец', 'През стени, таван и под', 'Проветря-ване', 'Вътрешни печалби', 'Слънце', 'Нужна топлина', 'Нужен студ', 'Ток общо', 'Фото-волтаик', 'Използван на място')] + [(b.MONTHS[m], n0(x['tr']), n0(x['ve']), n0(x['gain']), n0(x['sun']), n0(x['q']), n0(sum(r['demand']['cold'][m])), n0(sum(u[m] for u in r['use'].values())), n0(r['pv_month'][m][0]), n0(r['pv_month'][m][1])) for m, x in enumerate(rows)]
        + [('Година', *(n0(sum(x[k] for x in rows)) for k in ('tr', 've', 'gain', 'sun', 'q')), n0(r['cold']), n0(r['electricity']), n0(r['made']), n0(r['own']))], (8, 12, 10, 10, 9, 10, 9, 10, 10, 12)))
    A(f'<p>Нужната топлина е {n0(r["heat"])} kWh, {num(r["heat"] / e.AREA, 1)} kWh/m². Летните стойности са за зона {b.WORST}. В най-топлата зона нужният студ е {n0(cool)} kWh.</p>')
    names = {'heating': 'Отопление, с помпите', 'cooling': 'Охлаждане', 'ventilation': 'Вентилатори', 'water': 'Гореща вода', 'lighting': 'Осветление', 'appliances': 'Уреди'}
    A('<!--page--><h2>8. Годишна енергия</h2>' + table([('Потребител', 'kWh', 'kWh/m²')] + [(t, n0(r['total'][k]), num(r['total'][k] / e.AREA, 1)) for k, t in names.items()] + [('Общо ток', n0(r['electricity']), num(r['electricity'] / e.AREA, 1)), ('От фотоволтаика, използвани на място', '−' + n0(r['own']), '−' + num(r['own'] / e.AREA, 1)), ('Ток от мрежата', n0(r['grid']), num(r['grid'] / e.AREA, 1)), ('Дърва', n0(r['fuel']), num(r['fuel'] / e.AREA, 1)), (f'Първична енергия: ток × {num(C["primary"]["grid"][0], 1)}, дърва × {num(C["primary"]["wood"][0], 1)}', n0(r['primary']), num(r['ep'], 1)), ('CO₂, тона', num(r['co2']), '')], (56, 22, 22)))
    A(f'<p>Отопление: отдаване {num(S["emission"][r["variant"]["emission"]])}, автоматика {num(S["control"])}, изолирана мрежа {num(S["distribution"])}. Котелът е с к.п.д. {num(S["wood"]["efficiency"])}, а буферният съд губи {num(S["wood"]["standby"], 1)} kWh на ден. Извън отоплителния сезон водата се грее с ток. Горещата вода с бойлера и циркулацията е {n0(r["dhw"])} kWh топлина. Скала за еднофамилни къщи, kWh/m²: ' + ', '.join(f'{k} под {v}' for k, v in C['classes'].items()) + ', G над 360. Камината не участва в сметката.</p>')
    delivered = r['services'] + r['fuel']
    A('<h2>9. Възобновяема енергия</h2>' + table([('Величина', 'kWh/г'), ('Дърва', n0(r['fuel'])), ('Фотоволтаик, използван за отопление, охлаждане, вентилация, вода и осветление', n0(r['own_services'])), ('Доставена енергия за същите нужди: дърва и ток', n0(delivered)), ('Дял', pct(r['share']))], (75, 25)))
    A(f'<p>Твърдата биомаса е изцяло възобновяема по Приложение № 1. Произведени са {n0(r["made"])} kWh ток на година, от които {n0(r["own"])} се ползват на място. Излишъкът не е признат в сметката. Без фотоволтаика първичната енергия е {num(b.result(b.WORST, "wood")["ep"], 1)} kWh/m² и класът остава {b.result(b.WORST, "wood")["cls"]}.</p>'
      f'<p>Важи само за дърва. Въглищата имат коефициент 1,1 и нулев дял възобновяема енергия. Термопомпа с фотоволтаик дава {num(b.result(b.WORST, "hp_pv")["ep"], 1)} kWh/m² без зареждане и пепел, но харчи {n0(b.result(b.WORST, "hp_pv")["electricity"])} kWh ток.</p>')
    A('<!--page--><h2>10. Резултат по климатични зони</h2>' + table([('Зона', 'Нужна топлина, kWh', 'Нужен студ, kWh', 'Ток, kWh', 'Първична, kWh/m²', 'Клас', 'ВИ', 'Топлинен товар, kW')] + [(f'{k}. {b.CLIMATE[k]["name"]}', n0(x['heat']), n0(x['cold']), n0(x['electricity']), num(x['ep'], 1), x['cls'], pct(x['share']), num(load[k]['total'] / 1000, 1)) for k, x in all_z.items()], (27, 12, 11, 10, 12, 7, 8, 13)))
    A('<p>За места над 500 м надморска височина денградусите се преизчисляват.</p>')
    A(f'<h2>11. Варианти на системите, зона {b.WORST}</h2>' + table([('Вариант', 'Ток, kWh', 'Гориво, kWh', 'Първична, kWh/m²', 'Клас', 'ВИ', 'Изпълнява ли изискването')] + [(v['name'], n0(x['electricity']), n0(x['fuel']), num(x['ep'], 1), x['cls'], pct(x['share']), 'да' if x['cls'] == 'A' and x['share'] >= C['renewable_min'] else 'не') for v in C['variants'] for x in [b.result(b.WORST, v['key'])]], (33, 11, 12, 13, 7, 8, 16)))
    A('<!--page--><h2>12. Какво променя резултата</h2>' + table([('Промяна', 'U стени', 'U таван', 'Нужна топлина, kWh', 'Първична, kWh/m²', 'Клас')] + [(n, num(x['u'][0], 3), num(x['u'][1], 3), n0(x['heat']), num(x['ep'], 1), x['cls']) for n, x in sens], (40, 11, 11, 15, 14, 9)))
    A(f'<p><b>Най-важна е въздушната плътност.</b> При един обем на час вместо {num(fresh)} първичната енергия е {num(leaky["ep"], 1)} kWh/m², а нужната топлина расте от {n0(r["heat"])} на {n0(leaky["heat"])} kWh. Тогава и радиаторите не стигат. Затова се прави тест за въздухопропускливост преди мазилките и настилките.</p>')
    M = moisture.RESULT; A('<h2>13. Влага в елементите</h2>' + table([('Елемент', 'Кондензат за 60 дни, g/m²', 'Може да изсъхне, g/m²', 'Извод')] + [(C['elements'][k]['name'], n0(v['wet']) if v['wet'] else 'няма', n0(v['dry']) if v['wet'] else '', 'изсъхва' if v['wet'] else 'сух') for k, v in M.items()], (40, 24, 22, 14)))
    A(f'<p>По Приложение № 6: −10 °C навън за 60 дни, после 60 дни съхнене.</p><h2>14. Топлинен товар</h2><p>Най-голям е в зона {top}: {num(load[top]["total"] / 1000, 1)} kW при {n0(b.CLIMATE[top]["design"])} °C, от които {num(load[top]["vent"] / 1000, 1)} kW за пресния въздух. Товарите по стаи, радиаторите и котелът са в част „Отопление“.</p>')
    ext = sum(l.length for _, l in e.FACADES); slab = J['Плоча над терасата и входа']['length']
    A('<!--page--><h2>15. Количества</h2>' + table([('Материал', 'Количество'), (f'Графитен EPS {mm("wall")["eps_wall"] * 100:.0f} см по фасадата', f'{num(e.WALL, 0)} м²'), ('EPS 5 см по външните стени на гаража', f'{num(g["wall"], 0)} м²'), ('Каменна вата 8 см към гаража', f'{num(e.SHARED_AREA, 0)} м²'), ('Каменна вата 8 см под плочата над терасата и входа', f'{num(slab, 0)} м²'), (f'Минерална вата {mm("ceiling")["wool_attic"] * 100:.0f} см върху плочата, с ивиците по 1 м над гаража, терасата и входа', f'{num(e.AREA + e.SHARED_LENGTH + slab, 0)} м²'), (f'EPS 150, {mm("floor")["eps_floor"] * 100:.0f} см под замазката', f'{num(e.FLOOR, 0)} м²'), ('XPS 8 см по основите, от +0,44 до −0,60', f'{num(ext * 1.04, 0)} м²'), ('Прозорци и остъклени врати', f'{num(sum(e.GLAZED.values()), 1)} м², {len(e.WINDOWS)} броя')], (75, 25)))
    A('<p class="sub">Чисти площи без фира.</p><h2>16. Изисквания към продуктите</h2>' + items([
        'Декларирана λ: графитен EPS до 0,031, EPS 150 до 0,035, вата за таван до 0,038, вата към гаража до 0,036, XPS до 0,035 W/(mK). Доказва се с декларация за експлоатационни показатели.',
        f'Прозорци: Ug до {num(W["ug"], 1)}, Uf до {num(W["uf"], 1)}, топъл дистанционер, g около {num(W["g"])}, Uw според точка 4.',
        f'Котел на дърва: сезонен к.п.д. поне {num(S["wood"]["efficiency"])}, EN 303-5 клас 5. Климатици: SEER поне {num(S["heat_pump"]["seer"], 1)}.',
        f'Фотоволтаик: модули от {pv["module"] * 1000:.0f} W, инвертор за {num(b.KWP, 2)} kWp. Загряването на водата се настройва между 10 и 15 часа.',
        'Блоковете за зидария са сметнати с λ = 0,52 W/(mK). Блокове с по-ниска λ само подобряват резултата.',
        'Стайни термостати, регулиране по външна температура и изолация на всички тръби.']))
    A('<h2>17. Отворени въпроси</h2>' + items([
        'Климатичната зона и надморската височина се вписват, когато се посочи населеното място.',
        f'Външната изолация излиза {num(e.OUT * 100, 1)} см извън зида. Архитектът проверява застроената площ и отстоянията с нея: площта в разпределението е 329,35 м² по зид.',
        'Конструктивните чертежи още показват бетонна стреха. Тук плочата спира до стената, както е в чертежите на покрива. Бетонна стреха би прекъснала изолацията и конструкторът трябва да уеднакви двете части.',
        'Модулите и ватата добавят товар върху покрива и плочата. Конструкторът го потвърждава.',
        'Част „Пожарна безопасност“ определя ивиците от каменна вата по фасадата и отстоянията до комините.',
        'Камината трябва да взема въздух отвън. При рекуперация това е задължително.',
        'По съобщение на БТА от декември 2026 г. правителството е одобрило промени в ЗЕЕ, които въвеждат сгради с нулеви емисии. Действащият текст се проверява в деня на внасяне на проекта.']))
    A('<h2>18. Норми и метод</h2>' + items([
        'Наредба № РД-02-20-3 от 9.11.2022 г. за техническите изисквания към енергийните характеристики на сгради, с изменението в ДВ, бр. 18 от 2024 г., и Приложения № 1, 3, 4 и 6.', 'Закон за енергийната ефективност, § 1, т. 28.', 'EN ISO 13370 за пода, EN ISO 10077-1 за прозорците, EN ISO 10211 за възлите.',
        'Месечен баланс с отчитане на масата на къщата. Слънцето е намалено със сянката от стрехата, терасата и перголата, а използваният ток от фотоволтаика е сметнат по часове за среден ден от всеки месец.',
        f'Топлинният капацитет е за тежка сграда, {n0(C["capacity"])} J/(m²K). Фотоволтаикът е с коефициент {num(pv["performance"])} и {pct(pv["use"])} от съвпадението по часове.']))
    return ''.join(o)


if __name__ == '__main__': pdf(sys.argv[1], html())
