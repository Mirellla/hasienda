"""python sheets.py OUT [КР1 ...]: drawings КР1 to КР10."""
import sys

from ezdxf.enums import TextEntityAlignment as TA

from bars import *
from draw import *

ORANGE, STEELB, WALL, HALL, INS = (240, 200, 130), (190, 208, 230), (150, 60, 60), (246, 247, 249), (250, 226, 150)
AX = {k: l[0] for k, l in LINES.items() if not horiz(l) and '′' not in k and k != '1а'}; AY = {k: l[1] for k, l in LINES.items() if horiz(l) and '′' not in k}
LBL = lambda k: 'Зе' if k == 'З' else k     # буквата З не се различава от цифрата 3
ZE = 'РБ-Зе и Г-Зе са по буквената ос З, РБ-3 и Г-3 са по цифровата ос 3.'
bar_t = lambda bars: ' + '.join(f'{n}Ø{d}' for n, d in bars); cmt = lambda v: f'{v * 100:g}'; pos_t = lambda p: ', '.join(map(str, p)) if isinstance(p, list) else str(p)
line_poly = lambda k: LineString([LINES[k][:2], LINES[k][2:]]).buffer(.125, cap_style='flat')


def axes(p):
    y0 = x0 = -3.2
    for n, x in AX.items(): dx = {'6': -.18, '7': .22}.get(n, 0); p.dash([(x, y0 + .3), (x, 22.9)], 'AXES', 9, 6, 1.5); p.circle(x + dx, y0, .27, 'AXES'); p.text(n, (x + dx, y0), 3.2, bold=True)
    for n, y in AY.items(): dy = {'В': -.1, 'Г': .2}.get(n, 0); p.dash([(x0 + .3, y), (17.9, y)], 'AXES', 9, 6, 1.5); p.circle(x0, y + dy, .27, 'AXES'); p.text(n, (x0, y + dy), 3.2, bold=True)
    X, Y = sorted(AX.values()), sorted(AY.values())
    for a, b in zip(X, X[1:]): p.dim((a, -2.0), (b, -2.0), -4)
    p.dim((X[0], -2.0), (X[-1], -2.0), -11)
    for a, b in zip(Y, Y[1:]): p.dim((-2.0, a), (-2.0, b), 4)
    p.dim((-2.0, Y[0]), (-2.0, Y[-1]), 11)
def plan(code, title, sub, name): s = Sheet(code, title, sub, name); p = Pen(s.sp, scale=50); axes(p); s.view(12, 14, 515, 540, -3.7, -3.75, 50); return s, p
def verticals(p): p.shape(unary_union([B_(r) for r in COLS.values()]), DARK, lw=18); p.shape(unary_union([B_(r) for r in WALLS.values()]), WALL, lw=18)


# тагове на елементите: отместване от центъра
NAME = {'К1': (.35, .45), 'К3': (.0, .45), 'К5': (.5, .3), 'К7': (-.45, .3), 'К8': (.45, .3), 'К9': (-.42, .3), 'К10': (-.42, -.32), 'К11': (.45, .32), 'К15': (.45, -.32), 'К22': (-.45, -.32), 'К21': (.05, -.38), 'К20': (.42, .32), 'К18': (.45, .0), 'К19': (.45, .0), 'К4': (.45, 0), 'К6': (.45, 0), 'К17': (-.45, .32), 'К16': (.0, .36), 'К12': (0, .36), 'К13': (0, .36), 'К2': (.5, .42)}
WNAME = {n: (.42, .0) if v['vert'] else (0, .34) for n, v in WD.items()}; WNAME.update({'Ш1': (.42, -.35), 'Ш3': (.42, .55), 'Ш4': (.42, -.35), 'Ш7': (-.05, -.36)})
def names(p, h=2.6):
    for n, r in EL.items(): d = {**NAME, **WNAME}[n]; x, y = mid(r); p.tag(n, (x + d[0], y + d[1]), h, bold=True, rgb=WALL if n in WALLS else None)


def kr1(out):
    s, p = plan('КР1', 'ПЛАН НА ФУНДАМЕНТИТЕ И РАНДБАЛКИТЕ, М 1:50', 'Размери в сантиметри, коти в метри от терена ±0,00. Дъно на фундаментите −1,00 върху подложен бетон 10 см.', 'KR1-footings-grade-beams')
    for f in FOOT.values(): p.rect(*f, ORANGE, 30)
    for q in VP: p.rect(q[0] - .4, q[1] - .4, q[0] + .4, q[1] + .4, ORANGE, 25)
    for a in VR: p.shape(LineString([a[:2], a[2:]]).buffer(.125, cap_style='square').difference(B_((16.7, 7, 17.0, 17))), CONC, lw=25)
    p.shape(GBA.difference(VERT), CONC, lw=25); p.shape(line_poly('4′').difference(VERT), (228, 231, 235), lw=18, dash=True); verticals(p)
    for n, f in FOOT.items():
        x, y = mid(f); w, h = f[2] - f[0], f[3] - f[1]; q = {'К17': (x - .42, f[1] + .13), 'К22': (x - .45, f[1] + .13)}.get(n, (f[0] + .24, f[1] + .13)); p.text(ftype(n), q, 2.5, bold=True)
    names(p, 2.5)
    for k, v in RB.items():
        i = max(range(len(v['spans'])), key=lambda i: v['spans'][i]['ln']); g = v['spans'][i]; hz = horiz(LINES[k]); x, y = at(LINES[k], (g['s0'] + g['s1']) / 2); p.tag(f'РБ-{LBL(k)}', (x, y + .27) if hz else (x - .27, y), 2.6, 0 if hz else 90, bold=True)
    for q in VP: p.text('ФВ', (q[0] - .6, q[1]), 2.6, bold=True)
    p.tag('РБ-вер. 25/45', (19.2, 8.45), 2.6, bold=True); p.dim((17, 7.72), (21, 7.72), -5); p.dim((21.27, 8.0), (21.27, 16.0), -7)
    for a, b in (((17, 12.0), (21, 12.0)),): p.text('веранда', (19.2, 12.2), 3)
    for n, (x0, x1, y) in {'1': (-1.3, 1.3, 4.6), '2': (6.75, 8.4, 9.6), '3': (3.2, 4.5, 1.7)}.items():
        for x, k in ((x0, 1), (x1, -1)): p.ln([(x, y), (x + .25 * k, y)], 'TEXT', 70); p.text(n, (x + .1 * k, y + .18), 3.4, bold=True)
    x = 545; rows = [('Знак', 'Размер', 'Брой', 'Армировка долу, X и Y', 'Под')]
    for t, m in TYPES.items(): el = [n for n in EL if ftype(n) == m]; rows.append((m, f'{t[0]}/{t[1]}/50', len(el), 'Ø12 през 15 см', 'всички останали колони' if len(el) > 9 and el[0][0] == 'К' else 'всички останали шайби' if len(el) > 6 else ', '.join(el)))
    rows.append(('ФВ', '80/80/40', 3, 'Ø10 през 15 см', 'колони на перголата')); y = s.table(x, 556, (18, 32, 16, 62, 122), rows, 2.4, 5.4)
    rows = [('Рандбалка', 'Сечение', 'Горе', 'Долу', 'Горе над опори', 'Стремена')]
    for k, v in RB.items(): hs = sorted({round(g['h'] * 100) for g in v['spans']}, reverse=True); rows.append((f'РБ-{LBL(k)}', '; '.join(f'25/{h}' for h in hs), bar_t(v['top']), bar_t(v['bot']), '; '.join(f'{e["name"]}: {bar_t(e["bars"])}' for e in v['extra']), 'Ø8/10 и /15'))
    rows.append(('РБ-вер.', '25/45', '2Ø14', '2Ø14', '', 'Ø8/15')); y = s.table(x, y, (28, 38, 32, 32, 88, 32), rows, 2.3, 4.9)
    worst = max(FD.values(), key=lambda v: v['p']); s.lines(x, y + 2, 'ОСНОВНИ ПОЛОЖЕНИЯ', ['Бетон C25/30, подложен бетон C12/15, стомана B500B. Покритие 5 см във фундаментите, 3 см в рандбалките.', f'Прието съпротивление на почвата {Q["soil_resistance"]} kPa. Най-голямо налягане {worst["p"]:.0f} kPa без земетръс.', 'Почвата и водата се потвърждават с геоложки доклад преди изкопа.', 'Рандбалките са с дъно −0,36. Горен ръб: къща +0,44, гараж, склад и котелно +0,26.', 'РБ-1а минава под подовата плоча, горен ръб +0,11. ' + ZE, 'РБ-А′ и рандбалките на верандата: от −0,16 до +0,29. РБ-К′: от −0,16 до +0,44.', 'По ос 4′ няма рандбалка: връзката е ребро 25/45 на плочата на площадката.', 'Червено: шайби. Черно: колони. Оранжево: фундаменти.', 'Чакащите пръти на колоните и шайбите се поставят преди бетонирането.'], 2.5, 4.6); s.save(out)


