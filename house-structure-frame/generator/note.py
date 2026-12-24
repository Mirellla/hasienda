"""python note.py OUT.pdf: design note with loads, results and open points, A4."""
import io
import sys

import pymupdf

from bars import *
from draw import num

CSS = '''@font-face{font-family:D;src:url(DejaVuSans.ttf)} @font-face{font-family:D;font-weight:bold;src:url(DejaVuSans-Bold.ttf)}
body{font-family:D;font-size:8.6px;line-height:1.35} h1{font-size:17px;margin:0 0 2px} h2{font-size:11.5px;margin:11px 0 3px} p{margin:3px 0} li{margin:1px 0} .box{background-color:#f3ead2;padding:5px}
table{margin:4px 0;width:100%} th{text-align:left;font-size:8px;background-color:#e3e8ef;padding:2px 4px} td{font-size:8px;padding:2px 4px;border-bottom:0.5px solid #bbb}'''
FONT = '/usr/share/fonts/truetype/dejavu'
pc = lambda v: f'{v * 100:.0f} %'


def table(rows): return '<table>' + ''.join('<tr>' + ''.join(f'<{t}>{c}</{t}>' for c in r) + '</tr>' for t, r in zip(['th'] + ['td'] * len(rows), rows)) + '</table>'
def items(*t): return '<ul>' + ''.join(f'<li>{x}</li>' for x in t) + '</ul>'


def pdf(path, body, footer):
    a = pymupdf.Archive(FONT); page = pymupdf.paper_rect('a4'); b = io.BytesIO(); w = pymupdf.DocumentWriter(b); st = pymupdf.Story(body, user_css=CSS, archive=a); more = 1
    while more: dev = w.begin_page(page); more, _ = st.place(page + (45, 42, -45, -46)); st.draw(dev); w.end_page()
    w.close(); d = pymupdf.open('pdf', b.getvalue())
    for i, pg in enumerate(d, 1): pg.insert_text((45, 820), f'{footer}, стр. {i} от {len(d)}', fontname='D', fontfile=f'{FONT}/DejaVuSans.ttf', fontsize=7)
    d.subset_fonts(); d.save(path, garbage=4, deflate=True); print(footer, len(d), 'стр.')