def ground(p, x0, x1, top, floor):
    h, gr = C['ground_slab']['h'], C['ground_slab']['gravel']; p.rect(x0, top - h - gr, x1, top - h, GRAVEL, 9); p.rect(x0, top - h, x1, top, CONC, 25); p.bar([(x0 + .04, top - .045), (x1 - .02, top - .045)], 35)
    k = x0 + .08
    while k < x1 - .04: p.dot(k, top - .054, .005); k += .15
    if floor: p.rect(x0, top, x1, top + .10, INS, 9); p.rect(x0, top + .10, x1, top + .16, LEAN, 9)
def gb_section(p, title, top, bot, left, right, top_bars, bot_bars, wall=True):
    """Grade beam between two sides: ('out',) or ('floor', level, screed); under-slab beams carry the slab across."""
    e = 1.0; h = top - bot; under = not wall
    for side, k in ((left, -1), (right, 1)):
        y = 0 if side[0] == 'out' else side[1] - C['ground_slab']['h'] - C['ground_slab']['gravel']; a, b = sorted((k * .125, k * e)); p.fill([(a, bot - .3), (b, bot - .3), (b, y), (a, y)], SOIL)
        if side[0] == 'out': p.ln([(a, 0), (b, 0)], lw=60)
        elif not under: a, b = sorted((k * .145, k * e)); ground(p, a, b, side[1], side[2]); a, b = sorted((k * .125, k * .145)); p.rect(a, side[1] - .15, b, side[1], INS, 9)
    p.fill([(-.125, bot - .3), (.125, bot - .3), (.125, bot), (-.125, bot)], SOIL); p.rect(-.175, bot - .1, .175, bot, LEAN, 13); p.rect(-.125, bot, .125, top, CONC, 40)
    if under: p.rect(-e, top - .2, -.125, top, GRAVEL, 9); p.rect(.125, top - .2, e, top, GRAVEL, 9); p.rect(-e, top, e, top + .15, CONC, 25); p.bar([(-e + .02, top + .105), (e - .02, top + .105)], 35)
    if wall:
        p.rect(-.125, top, .125, top + .5, BLOCK, 25); p.ln([(-.125, top + .24), (.125, top + .24)], 'MASONRY', 9); p.ln([(-.125, top + .006), (.125, top + .006)], lw=70, color=1)
    p.bar([(-.095, bot + .03), (.095, bot + .03), (.095, top - .03), (-.095, top - .03)], 40, True)
    for n, y in ((top_bars, top - .047), (bot_bars, bot + .047)):
        for i in range(n): p.dot(-.078 + .156 * i / (n - 1), y, .009, y > 0)
    for u in (-.081, .081): p.dot(u, (top + bot) / 2, .007)
    p.text(title, (0, 1.15), 3.4, bold=True); p.dim((-.125, bot - .1), (.125, bot - .1), -4)
    for y in (bot, top): p.text(lvl(y), (-e - .06, y + .035), 2.4, align=TA.MIDDLE_RIGHT); p.ln([(-e - .3, y), (-e - .02, y)], 'DIMENSIONS', 9)


def pos(el, i=0, **k): return [r for r in ROWS if r['el'] == el and all(r[a] == b for a, b in k.items())][i]['pos']
def kr2(out):
    s = Sheet('КР2', 'ДЕТАЙЛИ НА ФУНДАМЕНТИ И РАНДБАЛКИ, М 1:20', 'Размери в сантиметри, коти в метри. Местата на разрези 1 до 3 са показани в КР1. Позициите са от спецификацията в КР10.', 'KR2-footing-details'); sp = s.sp; F0, F1 = LV['founding'], FTOP; ox = 0
    def pad(o, a, b, col, name, bars_, sx, sy, w):
        """Plan over section of one footing; the section is cut along the longer side."""
        p = Pen(sp, o, 0, 20); p.rect(-a / 2, -b / 2, a / 2, b / 2, CONC, 35)
        for L, M_, f in ((a, b, lambda u, v: (v, u)), (b, a, lambda u, v: (u, v))):
            n = math.ceil((L - .1) / FBAR[1]) + 1
            for i in range(n): u = -L / 2 + .05 + (L - .1) * i / (n - 1); p.bar([f(-M_ / 2 + .05, u) if f(1, 0) == (0, 1) else f(-M_ / 2 + .05, u), f(M_ / 2 - .05, u)] if f(1, 0) != (0, 1) else [(u, -M_ / 2 + .05), (u, M_ / 2 - .05)], 25)
        p.rect(-col[0] / 2, -col[1] / 2, col[0] / 2, col[1] / 2, (165, 170, 178), 35); [p.dot(*q, .011) for q in bars_]; p.dim((-a / 2, -b / 2), (a / 2, -b / 2), -4); p.dim((-a / 2, -b / 2), (-a / 2, b / 2), 4); p.text(f'{name}: план', (0, b / 2 + .12), 3.4, bold=True); s.view(sx, sy, w, 95, o - w / 100, -.95, 20)
        q = Pen(sp, o, 10, 20); e = a / 2 + .2; q.fill([(-e, F0 - .2), (e, F0 - .2), (e, 0), (-e, 0)], SOIL); q.rect(-a / 2 - .05, F0 - .1, a / 2 + .05, F0, LEAN, 13); q.rect(-a / 2, F0, a / 2, F1, CONC, 35); c = col[0] / 2; q.rect(-e, BB, e, H0, (222, 225, 230), 25); q.rect(-c, F1, c, 1.45, CONC, 35)
        q.bar([(-a / 2 + .05, F0 + .25), (-a / 2 + .05, F0 + .056), (a / 2 - .05, F0 + .056), (a / 2 - .05, F0 + .25)], 50); n = math.ceil((a - .1) / FBAR[1]) + 1
        for i in range(n): q.dot(-a / 2 + .05 + (a - .1) * i / (n - 1), F0 + .073, .008)
        xs = sorted({round(u, 3) for u, _ in bars_})
        for u in xs: k = 1 if u > 0 else -1; q.bar([(u, 1.25), (u, F0 + .09)] + ([(u + k * .2, F0 + .09)] if u in (xs[0], xs[-1]) else []), 40)
        y = F0 + .12
        while y < 1.4: q.bar([(-c + .03, y), (c - .03, y)], 20); y += .10 if col[0] < 1 else .15
        for y in (F0, F1, BB, H0): q.text(lvl(y), (-e - .05, y + .035), 2.4, align=TA.MIDDLE_RIGHT); q.ln([(-e - .28, y), (-e, y)], 'DIMENSIONS', 9)
        q.ln([(-e, 0), (-c, 0)], lw=13); q.ln([(c, 0), (e, 0)], lw=13); q.text('рандбалка', (e - .22, .3), 2.3); q.dim((-a / 2, F0 - .1), (a / 2, F0 - .1), -4); q.text(f'{name}: разрез', (0, 1.58), 3.4, bold=True); s.view(sx, sy - 158, w, 152, o - w / 100, 10 - 1.4, 20)
        q.note((a / 2 - .2, F0 + .056), (a / 2 - .32, F0 + .34), f'поз. {pos(name)}', 2.4); return q
    c25 = [(u, v) for u in (-.081, 0, .081) for v in (-.081, 0, .081) if u or v]; q = pad(0, 1.3, 1.3, (.25, .25), 'Ф1', c25, 12, 445, 118); q.note((.081, .9), (.2, 1.1), f'поз. {pos("К")}', 2.4); q = pad(6, 1.5, 1.5, (.25, .25), 'Ф2', c25, 134, 445, 122); q.note((.081, .9), (.2, 1.1), f'поз. {pos("К")}', 2.4)
    wb = [(sg * (.75 - y), v) for y, _ in wall_bars(1.5)[0][:3] for sg in (-1, 1) for v in (-.079, .079)] + [(y - .75, v) for y, _ in wall_bars(1.5)[0][3:-3] for v in (-.079, .079)]
    q = pad(12, 2.7, 1.5, (1.5, .25), 'Ф4', wb, 258, 445, 190); q.note((.7, 1.0), (.82, 1.15), f'поз. {pos("Ш")}: 6Ø16', 2.4); q.note((.2, 1.1), (.82, .95), f'поз. {pos("Ш", 2)}: 10Ø12', 2.4)
    for i, a in enumerate((('РАЗРЕЗ 1-1: ОС 1', .26, BB, ('out',), ('floor', .26, False), 3, 4), ('РАЗРЕЗ 2-2: ОС 3', .44, BB, ('floor', .26, False), ('floor', .44, True), 4, 4), ('РАЗРЕЗ 3-3: ОС 1а', .11, BB, ('floor', .26, False), ('floor', .26, False), 2, 2, False))):
        g = Pen(sp, 20 + 5 * i, 0, 20); gb_section(g, *a); s.view(16 + 135 * i, 145, 132, 125, 20 + 5 * i - 1.36, -1.0, 20)
        if i == 0: g.note((.09, -.1), (.25, .5), f'стремена Ø8, поз. {RB["1"]["st"][8, round(.62, 2)]}', 2.4); g.text('хидроизолация и XPS 8 см', (-.6, .62), 2.3); g.ln([(-.5, .55), (-.125, .1)], 'TEXT', 9)
        if i == 1: g.text('10 см изолация, 6 см замазка', (.62, .72), 2.3)
    s.lines(450, 556, 'РЕД НА ИЗПЪЛНЕНИЕ', ['1. Отнемане на хумуса 30 см. Изкоп до −1,10 под фундаментите и до −0,46 под рандбалките.', '2. Приемане на дъното от геолог или конструктор. Подложен бетон C12/15, 10 см.', '3. Армировка на фундаментите и чакащи пръти на колоните и шайбите. Бетониране до −0,50.', '4. Колони и шайби до дъното на рандбалките, −0,36. Работната фуга се почиства и навлажнява.', '5. Рандбалки: армировка, кофраж, бетониране наведнъж по цялата ос.', '6. Хидроизолация и XPS 8 см по външното лице и под зидарията.', '7. Обратен насип на пластове по 20 см до 95 % по Проктор, чакъл 20 см, фолио и подова плоча.'], 2.6, 5)
    s.lines(450, 500, 'АРМИРАНЕ', ['Надлъжните пръти на рандбалките минават през колоните и шайбите без прекъсване.', 'В крайните опори прътите се огъват 25 см във вертикалния елемент.', 'Снаждане 50Ø: горните пръти в средата на отвора, долните при опорите.', 'Стремена на рандбалките: Ø8/10 на 1,00 м от всяка опора, Ø8/15 в средата, където КР3 го показва.', 'Стремената на колоните и шайбите продължават във възела и до фундамента.', 'По 1Ø12 на двете лица в средата на височината на рандбалките.', 'Ф3 е 150/250 и се армира като Ф4.'], 2.6, 5)
    d = GL; s.lines(450, 440, 'ПРОВЕРКИ', [f'Най-голямо налягане без земетръс: {max(v["p"] for v in FD.values()):.0f} kPa при прието съпротивление {Q["soil_resistance"]} kPa.', f'При земетръс, върху ефективната площ: {max(v["pe"] for v in FD.values()):.0f} kPa при допустими {C["soil_uls"] * Q["soil_resistance"]:.0f} kPa.', f'Най-голям ексцентрицитет: {max(v["ecc"] for v in FD.values()):.2f} от страната при допустими 0,33.'.replace('.', ',', 1), f'Плъзгане при земетръс: запас {num(d["slide"], 1)} пъти.', f'Очаквано слягане: {min(v["settle"] for v in FD.values()):.0f} до {max(v["settle"] for v in FD.values()):.0f} мм.'], 2.6, 5); s.save(out)


def elevation(p, k, v, pre):
    """One continuous beam at 1:50: supports, bars, stirrup zones and clear spans."""
    sp_ = v['spans']; e0, e1 = sp_[0]['a'], sp_[-1]['b']; o = e0[1]; L = e1[2] - o; T = sp_[0]['top'] if pre == 'РБ' else 0; q = lambda s: s - o; hmax = max(g['h'] for g in sp_)
    for g in sp_: t = g['top'] - max(x['top'] for x in sp_) if pre == 'РБ' else 0; p.rect(q(g['a'][1]) if g is sp_[0] else q(g['s0']), t - g['h'], q(g['b'][2]), t, CONC, 25)
    sup = [sp_[0]['a']] + [g['b'] for g in sp_]
    for n, a, b, *_ in sup: p.rect(q(a), -hmax - .30, q(b), -hmax, (222, 190, 190) if n in WALLS else (190, 194, 200), 18); p.text(n, (q((a + b) / 2), -hmax - .42), 2.3, bold=True)
    if pre == 'Г': p.dash([(0, -H), (L, -H)], 'CONCRETE', 9)
    lo = [-g['h'] + (g['top'] - max(x['top'] for x in sp_) if pre == 'РБ' else 0) for g in sp_]; p.bar([(.04, -.25), (.04, -.05), (L - .04, -.05), (L - .04, -.25)], 40, top=True); p.bar([(.06, -hmax + .22), (.06, -hmax + .05), (L - .06, -hmax + .05), (L - .06, -hmax + .22)], 40)
    for x in v['extra']: a, b = q(x['face'][0]) - (x['left'] or 0) + (.04 if x['left'] is None else 0), q(x['face'][1]) + (x['right'] or 0) - (.04 if x['right'] is None else 0); p.bar([(a, .10), (b, .10)], 40, top=True); p.text(f'{bar_t(x["bars"])} поз. {x["pos"]}, L={num(x["len"])}', ((a + b) / 2, .21), 2.1)
    for g, r in zip(sp_, v['rows']):
        z = min(1.0 if pre == 'РБ' else .75, g['ln'] / 2); s0, s1 = q(g['s0']), q(g['s1']); y = s0 + .05
        while y < s1 - .02: p.bar([(y, -.03), (y, -hmax + .03)], 9); y += .10 if y < s0 + z or y > s1 - z - .1 else r['mid']
        p.dim((s0, -hmax - .55), (s1, -hmax - .55), -1.2); full = r['mid'] == .10 or g['ln'] <= 2 * z; t = f'Ø{r["ds"]}/10' if full else f'Ø{r["ds"]}/10, /{r["mid"] * 100:.0f}, /10'; p.text(t, ((s0 + s1) / 2, -hmax - .20), 2.0)
    sec = '; '.join(f'25/{h:g}' for h in sorted({round(g['h'] * 100) for g in sp_}, reverse=True)); y = .60 if v['extra'] else .42; p.text(f'{pre}-{LBL(k)}   {sec}', (0, y), 3, align=TA.LEFT, bold=True); p.text(f'горе {bar_t(v["top"])} поз. {pos_t(v["pos"]["горе"])}, долу {bar_t(v["bot"])} поз. {pos_t(v["pos"]["долу"])}', (0, y - .17 if v['extra'] else y - .17), 2.2, align=TA.LEFT); return L


def elevations(s, D, pre, y, dy, base):
    """Rows of beams across the sheet, longest first; returns the free y."""
    todo = sorted(D, key=lambda k: -(D[k]['spans'][-1]['b'][2] - D[k]['spans'][0]['a'][1])); x0, W, i = 16, 805, 0
    while todo:
        x = x0
        for k in list(todo):
            L = max(D[k]['spans'][-1]['b'][2] - D[k]['spans'][0]['a'][1], 3.3); w = L * 20 + 6
            if x + w > x0 + W: continue
            todo.remove(k); p = Pen(s.sp, (x - x0) / 20, -i * 5 + base, 50); elevation(p, k, D[k], pre); s.view(x - 3, y - dy, w + 4, dy, (x - x0) / 20 - .15, -i * 5 + base + .86 - dy / 20, 50); x += w + 8
        y -= dy + 1; i += 1
    return y


def cut(p, x, w, h, top, bot, head, lines, slab=0, mids=(), r=.008, links=()):
    c = .03
    if slab: p.rect(x - .2, h - slab, x + w + .2, h, CONC, 0); p.ln([(x - .2, h), (x + w + .2, h)], lw=35); p.ln([(x - .2, h - slab), (x, h - slab), (x, 0), (x + w, 0), (x + w, h - slab), (x + w + .2, h - slab)], lw=35); p.fill([(x, 0), (x + w, 0), (x + w, h), (x, h)], CONC)
    else: p.rect(x, 0, x + w, h, CONC, 35)
    p.bar([(x + c, c), (x + w - c, c), (x + w - c, h - c), (x + c, h - c)], 40, True); q = c + .008 + r
    for n, y in ((top, h - q), (bot, q)):
        for i in range(n): p.dot(x + q + (w - 2 * q) * i / (n - 1), y, r, y > h / 2 and slab)
    for y in mids: p.dot(x + q, y, r); p.dot(x + w - q, y, r)
    for a, b in links: p.bar([(x + a[0], a[1]), (x + b[0], b[1])], 22)
    p.text(head, (x + w / 2, h + .07), 3, bold=True); p.dim((x, 0), (x + w, 0), -4.5); p.dim((x, 0), (x, h), 3.5 if not slab else 24)
    for i, t in enumerate(lines): p.text(t, (x + w / 2, -.12 * (p.mm if p.mm > 1 else 1) ** .7 - .04 * p.mm * i), 2.3)