def html():
    top = lambda D, f: max(((f(v), n) for n, v in D.items())); L, q = roof.L, QTY; ub, nb = top(TB, lambda v: v['u']); ur, nr = top(RB, lambda v: v['u']); uw, nw = top(WD, lambda v: v['u']); uc, nc = top(CD, lambda v: v['u']); p, np_ = top(FD, lambda v: v['p']); pe, ne = top(FD, lambda v: v['pe']); ec, nec = top(FD, lambda v: v['ecc'])
    st = [v['settle'] for v in FD.values()]; lb = lambda k: 'Зе' if k == 'З' else k; f = FD['К15']; soil = C['soil_uls'] * Q['soil_resistance']
    return ''.join((
        '<h1>Конструктивен проект: скелет на къщата</h1><p>Едноетажна къща по разпределение v23. Стоманобетонен скелет с единични фундаменти, рандбалки, подова плоча, шайби, колони и етажна плоча с греди.</p>',
        '<p class="box"><b>За проверка.</b> Не се строи без подпис на конструктор с ППП, технически контрол и геоложки доклад.</p>',
        '<h2>1. Какво е проектирано</h2>', table([('Елемент', 'Размери', 'Чертеж'),
            ('Единични фундаменти', f'{len(EL)} броя в {len(TYPES)} типа, височина 50 см, дъно −1,00; още 3 под перголата', 'КР1, КР2'), ('Рандбалки', '25 см широки, под всеки зид 25 см, дъно −0,36', 'КР1, КР3'), ('Подова плоча', '15 см върху чакъл 20 см, мрежа Ø8/15', 'КР4'), ('Шайби', f'{len(WALLS)} броя, дебелина 25 см, дължина 110 до 165 см', 'КР5, КР6'), ('Колони', f'{len(COLS)} броя: 25/25, 25/30, 25/40, 25/50', 'КР5, КР6'), ('Етажна плоча', f'20 см, от +3,60 до +3,80; армирана по {len(FIELD)} полета, предимно Ø8/20', 'КР7, КР8, КР8а'), ('Греди', '25/50 над всеки зид 25 см, долен ръб +3,30; 25/40 и 25/30 при входа, 25/40 при терасата', 'КР7, КР9'), ('Спецификация и количества', f'{num(q["concrete"], 0)} м³ бетон, {num(KG / 1000, 1)} т стомана и {num(q["mesh"] / 1000, 1)} т мрежа', 'КР10')]),
        '<p>Зидът 25 см е пълнеж и не носи. Преградните стени 12 см стъпват на подовата плоча и нямат греди. Така е и късият зид 25 см по ос З, западно от ос 3: под него подовата плоча е удебелена.</p>',
        '<h2>2. Приети данни</h2>', items(f'Почва: съпротивление {Q["soil_resistance"]} kPa и коравина {C["modulus"]} kN/m³. <b>Приети, не са измерени.</b>', f'Земетръс: ag = {num(Q["seismic_ag"])}g, почвен коефициент {num(Q["seismic_soil"], 1)}, коефициент на поведение q = {num(SE["q"], 1)}, клас DCM.', f'Сняг {num(Q["sk"], 1)} kN/m² върху терена. Покрив {num(Q["roof_dead"])} kN/m² по наклона. Плочата е неизползваема: полезен товар {num(Q["attic"])} kN/m² ({Q["attic"] * 100:.0f} кг/м²).', 'Бетон C25/30, подложен бетон C12/15, стомана B500B.', 'Терен: приет равен на кота ±0,00, без подпочвена вода до −1,10.', 'Норми: EN 1990, 1991, 1992, 1997 и 1998 с българските приложения.'),
        '<h2>3. Как е пресметнато</h2>', items('Плочата с гредите е пресметната по крайни елементи за собствено тегло, покрив, сняг и полезен товар.', 'За земетръса е решен пространствен модел: колони, шайби, греди, рандбалки и фундаменти върху пружини.', 'Взети са случайно усукване 5 % и двете посоки заедно (100 % и 30 %).', 'Коравината на бетона е намалена наполовина заради пукнатини.', 'Усилията в рандбалките и фундаментите са увеличени 1,4 пъти, срязването в шайбите 1,5 пъти.'),
        '<h2>4. Резултати</h2>', table([('Проверка', 'Резултат', 'Допустимо', 'Къде'),
            ('Земетръсна сила в основата', f'{VB:.0f} kN = {num(COEF, 3)} × {MASS["W"]:.0f} kN', '', 'цялата къща'), ('Дял на шайбите', f'{pc(GL["share"][0])} по X, {pc(GL["share"][1])} по Y', 'поне 65 %', ''), ('Междуетажно преместване', f'{num(GL["drift"] * 100)} %', f'{num(GL["lim"] * 100)} %', ''), ('Плъзгане', f'запас {num(GL["slide"])}', 'поне 1,00', ''),
            ('Етажна плоча, армировка', pc(max(SLABU.values())), '100 %', ''), ('Етажна плоча, прогиб', f'{num(DEFL["w"], 1)} мм', f'{num(DEFL["lim"], 1)} мм', ''), ('Греди', pc(ub), '100 %', f'Г-{lb(nb)}'), ('Рандбалки', pc(ur), '100 %', f'РБ-{lb(nr)}'), ('Шайби', pc(uw), '100 %', nw), ('Колони', pc(uc), '100 %', nc),
            ('Почва без земетръс', f'{p:.0f} kPa', f'{Q["soil_resistance"]} kPa', np_), ('Почва при земетръс', f'{pe:.0f} kPa', f'{soil:.0f} kPa', ne), ('Ексцентрицитет на фундамент', num(ec), '0,33 от страната', nec), ('Слягане', f'{min(st):.0f} до {max(st):.0f} мм', '', '')]),
        f'<p>Ръчна сверка на К15: {f["N"]:.0f} kN / ({num(f["bx"], 1)} × {num(f["by"], 1)}) м² = {f["N"] / f["bx"] / f["by"]:.0f} kPa.</p>',
        '<h2>5. Ред на изпълнение</h2>', '<ol><li>Хумус, изкоп, подложен бетон.</li><li>Фундаменти с чакащи пръти за колоните и шайбите.</li><li>Рандбалки, хидроизолация, насип на пластове, чакъл, подова плоча.</li><li>Колони и шайби до +3,30.</li><li>Греди и етажна плоча, наведнъж. Подпорите остават 21 дни.</li><li>Зидария 25 см, вързана с 2Ø6 през 2 реда към колоните и шайбите.</li></ol>',
        '<h2>6. Остава да се потвърди</h2>', items('Геоложки доклад: съпротивление, коравина и ниво на водата. При по-слаба почва фундаментите се увеличават.', 'Денивелация на терена и дълбочина на замръзване за мястото.', 'Някои греди и рандбалки са запълнени почти до 100 %. При промяна на разпределението или на товарите се смята отново.', 'Колоните и покривът на перголата не са пресметнати. Фундаментите ѝ са по конструктивни размери.', 'Покривът е по папка roof: дървена стреха, плоча до външната стена.')))


if __name__ == '__main__': pdf(sys.argv[1], html(), 'Скелет на къщата: обяснителна записка')