def sections(D, pre):
    """Beams grouped by height and main bars: [((h, top, bottom), names)]."""
    g = defaultdict(list)
    for k, v in D.items(): g[max(round(x['h'] * 100) for x in v['spans']), v['top'], v['bot']].append(f'{pre}-{LBL(k)}')
    return sorted(g.items(), key=lambda t: (-t[0][0], len(t[0][1]), t[0][1], t[0][2]))
names_ = lambda ks: [', '.join(ks[i:i + 4]) for i in range(0, len(ks), 4)]


def kr3(out):
    s = Sheet('КР3', 'РАНДБАЛКИ: АРМИРОВКА, М 1:50 И М 1:20', 'Размери в сантиметри, дължини на прътите в метри. Синьо: горни пръти. Лилаво: долни пръти и стремена. Позициите са от КР10.', 'KR3-grade-beams'); y = elevations(s, RB, 'РБ', 556, 54, 0)
    p = Pen(s.sp, 60, 0, 20); g = sections(RB, 'РБ')
    for i, ((h, t, b), ks) in enumerate(g): cut(p, i * 1.03, .25, h / 100, sum(n for n, _ in t), sum(n for n, _ in b), f'25/{h}', (f'горе {bar_t(t)}', f'долу {bar_t(b)}', *names_(ks)), 0, (h / 200,), .009)
    s.view(16, y - 82, 805, 78, 59.75, -.62, 20)
    s.lines(16, y - 96, 'БЕЛЕЖКИ', [ZE, 'Бетон C25/30, стомана B500B, покритие 3 см. Стремената са двусрезни, с куки 135°.', 'Броят и дължината на всеки прът са в КР10. Допълнителните пръти лягат между основните.', 'РБ-вер. (веранда) е 25/45 с 2Ø14 горе, 2Ø14 долу и Ø8/15.', 'Усилията от земетръс са увеличени 1,4 пъти, за да останат рандбалките здрави, когато шайбите се пукат.'], 2.6, 5); s.save(out)


def kr4(out):
    s, p = plan('КР4', 'ПОДОВА ПЛОЧА ВЪРХУ НАСИП, М 1:50', 'Плоча 15 см върху трамбован чакъл 20 см. Размери в сантиметри, коти в метри: горен ръб на бетона.', 'KR4-ground-slab'); p.shape(GBA.union(line_poly('4′')), (236, 237, 240), lw=9)
    for a in VR: p.shape(LineString([a[:2], a[2:]]).buffer(.125, cap_style='square'), (236, 237, 240), lw=9)
    for k, c in (('garage', (232, 224, 208)), ('house', (226, 234, 242)), ('out', (228, 238, 226))): p.shape(FLOORS[k], c, lw=25)
    p.shape(MAS_AREA.difference(VERT), BLOCK, 'MASONRY', 9); verticals(p); joints = [((.25, 5.0), (3.725, 5.0)), ((3.975, 3.5), (7.45, 3.5)), ((.25, 3.5), (3.725, 3.5)), ((3.85, -.05), (3.85, 3.25)), ((3.85, 3.75), (3.85, 6.75)), ((3.9, 7.0), (3.9, 10.75)), ((12.3, 7.5), (12.3, 12.87)), ((7.7, 10.3), (16.75, 10.3)), ((4.35, 15.1), (4.35, 20.45)), ((4.3, 11.0), (4.3, 14.85)), ((11.4, 16.75), (11.4, 21.75)), ((13.4, 1.75), (13.4, 7.25)), ((7.7, 4.4), (10.5, 4.4)), ((17.0, 12.0), (20.75, 12.0)), ((12.88, 14.9), (16.75, 14.9)), ((12.3, 12.87), (12.3, 12.87))]; joints.pop(); joints.pop(0)
    for w in LOOSE: e = (G['thick'][0] - .25) / 2; p.dash([(w[0], w[1] - e), (w[2], w[1] - e)], 'CONCRETE', 25); p.dash([(w[0], w[3] + e), (w[2], w[3] + e)], 'CONCRETE', 25); p.ln([(w[0], w[1] - e), (w[0], w[3] + e)], lw=25); p.note((w[0] + .1, w[3] + e), (w[0] - .1, w[3] + .8), 'удебеление под зида', 2.3)
    for a, b in joints: p.dash([a, b], 'REBAR', 35, 4, 1.5)
    for t, l, q in (('гараж', .26, (2.0, 2.2)), ('склад', .26, (2.1, 9.2)), ('котелно', .26, (6.4, 8.9)), ('антре', .44, (9.1, 5.6)), ('кабинет', .44, (12.0, 4.0)), ('хол и кухня', .44, (10.2, 9.2)), ('детска', .44, (2.8, 13.0)), ('детска', .44, (2.8, 18.0)), ('спалня', .44, (13.4, 19.4)), ('коридор', .44, (9.2, 15.7)), ('веранда', .44, (19.0, 10.0)), ('тераса', .44, (16.15, 19.3)), ('вход', .44, (9.1, .7))): p.text(t, q, 3, bold=True); p.text(lvl(l), (q[0], q[1] - .36), 2.6)
    p.text('пукнатинни фуги', (6.0, 3.68), 2.3); p.rect(6.7, 10.0, 7.45, 10.75, None, 25); p.note((6.75, 10.1), (5.9, 9.9), 'удебеление под комин', 2.3, True); p.rect(10.5, 7.5, 11.3, 8.2, None, 25); p.note((11.2, 8.1), (11.5, 8.5), 'удебеление под комин', 2.3)
    q = Pen(s.sp, 60, 0, 10); q.rect(0, 0, 1.1, .20, GRAVEL, 18); q.rect(0, .20, 1.1, .35, CONC, 35); q.ln([(0, .203), (1.1, .203)], lw=50, color=5); q.bar([(.03, .305), (1.07, .305)], 40); [q.dot(.08 + .15 * i, .296, .005) for i in range(7)]; q.rect(0, .35, 1.1, .45, INS, 18); q.rect(0, .45, 1.1, .51, LEAN, 18); q.ln([(.62, .35), (.62, .31)], lw=50)
    for y, t in ((.48, 'замазка и настилка 6 см (само в къщата)'), (.40, 'топлоизолация 10 см (само в къщата)'), (.305, 'мрежа Ø8/15/15, горе, покритие 4 см'), (.24, 'бетон C25/30, 15 см'), (.202, 'полиетиленово фолио 0,2 мм'), (.10, 'трамбован чакъл 20 см, Ev2 ≥ 45 MPa')): q.note((1.06, y), (1.18, y), t, 2.5)
    s.P.text('СЛОЕВЕ, М 1:10', (545, 552), 3.6, align=TA.LEFT, bold=True); s.view(545, 485, 230, 62, 59.98, -.06, 10); a = QTY['a']; y = s.table(545, 470, (90, 34, 40), [('Поле', 'Площ, м²', 'Бетон, м³'), *[(t, num(a[k], 1), num(a[k] * .15, 1)) for k, t in (('garage', 'Гараж, склад, котелно, +0,26'), ('house', 'Къща, +0,44'), ('out', 'Веранда, тераса, вход, +0,44'))], ('Общо', num(sum(a.values()), 1), num(QTY['ground'], 1))], 2.6, 6)
    s.lines(545, y, 'ОСНОВНИ ПОЛОЖЕНИЯ', ['Плочата лежи върху насипа и не е свързана с рандбалките: ивица XPS 2 см по контура.', 'Насипът се уплътнява на пластове по 20 см до 95 % по Проктор.', 'Мрежа Ø8/15/15 от B500B, застъпване 40 см. Реже се през една жица при фугите.', 'Пукнатинни фуги: рязане 4 см до 24 часа след бетонирането, по червените линии.', 'Под комините: плоча 30 см, 80/80 см, с Ø10/15 долу в двете посоки.', 'Подът на гаража е с наклон 1 % към вратите.', 'Верандата, терасата и входът са с наклон 1,5 % навън.', f'Под зида по ос З, западно от ос 3: удебеляване {G["thick"][0] * 100:.0f}/{G["thick"][1] * 100:.0f} см, 3Ø12 долу и Ø8/20.', 'По ос 4′ плочата на входа завършва с ребро 25/45: 4Ø12 и Ø8/15.', 'Тръбите минават под плочата, преди чакъла, в защитна тръба през рандбалките.']); s.save(out)


def kr5(out):
    s, p = plan('КР5', 'ПЛАН НА КОЛОНИТЕ И ШАЙБИТЕ, М 1:50', 'Поглед над подовата плоча. Червено: шайби 25 см. Черно: колони. Бледо: пълнежен зид 25 см, който се зида след скелета. Размери в сантиметри.', 'KR5-columns-shear-walls'); m_ = MAS_AREA.difference(VERT); p.shape(m_.difference(OPEN_AREA), BLOCK, 'MASONRY', 9); p.shape(m_.intersection(OPEN_AREA), None, 'MASONRY', 9, True); verticals(p); names(p, 2.7)
    for n, r in WALLS.items():
        if WD[n]['vert']: p.dim((r[0], r[1]), (r[0], r[3]), 3.5)
        else: p.dim((r[0], r[1]), (r[2], r[1]), -3.5) if n != 'Ш7' else p.dim((r[0], r[3]), (r[2], r[3]), 3.5)
    rows = [('Шайба', 'Дължина', 'V, kN', 'носи', 'M, kNm', 'носи', 'Използване')]
    for n, v in WD.items(): rows.append((n, cmt(round(v['l'], 2)), f'{v["V"]:.0f}', f'{v["VRd"]:.0f}', f'{v["M"]:.0f}', f'{v["MRd"]:.0f}', f'{v["u"] * 100:.0f} %'))
    y = s.table(545, 552, (24, 28, 26, 26, 28, 28, 34), rows, 2.4, 5.2); rows = [('Сечение', 'Надлъжна', 'Стремена', 'Брой', 'Колони')]
    for (a, k, d), ns in sorted(CTYPE.items()): rows.append((f'25/{a * 100:.0f}', f'{k}Ø{d}', 'Ø8/10', len(ns), ', '.join(ns) if len(ns) < 9 else 'останалите'))
    y = s.table(545, y, (28, 30, 30, 20, 60), rows, 2.4, 5.2); g = GL
    y = s.lines(545, y, 'ЗЕМЕТРЪС', [f'Сила в основата: {VB:.0f} kN във всяка посока (ag = {num(Q["seismic_ag"])}g, q = {num(SE["q"], 1)}).', f'Шайбите поемат {g["share"][0] * 100:.0f} % от нея по X и {g["share"][1] * 100:.0f} % по Y, колоните останалото.', f'Преместване на плочата: до {num(max(g["d"]) * SE["q"], 0)} мм. Междуетажно {num(g["drift"] * 100)} % при допустими 0,50 %.', 'Срязващата сила в шайбите е увеличена 1,5 пъти (EN 1998-1, 5.4.2.4).'])
    s.lines(545, y, 'ОСНОВНИ ПОЛОЖЕНИЯ', ['Бетон C25/30, стомана B500B, покритие 3 см.', 'Колоните и шайбите се бетонират до долния ръб на гредите, +3,30.', 'Зидът е пълнеж и не носи: зида се след декофриране на плочата.', 'Късият зид по ос З, западно от ос 3, стъпва на удебелена подова плоча.', 'Зидът се връзва с 2Ø6 през 2 реда, 50 см навътре, от всяка колона и шайба.', 'Между зида и гредата остават 2 см, запълнени с еластична пяна.', 'Шайба не се пробива и не се къса за инсталации.', 'Остатъкът до гаражните врати при К1 и К3 (20 см) се дозижда.']); s.save(out)


def kr6(out):
    s = Sheet('КР6', 'КОЛОНИ И ШАЙБИ: АРМИРОВКА, М 1:20 И М 1:10', 'Размери в сантиметри, коти в метри. Позициите са от спецификацията в КР10.', 'KR6-column-wall-details'); sp = s.sp; T0 = LV['slab_top']
    def side(o, c, xs, title, sx, w, wall):
        p = Pen(sp, o, 0, 20); a = c / 2 + (.55 if wall else .5); p.rect(-a - .1, LV['founding'], a + .1, FTOP, ORANGE, 30); p.rect(-a, BB, a, H0, (222, 225, 230), 25); p.rect(-a, SOFFIT, a, T0, (222, 225, 230), 25); p.dash([(-a, T0 - H), (a, T0 - H)], lw=13); p.rect(-c / 2, FTOP, c / 2, T0, CONC, 35)
        for i, x in enumerate(xs):
            k = 1 if x > 0 else -1; q = x - k * .022; end = i in (0, len(xs) - 1); p.bar([(x, H0 + (.88 if wall and (i < 3 or i > len(xs) - 4) else .77)), (x, LV['founding'] + .08)] + ([(x + k * .25, LV['founding'] + .08)] if end else []), 40); p.bar([(q, H0 + .02), (q, TOPZ)] + ([(q - k * .2, TOPZ)] if end else []), 40, top=True)
        y = LV['founding'] + .12; st = .15 if wall else .10
        while y < TOPZ: p.bar([(-c / 2 + .03, y), (c / 2 - .03, y)], 18); y += st
        if wall:
            y = FTOP + .05
            while y < TOPZ: [p.bar([(sg * (c / 2 - .03), y), (sg * (c / 2 - .37), y)], 13) for sg in (-1, 1)]; y += .10
        for t in (LV['founding'], FTOP, BB, H0, SOFFIT, T0): p.text(lvl(t), (-a - .16, t + .04), 2.4, align=TA.MIDDLE_RIGHT); p.ln([(-a - .42, t), (-a - .12, t)], 'DIMENSIONS', 9)
        p.text(title, (0, T0 + .24), 3.4, bold=True); p.dim((-c / 2, T0), (c / 2, T0), 3) if wall else None; s.view(sx, 292, w, 262, o - a - .5, -1.1, 20); return p, a
    p, a = side(0, .25, (-.079, 0, .079), 'КОЛОНА 25/25', 14, 112, False); p.note((.07, 1.05), (.22, 1.0), 'снаждане 77', 2.4); p.note((.079, -.2), (.2, -.72), f'поз. {pos("К")}', 2.4); p.note((.05, 2.6), (.22, 2.65), f'поз. {pos("К", 1)}', 2.4); p.note((.09, 1.9), (.22, 1.95), f'поз. {pos("К", 2)}, Ø8/10', 2.4)
    xs = sorted(y - .75 for y, _ in wall_bars(1.5)[0]); p, a = side(8, 1.5, xs, 'ШАЙБА 150', 130, 186, True); p.note((.70, 2.6), (.82, 2.65), f'поз. {pos("Ш", 1)}, Ø16', 2.4); p.note((.2, 2.3), (.82, 2.35), f'поз. {pos("Ш", 3)}, Ø12', 2.4); p.note((.3, 1.5), (.82, 1.55), f'поз. {pos("Ш", dims=(.19, 1.44))}, Ø10/15', 2.4); p.note((.6, 1.2), (.82, 1.2), f'поз. {pos("Ш", d=8, shape="O")}, Ø8/10', 2.4)
    s.P.text('НАПРЕЧНИ СЕЧЕНИЯ, М 1:10', (330, 552), 3.6, align=TA.LEFT, bold=True); p = Pen(sp, 30, 0, 10); m = .125
    cut(p, .1, .25, .25, 3, 3, '25/25', ('8Ø14', 'Ø8/10 и 2 връзки'), 0, (.125,), .007, (((.03, m), (.22, m)), ((m, .03), (m, .22)))); cut(p, .62, .25, .30, 3, 3, '25/30: К19', ('8Ø14', 'Ø8/10 и 2 връзки'), 0, (.15,), .007, (((.03, .15), (.22, .15)), ((m, .03), (m, .27))))
    cut(p, 1.14, .25, .40, 3, 3, '25/40', ('10Ø16', 'Ø8/10 и 3 връзки'), 0, (.149, .251), .008, (((.03, .149), (.22, .149)), ((.03, .251), (.22, .251)), ((m, .03), (m, .37)))); cut(p, 1.66, .25, .50, 3, 3, '25/50', ('10Ø16', 'Ø8/10 и 3 връзки'), 0, (.182, .318), .008, (((.03, .182), (.22, .182)), ((.03, .318), (.22, .318)), ((m, .03), (m, .47)))); s.view(330, 462, 210, 84, 29.98, -.22, 10)
    p = Pen(sp, 40, 0, 10); types = sorted({round(v['l'], 2) for v in WD.values()})
    for i, l in enumerate(types):
        y = -.72 * i; bars, nw = wall_bars(l); p.rect(0, y, l, y + .25, CONC, 35); p.bar([(.03, y + .03), (l - .03, y + .03), (l - .03, y + .22), (.03, y + .22)], 40, True)
        for x0 in (.03, l - .37): p.bar([(x0, y + .03), (x0 + .34, y + .03), (x0 + .34, y + .22), (x0, y + .22)], 40, True)
        for x, ar in bars: r = .008 if ar > 2 * A1[14] else .006; p.dot(x, y + .046, r); p.dot(x, y + .204, r); p.bar([(x, y + .03), (x, y + .22)], 13)
        ns = [n for n, v in WD.items() if abs(v['l'] - l) < .006]; p.text(f'ШАЙБА {l * 100:.0f}: ' + (', '.join(ns) if len(ns) < 5 else 'останалите 10'), (0, y + .33), 3, align=TA.LEFT, bold=True); p.text(f'край 6Ø16 и Ø8/10; среда {2 * nw}Ø12; хоризонтална Ø10/15; връзки Ø8', (0, y - .17), 2.3, align=TA.LEFT); p.dim((0, y), (l, y), -4.5); p.dim((l, y), (l, y + .25), -4)
    s.view(560, 262, 195, 290, 39.94, -2.4, 10); s.lines(330, 440, 'БЕЛЕЖКИ', ['Бетон C25/30, стомана B500B, покритие 3 см.', 'Стремената и връзките са с куки 135°, 10Ø.', 'Снаждане 55Ø над подовата плоча, само там.', 'В краищата на шайбите: 6Ø16 на дължина 40 см.', 'Хоризонталната армировка обхваща краищата.', 'Връзките в средата са през 30 см по височина.', 'Стремената минават и през възлите с гредите.', 'Прътите се огъват 25 см в горния край на гредата.', 'Работна фуга: награпена, почистена, навлажнена.'], 2.6, 5.2)
    w = max(CD.items(), key=lambda t: t[1]['u']); q = max(WD.items(), key=lambda t: t[1]['u']); s.lines(330, 380, 'ПРОВЕРКИ', [f'Най-натоварена колона: {w[0]}, {w[1]["u"] * 100:.0f} %.', f'Най-натоварена шайба: {q[0]}, {q[1]["u"] * 100:.0f} %.', f'Най-голям натиск: {max(v["nu"] for v in CD.values()) * 100:.0f} % при допустими 65 %.', 'Проектирано за клас DCM по EN 1998-1.'], 2.6, 5.2); s.save(out)


def kr7(out):
    s, p = plan('КР7', 'КОФРАЖЕН ПЛАН НА ЕТАЖНАТА ПЛОЧА, М 1:50', 'Поглед отгоре. Плоча 20 см: горен ръб +3,80, долен ръб +3,60. Греди с долен ръб +3,30, освен ако е отбелязано друго. Размери в сантиметри.', 'KR7-slab-formwork'); p.shape(SLAB, HALL, lw=50); bm = unary_union([line_poly(k) for k in TB]); p.shape(bm.difference(VERT), STEELB, lw=25); verticals(p); names(p, 2.4)
    for k, v in TB.items(): i = max(range(len(v['spans'])), key=lambda i: v['spans'][i]['ln']); g = v['spans'][i]; hz = horiz(LINES[k]); x, y = at(LINES[k], (g['s0'] + g['s1']) / 2); p.tag(f'Г-{LBL(k)}  25/{BHL(k) * 100:.0f}', (x, y + .30) if hz else (x - .30, y), 2.7, 0 if hz else 90, bold=True)
    for q in ((12.2, 10.0), (3.0, 18.2), (13.4, 19.4), (2.9, 12.6), (13.3, 4.5), (9.2, 4.9), (2.0, 4.4), (5.7, 4.4), (2.2, 9.0), (10.1, 14.4), (9.1, .75), (10.4, 19.0), (14.9, 14.9), (16.15, 17.7)): p.text('h = 20', q, 3); p.text('+3,80', (q[0], q[1] - .34), 2.4)
    for c in roof.PLAN['chimneys']: x, y = (c[0] + c[2]) / 200, (c[1] + c[3]) / 200; n = y > 9; p.rect(x - .22, y - (.22 if n else .165), x + .22, y + .22, (255, 255, 255), 35); p.ln([(x - .22, y - .165), (x + .22, y + .22)], lw=13); p.note((x + .1, y + .15), (x - .9 if n else x + .7, y - .45 if n else y + .75), 'отвор 45/45 за комин', 2.3, n)
    c = [cm(q) for q in G['slab_outline']]; p.dim((0, 22.2), (1, 22.2), 6); p.dim((1, 22.2), (7.45, 22.2), 6); p.dim((7.45, 22.2), (17, 22.2), 6); p.dim((0, 22.2), (17, 22.2), 13); p.dim((17.2, 1.5), (17.2, 7.25), -5); p.dim((17.2, 7.25), (17.2, 22), -5); p.dim((17.2, -.3), (17.2, 1.5), -5); p.dim((17.2, -.3), (17.2, 22), -12); p.dim((0, -.5), (10.75, -.5), -3); p.dim((10.75, -.5), (16, -.5), -3)
    rows = [('Греда', 'Сечение', 'Горе', 'Долу', 'Горе над опори', 'Стремена')] + [(f'Г-{LBL(k)}', f'25/{BHL(k) * 100:.0f}', bar_t(v['top']), bar_t(v['bot']), '; '.join(f'{e["name"]}: {bar_t(e["bars"])}' for e in v['extra']), f'Ø{max(r["ds"] for r in v["rows"])}/10' + (' и /15' if any(r['mid'] > .1 for r in v['rows']) else '')) for k, v in TB.items()]
    y = s.table(545, 552, (24, 26, 30, 30, 80, 40), rows, 2.4, 5.2); s.lines(545, y, 'ОСНОВНИ ПОЛОЖЕНИЯ', ['Бетон C25/30, стомана B500B, покритие 2,5 см в плочата и 3 см в гредите.', 'Гредите и плочата се бетонират наведнъж.', ZE, 'Г-1а, Г-3 (Ж–З) и Г-Е (5–8) нямат зид отдолу и се виждат под тавана.', 'Светла височина под гредите: 2,70 м в къщата и 3,04 м в гаража.', 'Г-А′ и Г-К′ са 25/40, долен ръб +3,40. Г-4′ е 25/30, долен ръб +3,50.', 'Късият зид по ос З, западно от ос 3, е без греда и колона.', 'Над прозорци до +3,00: окачен щурц Щ1 25/30, отлят заедно с гредата.', 'Над врати и ниски прозорци: щурц Щ2 25/20, стъпка 25 см от всяка страна.', 'Плочата свършва до външната стена. Стрехата е дървена (папка roof).', 'Подпорите се махат след 21 дни.'], 2.6, 5); s.save(out)


def slab_base(p):
    p.shape(SLAB, None, lw=50); p.shape(unary_union([line_poly(k) for k in TB]).difference(VERT), (238, 240, 244), lw=9); p.shape(VERT, (190, 192, 198), lw=9)
def chimneys(p):
    for c in roof.PLAN['chimneys']: x, y = (c[0] + c[2]) / 200, (c[1] + c[3]) / 200; p.rect(x - .22, y - (.22 if y > 9 else .165), x + .22, y + .22, (255, 255, 255), 25)
step = lambda b: f'Ø{b[0]}/{b[1] * 100:.0f}'; span_name = lambda r: f'{axis(r[0], True)}–{axis(r[2], True)}, {LBL(axis(r[1], False))}–{LBL(axis(r[3], False))}'
POS = {'П12': (.5, .8)}     # място на номера на полето, дял от размерите му
def kr8(out):
    s, p = plan('КР8', 'ДОЛНА АРМИРОВКА НА ПЛОЧАТА ПО ПОЛЕТА, М 1:50', 'Неизползваема покривна плоча, 20 см. Всяка начертана линия е един прът от полето си. Горната армировка е в КР8а.', 'KR8-slab-reinforcement'); slab_base(p); chimneys(p)
    for n, f in FIELD.items():
        x0, y0, x1, y1 = f['r']; w, h = x1 - x0, y1 - y0; even = int(n[1:]) % 2 == 0; X, Y = y0 + h * (.24 if even else .3), x0 + w * (.5 if w < 2 else .66 if even else .72); e = BW / 2 - .2
        for (row, k), b, q in zip(f['rows'], f['bars'], ([(x0 + e, X), (x1 - e, X)], [(Y, y0 + e), (Y, y1 - e)])): p.bar(q, 50)
        (rx, kx), (ry, ky) = f['rows']; p.tag(f'поз. {rx["pos"]}  {kx}{step(f["bars"][0])}', (x0 + w * (.36 if w > 2 else .5), X + .17), 2.6, bold=True); p.tag(f'поз. {ry["pos"]}  {ky}{step(f["bars"][1])}', (Y - .17, y0 + h * (.68 if w > 2 else .5)), 2.6, 90, bold=True)
        u, v = POS.get(n, (.3, .68)); cx, cy = x0 + w * u, y0 + h * v; p.fill(list(Point(cx, cy).buffer(.33).exterior.coords)[:-1], (255, 255, 255)); p.circle(cx, cy, .33, lw=35); p.text(n, (cx, cy), 3.4, bold=True)
    m = lambda v: num(v, 1); rows = [('Поле', 'Между осите', 'Светло, м', 'Mx', 'My', 'Долу по X', 'Долу по Y', 'Използване')] + [(n, span_name(f['r']), f'{num(f["l"][0])} / {num(f["l"][1])}', m(f['m'][0]), m(f['m'][1]), step(f['bars'][0]), step(f['bars'][1]), f'{f["u"] * 100:.0f} %') for n, f in FIELD.items()]
    y = s.table(545, 552, (18, 38, 34, 18, 18, 30, 30, 32), rows, 2.6, 6); y = s.table(545, y, (150, 40), [('Товар върху плочата', 'kN/m²'), ('Собствено тегло, 20 см', num(H * 25)), ('Топлоизолация и мазилка', num(Q['slab_finish'])), ('Дървен покрив, в план (през стълбовете и ръба)', num(roof.L['g'])), ('Сняг върху покрива (през стълбовете и ръба)', num(roof.L['s'])), (f'Полезен товар: {Q["attic"] * 100:.0f} кг/м², неизползваема плоча', num(Q['attic']))], 2.6, 6)
    rs = [r for r in ROWS if r['el'] == 'ПЛ долу']; y = s.table(545, y, (18, 14, 32, 22, 104), [('Поз.', 'Ø', 'Дължина, м', 'Брой', 'Полета')] + [(r['pos'], r['d'], num(r['l']), r['n'], f'{r["note"]}: ' + ', '.join(r['lines'])) for r in rs], 2.4, 5.2)
    s.lines(545, y, 'БЕЛЕЖКИ', ['Mx и My са изчислителни моменти в kNm/m, опън долу, за пръти по X и по Y.', 'Бетон C25/30, стомана B500B, покритие 2,5 см.', 'Най-долу са прътите по по-късата страна на полето.', 'Всеки прът влиза 20 см в гредата от двете страни. В полето няма снаждане.', 'В П3 прътите по Y минават над гредата по ос Б.', 'Около отворите за комини: по 2Ø12 от всяка страна, L=1,40.', f'Прогиб с пълзене: {DEFL["w"]:.0f} мм при допустими {DEFL["lim"]:.0f} мм.'], 2.5, 4.8); s.save(out)


def kr8a(out):
    s, p = plan('КР8а', 'ГОРНА АРМИРОВКА НА ПЛОЧАТА НАД ГРЕДИТЕ, М 1:50', 'Синьо: зони с горни пръти. Всяка линия е един прът от участъка си, числата до нея са дължината от лицето на гредата в сантиметри.', 'KR8a-slab-top-reinforcement')
    box_ = lambda g: box(*((g['ends'][0], g['a'], g['ends'][1], g['b']) if g['dir'] == 'x' else (g['a'], g['ends'][0], g['b'], g['ends'][1]))); p.shape(unary_union([box_(g) for g in TOP]).intersection(SLAB), (226, 236, 248), lw=0); slab_base(p); chimneys(p); tags = []
    for g in TOP:
        hz = g['dir'] == 'x'; f = (lambda u, v: (u, v)) if hz else (lambda u, v: (v, u)); lo, hi = g['ends']; t = g['a'] + (g['b'] - g['a']) * TPOS.get((g['dir'], round(g['c'], 1), round(g['a'], 1)), .5); row, k = g['row']; q = [f(lo, t), f(hi, t)]
        if g['hook'][0]: q.insert(0, f(lo, t - .14))
        if g['hook'][1]: q.append(f(hi, t - .14))
        p.bar(q, 50, top=True); a, b = g['a'] + .15, g['b'] - .15; p.ln([f(g['c'], a), f(g['c'], b)], 'DIMENSIONS', 9); [p.dot(*f(g['c'], v), .035, True) for v in (a, b)]
        c = (max(lo, g['c'] - BW / 2) + min(hi, g['c'] + BW / 2)) / 2 if None not in g['reach'] else (lo + hi) / 2; tags.append((f'поз. {row["pos"]}  {k}{step(BARS[g["i"]])}', f(c, t + (.17 if hz else -.17)), 0 if hz else 90, TOPS))
        for z, r, d in zip((lo, hi), g['reach'], (1, -1)):
            if r: p.text(f'{r * 100:.0f}', f(z + d * .22, t + (-.13 if hz else .13)), 2, 0 if hz else 90)
    for (dr, r, d, q), (row, k) in zip(ETOP, EROW):
        p.dash([(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]), (r[0], r[1])], 'REBAR', 18); x, y = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2; p.bar([(r[0], y), (r[2], y)] if dr == 'x' else [(x, r[1]), (x, r[3])], 50); u = r[0] + (r[2] - r[0]) * .32; w = r[1] + (r[3] - r[1]) * .27
        tags.append((f'поз. {row["pos"]}  {k}Ø{d}/{q * 100:.0f}', (u, y + .16) if dr == 'x' else (x - .16, w), 0 if dr == 'x' else 90, STEEL))
    for t, q, a, c in tags: p.tag(t, q, 2.3, a, bold=True, rgb=c)
    kind = lambda r: {'ПЛ горе': 'над ' + ', '.join('ос ' + LBL(a) for a in r['lines']), 'ПЛ доп.': 'местно, между другите'}.get(r['el'], ''); rs = [r for r in ROWS if r['el'].startswith('ПЛ') and r['el'] != 'ПЛ долу']
    y = s.table(545, 552, (18, 14, 32, 22, 120), [('Поз.', 'Ø', 'Дължина, м', 'Брой', 'Къде')] + [(r['pos'], r['d'], num(r['l']), r['n'], ', '.join(v for v in (r['note'], kind(r)) if v)) for r in rs], 2.4, 5.2)
    s.lines(545, y, 'БЕЛЕЖКИ', ['Бетон C25/30, стомана B500B, покритие 2,5 см.', 'Червено: местни пръти в повече край колони и шайби, между прътите на участъка.', 'По външния ръб прътите се огъват 14 см надолу в гредата.', f'Под всички горни пръти: разпределителни Ø{DIST[0]}/{DIST[1] * 100:.0f} успоредно на гредата, снаждане 40 см.', 'При отвора до К15 прътите се изместват плътно до него.', 'В поле 3–4 прътите от двете страни се застъпват в средата.', f'Най-натоварено място: {TOPU * 100:.0f} %. Извън зоните моментът горе е до {num(BARE, 1)} kNm/m,', f'а бетонът без армировка носи {num(PLAIN, 1)} kNm/m.', 'Столчета: 1,5 броя на м² под горните пръти.'], 2.5, 4.8); s.save(out)
TPOS = {('y', 16.6, 7.6): .25, ('y', 7.4, 7.6): .65, ('y', 1.6, 7.6): .22, ('y', 6.9, .1): .3, ('y', -.2, .1): .3}     # място на начертания прът по участъка, ако не е в средата


def kr9(out):
    s = Sheet('КР9', 'ГРЕДИ НА ЕТАЖНАТА ПЛОЧА: АРМИРОВКА, М 1:50 И М 1:10', 'Размери в сантиметри, дължини на прътите в метри. Синьо: горни пръти. Лилаво: долни пръти и стремена. Позициите са от КР10.', 'KR9-slab-beams'); y = elevations(s, TB, 'Г', 556, 47, 0); p = Pen(s.sp, 60, 0, 10)
    for i, ((h, t, b), ks) in enumerate(sections(TB, 'Г')): cut(p, .25 + i * .78, .25, h / 100, sum(n for n, _ in t), sum(n for n, _ in b), f'25/{h}', (f'горе {bar_t(t)}', f'долу {bar_t(b)}', *names_(ks)), H)
    n = len(sections(TB, 'Г')); p = Pen(s.sp, 57.45 + .78 * n, 0, 10)
    p.rect(2.9, 0, 3.15, .8, CONC, 35); p.rect(2.7, .6, 3.35, .8, CONC, 0); p.ln([(2.7, .8), (3.35, .8)], lw=35); p.ln([(2.7, .6), (2.9, .6)], lw=35); p.ln([(3.15, .6), (3.35, .6)], lw=35); p.dash([(2.9, .3), (3.15, .3)], lw=13); p.bar([(2.93, .33), (3.12, .33), (3.12, .77), (2.93, .77)], 40, True); p.bar([(2.94, .58), (2.94, .03), (3.11, .03), (3.11, .58)], 40); [p.dot(2.955 + .14 * i, .046, .006) for i in (0, 1)]; [p.dot(2.946 + .158 * i, w, .008) for i in (0, 1) for w in (.346, .754)]
    p.text('Г 25/50 с щурц Щ1', (3.02, .87), 3, bold=True); p.text(f'2Ø12 поз. {pos("Щ1")}, U Ø8/15 поз. {pos("Щ1", 1)}', (3.02, -.12), 2.3); p.dim((2.9, 0), (2.9, .3), 3.5); p.dim((2.9, .3), (2.9, .8), 24); cut(p, 3.75, .25, .20, 2, 2, 'Щ2 25/20', (f'4Ø12 поз. {pos("Щ2")}, Ø8/15 поз. {pos("Щ2", 1)}',), 0, (), .006); s.view(16, y - 126, 180 + 78 * n, 126, 59.95, -.3, 10)
    s.lines(16, y - 140, 'БЕЛЕЖКИ', [ZE, 'Бетон C25/30, стомана B500B, покритие 3 см. Стремената са с куки 135°.', 'Гъсти стремена през 10 см на 75 см от всяка опора, в средата както е показано.', 'Горните пръти се снаждат в средата на отвора, долните при опорите, 50Ø.', 'Крайните пръти се огъват 25 см в колоната или шайбата.', f'Най-натоварена греда: {max(v["u"] for v in TB.values()) * 100:.0f} % от носимоспособността.'], 2.6, 5); s.save(out)


def bar_shape(P, r, x, y):
    d = [num(v).rstrip('0').rstrip(',') for v in r['dims']]; t = lambda s, u, v: P.text(s, (u, v), 1.8); k = r['shape']
    if k == 'I': P.bar([(x + 4, y + 2.6), (x + 44, y + 2.6)], 35); t(d[0], x + 24, y + 4.4)
    elif k == 'L': P.bar([(x + 8, y + 6), (x + 8, y + 1.4), (x + 43, y + 1.4)], 35); t(d[1], x + 4, y + 3.8); t(d[0], x + 25, y + 3.2)
    elif k == 'U': P.bar([(x + 8, y + 6), (x + 8, y + 1.4), (x + 40, y + 1.4), (x + 40, y + 6)], 35); t(d[0], x + 4, y + 3.8); t(d[1], x + 24, y + 3.2); t(d[2], x + 44.5, y + 3.8)
    elif k == 'O': P.bar([(x + 14, y + 1), (x + 34, y + 1), (x + 34, y + 6), (x + 14, y + 6)], 35, True); t(d[1], x + 24, y + 2.6); t(d[0], x + 9.5, y + 3.5)
    else: P.bar([(x + 12, y + 4.6), (x + 9, y + 2.4), (x + 39, y + 2.4), (x + 36, y + 4.6)], 35); t(d[0], x + 24, y + 4.2)
WHERE = {'ПП': 'Подова плоча', 'ФВ': 'Фундамент ФВ', 'РП': 'Ребро, вход', 'РБ': 'Рандбалки', 'К': 'Колони', 'Ш': 'Шайби', 'Г': 'Греди', 'Щ1': 'Щурц Щ1', 'Щ2': 'Щурц Щ2', 'ПЛ долу': 'Плоча, долу', 'ПЛ горе': 'Плоча, горе', 'ПЛ доп.': 'Плоча, местни', 'ПЛ разпр.': 'Плоча, разпред.', 'ПЛ отвор': 'Плоча, отвори', 'ПЛ столчета': 'Плоча, столчета'}


def quantity_rows():
    q = QTY; n = num; return [('Отнемане на хумус 30 см', 'м³', n(q['humus'], 0)), ('Изкоп за фундаменти и рандбалки', 'м³', n(q['dig'], 0)), ('Подложен бетон C12/15', 'м³', n(q['lean'], 1)), ('Бетон, единични фундаменти', 'м³', n(q['footings'], 1)), ('Бетон, колони и шайби до +0,44', 'м³', n(q['stubs'], 1)), ('Бетон, рандбалки', 'м³', n(q['grade'], 1)), ('Чакъл 20 см', 'м³', n(q['gravel'], 1)), ('Бетон, подова плоча 15 см', 'м³', n(q['ground'], 1)), ('Бетон, шайби', 'м³', n(q['walls'], 1)), ('Бетон, колони', 'м³', n(q['columns'], 1)), ('Бетон, греди под плочата', 'м³', n(q['beams'], 1)), ('Бетон, етажна плоча 20 см', 'м³', n(q['slab'], 1)), ('Бетон, щурцове', 'м³', n(q['lintels'], 1)), ('Общо бетон C25/30', 'м³', n(q['concrete'], 1)), ('Кофраж, фундаменти и рандбалки', 'м²', n(q['f_foot'] + q['f_grade'], 0)), ('Кофраж, колони и шайби', 'м²', n(q['f_vert'], 0)), ('Кофраж, плоча и греди', 'м²', n(q['f_beam'] + q['f_slab'], 0)), ('Армировка B500B по таблицата', 'кг', n(KG, 0)), ('Мрежа Ø8/15 в подовата плоча', 'кг', n(q['mesh'], 0)), ('Пълнежен зид 25 см', 'м²', n(q['infill'], 0))]


def kr10(out):
    s = Sheet('КР10', 'СПЕЦИФИКАЦИЯ НА АРМИРОВКАТА И КОЛИЧЕСТВА', 'Стомана B500B. Размерите на огънатите пръти са външни, в метри. Прътите по 12 м се режат на място, снажданията са включени.', 'KR10-bar-schedule'); P_ = s.P; w = (9, 28, 48, 8, 13, 13, 18, 16); n = 63; Hr = 8.0
    for i, r in enumerate(ROWS):
        c, k = divmod(i, n); x, y = 14 + c * 159, 546 - Hr * (k + 1)
        if k == 0:
            cx = x
            for t, a in zip(('Поз.', 'Елемент', 'Форма', 'Ø', 'L, м', 'Брой', 'Общо, м', 'Маса'), w): P_.text(t, (cx + 1, 547.5), 2.2, align=TA.LEFT, bold=True); cx += a
            P_.ln([(x, 546), (x + sum(w), 546)], 'SHEET', 35)
        cx = x
        for t, a in zip((r['pos'], WHERE.get(r['el'], 'Фундамент ' + r['el']), None, r['d'], num(r['l']), r['n'], num(r['n'] * r['l'], 1), num(r['kg'], 1)), w):
            if t is None: bar_shape(P_, r, cx, y + .6)
            elif a == 28: ln = ', '.join(map(LBL, r['lines'])); P_.text(t, (cx + 1, y + (4.4 if ln else 3)), 2.1, align=TA.LEFT); ln and P_.text(ln if len(ln) < 23 else ln[:21] + '…', (cx + 1, y + 1.6), 1.6, align=TA.LEFT)
            else: P_.text(str(t), (cx + 1, y + 3), 2.1, align=TA.LEFT)
            cx += a
        P_.ln([(x, y), (x + sum(w), y)], 'SHEET', 9)
    by = defaultdict(lambda: [0, 0])
    for r in ROWS: by[r['d']][0] += r['n'] * r['l']; by[r['d']][1] += r['kg']
    x = 14 + 159 * 3 + 6; y = s.table(x, 552, (22, 38, 34, 38), [('Ø', 'Дължина, м', 'кг/м', 'Маса, кг')] + [(f'Ø{d}', num(a, 0), num(MASSK[d], 3), num(b, 0)) for d, (a, b) in sorted(by.items())] + [('Общо', '', '', num(KG, 0))], 2.6, 6)
    nm = {'ПП': 'Удебеление под зид', 'Ф': 'Единични фундаменти', 'ФВ': 'Фундаменти на верандата', 'РБ': 'Рандбалки', 'РП': 'Ребро при входа', 'К': 'Колони', 'Ш': 'Шайби', 'Г': 'Греди', 'Щ': 'Щурцове', 'ПЛ': 'Етажна плоча'}; y = s.table(x, y, (94, 38), [('Елемент', 'Маса, кг')] + [(nm[k], num(v, 0)) for k, v in KEL.items()], 2.6, 6); y = s.table(x, y, (94, 14, 24), [('Количества', '', '')] + quantity_rows(), 2.6, 6)
    s.lines(x, y, None, ['Отпадъкът от рязане не е включен.', 'Огъване: 4Ø за пръти до Ø16, 7Ø за Ø20.', 'Подовата плоча е с мрежа, извън таблицата.'], 2.5, 5); s.save(out)


ALL = dict(КР1=kr1, КР2=kr2, КР3=kr3, КР4=kr4, КР5=kr5, КР6=kr6, КР7=kr7, КР8=kr8, КР8а=kr8a, КР9=kr9, КР10=kr10)
if __name__ == '__main__':
    for k in sys.argv[2:] or ALL: ALL[k](sys.argv[1])
