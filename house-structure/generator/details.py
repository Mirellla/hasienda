"""К2 foundation details, К6 columns and beams, К8 cross section and roof details, К9 bar schedule."""
import math
from collections import defaultdict

from ezdxf.enums import TextEntityAlignment as TA
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

import model as m
import roof
from draw import *

LV, FN, G0 = m.LV, m.FN, m.G0
pos = lambda el, i=0: [r for r in m.ROWS if r['el'] == el][i]['pos']
INS = (250, 226, 150)


SH, SB = m.slab.H, m.LV['slab_soffit']     # дебелина и долен ръб на плочата


def ground(p, x0, x1, top, h, screed):
    """Ground slab build-up between two x values."""
    p.rect(x0, top - h - G0['fill'], x1, top - h, GRAVEL, 9); p.rect(x0, top - h, x1, top, CONC, 25); y = top - .035; p.bar([(x0 + .04, y), (x1 - .03, y)], 35)
    k = x0 + .08
    while k < x1 - .04: p.dot(k, y - .009, .005); k += .15
    if screed: p.rect(x0, top, x1, top + .10, INS, 9); p.rect(x0, top + .10, x1, top + .16, LEAN, 9)


def strip(p, w, top, left, right, title, mark):
    """Strip footing with its wall; left and right are 'out', 'house', 'garage' or 'veranda'."""
    b0, b1 = LV['founding'], m.FOOT_TOP; light = w < .5; t = .20 if light else .25; b1 = b0 + (.3 if light else FN['height']); c = FN['cover']; e = 1.0; floor = dict(house=(LV['house_wall_base'], G0['h_house'], True), garage=(LV['garage_wall_base'], G0['h_garage'], False), veranda=(LV['house_wall_base'], G0['h_house'], False))
    p.fill([(-e, b0 - .16), (e, b0 - .16), (e, b0), (-e, b0)], SOIL)
    for side, k in ((left, -1), (right, 1)):
        y = 0 if side == 'out' else floor[side][0] - floor[side][1] - G0['fill']; a, b = sorted((k * t / 2, k * e)); p.fill([(a, b0 - .16), (b, b0 - .16), (b, y), (a, y)], SOIL)
        if side == 'out': p.ln([(a, 0), (b, 0)], lw=60)
        else:
            f, h, s = floor[side]; x0, x1 = sorted((k * (t / 2 + .02), k * e)); ground(p, x0, x1, f, h, s); p.rect(*sorted((k * t / 2, k * (t / 2 + .02)))[:1], f - h, sorted((k * t / 2, k * (t / 2 + .02)))[1], f, INS, 9)
    p.rect(-w / 2 - .05, b0 - .1, w / 2 + .05, b0, LEAN, 13); p.rect(-w / 2, b0, w / 2, b1, CONC, 35); p.rect(-t / 2, b1, t / 2, top, CONC, 35)
    if not light:
        p.rect(-.125, top, .125, top + .62, BLOCK, 25)
        for y in (.24, .48): p.ln([(-.125, top + y), (.125, top + y)], 'MASONRY', 9)
        p.ln([(-.125, top + .004), (.125, top + .004)], lw=70, color=1); cw = FN['cover_wall']; q = .125 - cw; p.bar([(-q, b0 + .06), (q, b0 + .06), (q, top - cw), (-q, top - cw)], 35, True)
        for s in (-1, 1):
            for y in (b0 + .078, top - cw - .016): p.dot(s * (q - .016), y, .009)
            for i in (1, 2, 3): p.dot(s * (q - .012), b0 + .06 + (top - cw - b0 - .06) * i / 4, .007)
        p.bar([(-w / 2 + c, b0 + c), (w / 2 - c, b0 + c)], 45)
        for x in (-w / 2 + c + .02, w / 2 - c - .02, -.16, .16): p.dot(x, b0 + c + .013, .008)
    else:
        p.bar([(-.05, top - .04), (-.05, b0 + .05), (.16, b0 + .05)], 35)
        for x, y in ((-.14, b0 + .063), (0, b0 + .063), (.14, b0 + .063), (-.038, -.3), (-.038, .05), (-.038, top - .055)): p.dot(x, y, .007)
    p.dim((-w / 2, b0 - .1), (w / 2, b0 - .1), -4); p.dim((-w / 2, b0), (-w / 2, b1), 4)
    for y in (b0, b1, top): p.text(lvl(y), (-e - .06, y + .035), 2.4, align=TA.MIDDLE_RIGHT); p.ln([(-e - .32, y), (-e - .02, y)], 'DIMENSIONS', 9)
    p.text(title, (0, 1.42), 3.4, bold=True); p.text(mark, (0, 1.30), 2.5)


def k2(out):
    s = Sheet('К2', 'ДЕТАЙЛИ НА ОСНОВИТЕ, М 1:20', 'Местата на разрезите са показани в К1. Размери в сантиметри, коти в метри. Позициите са от спецификацията в К9.', 'K2-foundation-details'); sp = s.sp; r = 20
    for i, a in enumerate(((FN['width'], .44, 'out', 'house', 'РАЗРЕЗ 1-1', 'външна стена на къщата'), (FN['width'], .26, 'out', 'garage', 'РАЗРЕЗ 2-2', 'външна стена на гаража'), (FN['width_middle'], .44, 'garage', 'house', 'РАЗРЕЗ 3-3', 'средна стена по ос 3'), (.40, .44, 'veranda', 'out', 'РАЗРЕЗ 4-4', 'веранда, тераса и площадка'))):
        p = Pen(sp, 20 + 5 * i, 0, 20); strip(p, *a); s.view(16 + 152 * i, 384, 150, 158, 20 + 5 * i - 1.42, -1.55, 20)
        if i == 0:
            for q, t, y in (((.09, -.2), f'поз. {pos("ОС")}: Ø8/20', -.05), ((.09, -.57), f'поз. {pos("ОС", 3)}: 2×3Ø10', -.45), ((.24, -.945), f'поз. {pos("ОИ", 1)}: Ø10/20', -.68), ((.25, -.93), f'поз. {pos("ОИ")}: 4Ø12', -.84)): p.note(q, (.42 if q[0] > 0 else .42, y), t, 2.4)
            p.note((-.069, .39), (-.26, .22), f'поз. {pos("ОС", 2)}: 2Ø14 горе и долу', 2.4, True); p.text('терен ±0,00', (-.62, .06), 2.4); p.text('хидроизолация', (-.45, .62), 2.4); p.ln([(-.28, .58), (-.1, .445)], 'TEXT', 9)
        if i == 1: p.text('хидроизолация по', (-.62, .5), 2.4); p.text('външното лице и XPS 8 см', (-.62, .41), 2.4); p.ln([(-.5, .36), (-.125, -.1)], 'TEXT', 9)
        if i == 2: p.note((.3, -.945), (.44, -.68), f'поз. {pos("ОИ", 2)}: Ø10/20', 2.4)
        if i == 3: p.note((-.05, -.4), (.2, -.3), f'поз. {pos("ОЛ", 1)}: Ø8/20', 2.4); p.note((.14, -.937), (.32, -.72), f'поз. {pos("ОЛ")}: 6Ø10', 2.4)
    for i, (nm, z, col) in enumerate((('Ф1', FN['pad_garage'], (.25, .5)), ('Ф2', FN['pad_porch'], (.25, .25)))):
        a = z[0]; n = math.ceil((a - .1) / .15) + 1; p = Pen(sp, 45 + 5 * i, 0, 20); p.rect(-a / 2, -a / 2, a / 2, a / 2, CONC, 35); g = [-a / 2 + .05 + (a - .1) * j / (n - 1) for j in range(n)]
        for v in g: p.bar([(v, -a / 2 + .05), (v, a / 2 - .05)], 25); p.bar([(-a / 2 + .05, v), (a / 2 - .05, v)], 25)
        p.rect(-col[0] / 2, -col[1] / 2, col[0] / 2, col[1] / 2, (165, 170, 178), 35)
        for u in (-1, 1):
            for v in ((-1, -.33, .33, 1) if col[1] > .3 else (-1, 1)): p.dot(u * (col[0] / 2 - .046), v * (col[1] / 2 - .046), .011)
        p.dim((-a / 2, -a / 2), (a / 2, -a / 2), -4); p.dim((-a / 2, -a / 2), (-a / 2, a / 2), 4); p.text(f'{nm}: план', (0, a / 2 + .14), 3.4, bold=True); s.view(16 + 200 * i, 212, 95, 105, 45 + 5 * i - .95, -.98, 20)
        q = Pen(sp, 55 + 5 * i, 0, 20); b0, b1 = LV['founding'], m.FOOT_TOP; q.fill([(-a / 2 - .2, b0 - .15), (a / 2 + .2, b0 - .15), (a / 2 + .2, 0), (-a / 2 - .2, 0)], SOIL); q.rect(-a / 2 - .05, b0 - .1, a / 2 + .05, b0, LEAN, 13); q.rect(-a / 2, b0, a / 2, b1, CONC, 35); w = col[1] / 2; q.rect(-w, b1, w, .55, CONC, 35)
        q.bar([(-a / 2 + .05, b0 + .25), (-a / 2 + .05, b0 + .056), (a / 2 - .05, b0 + .056), (a / 2 - .05, b0 + .25)], 50)
        for v in g: q.dot(v, b0 + .073, .008)
        for u in (-1, 1): q.bar([(u * (w - .046), .55), (u * (w - .046), b0 + .09), (u * (w + .2), b0 + .09)], 50)
        for y in (-.88, -.72, -.55, -.45, -.35, -.25, -.1, .05, .2, .35, .5): q.bar([(-w + .03, y), (w - .03, y)], 25)
        q.ln([(-a / 2 - .2, 0), (-w, 0)], lw=50); q.ln([(w, 0), (a / 2 + .2, 0)], lw=50); q.text(f'{nm}: разрез', (0, .72), 3.4, bold=True); q.dim((-a / 2, b0 - .1), (a / 2, b0 - .1), -4)
        q.text(lvl(b0), (-a / 2 - .1, b0 + .05), 2.4, align=TA.MIDDLE_RIGHT); q.text(lvl(b1), (-a / 2 - .1, b1 + .05), 2.4, align=TA.MIDDLE_RIGHT); q.note((a / 2 - .06, b0 + .15), (a / 2 - .12, b0 + .62), f'поз. {pos(nm)}: Ø12/15', 2.4); q.note((w - .046, .3), (w + .2, .3), f'поз. {pos("К")}', 2.4); s.view(112 + 200 * i, 212, 102, 110, 55 + 5 * i - .95, -1.3, 20)
    # ъгъл и Т-връзка на основните стени
    p = Pen(sp, 70, 0, 20); p.shape(LineString([(1.5, 0), (0, 0), (0, 1.5)]).buffer(.125, cap_style='flat', join_style='mitre'), CONC, lw=35)
    for d in (-.085, .085): p.bar([(1.5, d), (d, d), (d, 1.5)], 25)
    p.bar([(.64, -.06), (-.06, -.06), (-.06, .64)], 60); p.bar([(.76, .06), (.06, .06), (.06, .76)], 60); p.dot(-.06, -.06, .012); p.text('Връзка в ъгъл, план', (.95, 1.2), 3.4, bold=True); p.note((.6, -.06), (.8, -.3), f'поз. {pos("ОС", 4)}: Ø14, 70/70', 2.4); p.dim((-.06, -.125), (.64, -.125), -8)
    s.view(430, 212, 105, 105, 69.65, -.65, 20)
    p = Pen(sp, 75, 0, 20); p.rect(-.85, -.125, .85, .125, CONC, 35); p.rect(-.125, -1.1, .125, -.125, CONC, 0); p.ln([(-.125, -1.1), (-.125, -.125)], lw=35); p.ln([(.125, -1.1), (.125, -.125)], lw=35)
    for d in (-.085, .085): p.bar([(-.85, d), (.85, d)], 25); p.bar([(d, -1.1), (d, .07)], 25)
    for k in (-1, 1): p.bar([(k * .06, -.75), (k * .06, .06), (k * .76, .06)], 60)
    p.text('Т-връзка, план', (0, .4), 3.4, bold=True); p.note((.06, -.6), (.3, -.6), f'поз. {pos("ОС", 4)}: Ø14, 70/70', 2.4); s.view(540, 212, 105, 105, 74.05, -1.35, 20)
    y = s.lines(16, 165, 'РЕД НА ИЗПЪЛНЕНИЕ', ['1. Отнемане на хумуса 30 см и изкоп до −1,10. Приемане на основата от геолог или конструктор.', '2. Подложен бетон C12/15, 10 см. Армировка на ивиците, основните стени и чакащите пръти на колоните.', '3. Бетониране на ивиците C25/30, работна фуга на −0,60, почистена и навлажнена.', '4. Бетониране на основните стени. Горният ръб е на +0,44 за къщата и на +0,26 за гаража.', '5. Хидроизолация по външното лице и под зидарията, XPS 8 см, дренажна мембрана.', '6. Обратен насип на пластове по 20 см, чакъл, фолио и подова плоча.'])
    s.lines(16, y, 'ПРИ ВРАТИТЕ', ['Горният ръб на основната стена се сваля до нивото на подовата плоча отвътре. При гаражните врати ръбът е на +0,24 с наклон навън.'])
    y = s.lines(450, 165, 'ПРОВЕРКИ', [f'Налягане под ивиците: до {m.PMAX[1]:.0f} kPa при прието съпротивление {m.Q["soil_resistance"]} kPa.', f'Налягане под Ф1: {m.PADS["garage"]["p"]:.0f} kPa, под Ф2: {m.PADS["porch"]["p"]:.0f} kPa.', f'Плъзгане при земетръс: запас {m.SEIS["slide"]:.1f} пъти.', 'Конзолите на ивиците (17,5 см) са по-къси от височината им (40 см).']); s.save(out)


def beam_view(p, n, sup, cuts=()):
    """Elevation of a free beam with supports [(x0, x1)], bars and stirrup zones."""
    a, z = m.BEAMS[n]; L = math.dist(a[:2], a[2:]) + (0 if n == 'Г1' else .25); h = z[1]; t, b = m.STEEL[n]; p.rect(0, -h, L, 0, CONC, 35); p.dash([(0, -SH), (L, -SH)], 'CONCRETE', 13)
    for x0, x1 in sup: p.rect(x0, -h - .35, x1, -h, (190, 194, 200), 25)
    p.bar([(.03, -.25), (.03, -.04), (L - .03, -.04), (L - .03, -.25)], 60, top=True); p.bar([(.045, -h + .25), (.045, -h + .04), (L - .045, -h + .04), (L - .045, -h + .25)], 60); free = [(sup[i][1], sup[i + 1][0]) for i in range(len(sup) - 1)]
    for x0, x1 in free:
        q = min(1.0, (x1 - x0) / 4); k = x0 + .05
        while k < x1 - .02: p.bar([(k, -.03), (k, -h + .03)], 18); k += .10 if k < x0 + q or k > x1 - q - .1 else .15
        p.dim((x0, -h - .35), (x1, -h - .35), -3); p.dim((x0, 0), (x0 + q, 0), 3); p.text('Ø8/10', (x0 + q / 2, .30), 2.3); p.text('Ø8/15', ((x0 + x1) / 2, .12), 2.3); p.dim((x1 - q, 0), (x1, 0), 3); p.text('Ø8/10', (x1 - q / 2, .30), 2.3)
    p.text(f'{n}  25/{h * 100:g}', (0, .52), 3.4, align=TA.LEFT, bold=True); p.text(f'горе поз. {pos(n)}: {t[0]}Ø{t[1]}, долу поз. {pos(n, 1)}: {b[0]}Ø{b[1]}, стремена поз. {pos(n, 2)}', (.95, .52), 2.5, align=TA.LEFT)


def cut(p, x, y, w, h, bars, head, lines, slab=False, r=.008, links=()):
    c = .03
    if slab: p.rect(x - .22, y + h - SH, x + w + .22, y + h, CONC, 0); p.ln([(x - .22, y + h), (x + w + .22, y + h)], lw=35); p.ln([(x - .22, y + h - SH), (x, y + h - SH), (x, y), (x + w, y), (x + w, y + h - SH), (x + w + .22, y + h - SH)], lw=35); p.fill([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], CONC)
    else: p.rect(x, y, x + w, y + h, CONC, 35)
    p.bar([(x + c, y + c), (x + w - c, y + c), (x + w - c, y + h - c), (x + c, y + h - c)], 40, True); q = c + .008 + r
    for u, v in bars: p.dot(x + q + u * (w - 2 * q), y + q + v * (h - 2 * q), r)
    for v in links: k = y + q + v * (h - 2 * q); p.bar([(x + c, k), (x + w - c, k)], 25)
    p.text(head, (x + w / 2, y + h + .10), 3, bold=True)
    for i, t in enumerate(lines): p.text(t, (x + w / 2, y - .12 - .04 * i), 2.3)
    p.dim((x, y), (x + w, y), -4.5); p.dim((x, y), (x, y + h), 3.5 if not slab else 26)


def k6(out):
    s = Sheet('К6', 'КОЛОНИ, ПОЯСИ, ГРЕДИ И ЩУРЦОВЕ, М 1:20 И М 1:10', 'Размери в сантиметри. Позициите са от спецификацията в К9. Местата са показани в К3.', 'K6-columns-beams'); sp = s.sp; a0 = LV['house_wall_base']
    p = Pen(sp, 10, 0, 20); b0 = LV['founding']; p.rect(-.3, b0, .3, m.FOOT_TOP, CONC, 35); p.rect(-.125, m.FOOT_TOP, .125, a0, CONC, 35); p.rect(-.125, a0, .125, m.SOFFIT, (225, 228, 233), 35); p.rect(-.6, m.SOFFIT, .6, 3.8, CONC, 35); p.dash([(-.6, SB), (.6, SB)], lw=13)
    for k in (-1, 1):
        for i in range(13):
            y = a0 + .24 * i; w = .47 if i % 2 else .52; p.rect(*sorted((k * (.125 if i % 2 else .185), k * .6))[:1], y, sorted((k * (.125 if i % 2 else .185), k * .6))[1], min(y + .24, m.SOFFIT), BLOCK, 13)
            if i % 2 == 0 and y < m.SOFFIT: p.fill([(k * .124, y), (k * .185, y), (k * .185, min(y + .24, m.SOFFIT)), (k * .124, min(y + .24, m.SOFFIT))], (225, 228, 233))
        p.bar([(k * .079, a0 + .8), (k * .079, b0 + .08), (k * .28, b0 + .08)], 60); p.bar([(k * .06, a0 + .02), (k * .06, 3.76), (k * .28, 3.76)], 60, top=True)
        for i in (2, 4, 6, 8, 10): p.bar([(-k * .1, a0 + .24 * i), (k * .6, a0 + .24 * i)], 25)
    y = a0 + .05
    while y < m.SOFFIT: p.bar([(-.095, y), (.095, y)], 22); y += .10 if y < a0 + .6 or y > m.SOFFIT - .6 else .15
    for t in (b0, m.FOOT_TOP, a0, m.SOFFIT, 3.8): p.text(lvl(t), (-.78, t + .04), 2.4, align=TA.MIDDLE_RIGHT); p.ln([(-1.0, t), (-.62, t)], 'DIMENSIONS', 9)
    p.note((.07, 1.05), (.75, 1.0), f'снаждане 80', 2.4); p.note((.08, -.3), (.42, -.3), f'поз. {pos("К")}', 2.4); p.note((.06, 2.5), (.75, 2.55), f'поз. {pos("К", 1)}', 2.4); p.note((.09, 2.0), (.75, 2.05), 'Ø8/15 в средата', 2.4); p.note((.09, .7), (.75, .62), 'Ø8/10 в краищата', 2.4); p.note((.5, 1.4), (.75, 1.5), '2Ø6 през 2 реда', 2.4)
    p.text('К1 25/25', (0, 4.05), 3.4, bold=True); s.view(14, 285, 125, 262, 8.95, -1.12, 20)
    for i, (n, sup) in enumerate((('Г2', [(0, .25), (3.55, 4.05), (7.05, 7.3)]), ('Г1', [(0, .6), (3.6, 4.1), (7.1, 7.7)]))): p = Pen(sp, 20, 5 * i, 20); beam_view(p, n, sup); s.view(148, 455 - 92 * i, 400, 88, 19.8, 5 * i - 1.05, 20)
    p = Pen(sp, 20, 10, 20); beam_view(p, 'Г3', [(0, .25), (4.12, 4.37)]); s.view(560, 455, 235, 88, 19.8, 8.95, 20); p = Pen(sp, 26, 10, 20); beam_view(p, 'Г4', [(0, .25), (3.05, 3.3)]); s.view(560, 363, 200, 88, 25.8, 8.95, 20)
    p = Pen(sp, 20, -10, 20); beam_view(p, 'Г13', [(0, .25), (5.25, 5.5)]); s.view(148, 275, 400, 84, 19.8, -11.05, 20)
    p = Pen(sp, 30, 0, 10); four = [(0, 0), (1, 0), (0, 1), (1, 1)]; X = lambda t, b: [(i / (t - 1), 1) for i in range(t)] + [(i / (b - 1), 0) for i in range(b)]
    from plans import col_names
    N = {k[0]: v for k, v in col_names().items()}
    cut(p, .1, .35, .25, .25, four, 'К1 25/25', ('4Ø16', f'Ø8 поз. {next(r["pos"] for r in m.ROWS if r["el"] == "К 25/25")}')); cut(p, .62, .2, .25, .45, four + [(0, .5), (1, .5)], f'{N[45]} 25/45', ('6Ø16',), links=(.5,)); cut(p, 1.14, .1, .25, .60, four + [(u, v) for u in (0, 1) for v in (1 / 3, 2 / 3)], f'{N[60]} 25/60', ('8Ø16',), links=(1 / 3, 2 / 3)); cut(p, 1.66, .0, .25, .70, four + [(u, v / 4) for u in (0, 1) for v in (1, 2, 3)], f'{N[70]} 25/70', ('10Ø16',), links=(.25, .5, .75))
    cut(p, 2.4, .3, .25, .4, four, 'П 25/40', (f'4Ø14 поз. {pos("П")}', f'Ø8/15 поз. {pos("П", 1)}'), True, .007); groups = defaultdict(list); [groups[v].append(n) for n, v in m.STEEL.items()]
    for i, ((t, b), ns) in enumerate(groups.items()): cut(p, 3.2 + .8 * i, .3, .25, .4, X(t[0], b[0]), ', '.join(ns), (f'{t[0]}Ø{t[1]} горе, {b[0]}Ø{b[1]} долу',), True, t[1] / 2000)
    cut(p, 5.6, .45, .25, .2, four, 'Щ 25/20', (f'4Ø12 поз. {pos("Щ")}', f'Ø8/15 поз. {pos("Щ", 1)}'), r=.006)
    s.P.text('НАПРЕЧНИ СЕЧЕНИЯ, М 1:10', (16, 272), 3.6, align=TA.LEFT, bold=True); s.view(14, 145, 750, 122, 29.98, -.22, 10)
    B = m.BEAM; s.lines(16, 128, 'БЕЛЕЖКИ', ['Бетон C25/30, стомана B500B, покритие 3 см. Стремената са с куки 135°.', 'Колоните се леят след зидарията, с назъбен контакт през ред. На всеки 2 реда по 2Ø6 във фугата, влизащи 60 см в зида.', f'К2 до К{len(N)} имат същата височина, чакащи пръти и стремена като К1. Поз. ' + ', '.join(str(r['pos']) for r in m.ROWS if r['el'].startswith('К 25')) + ' са стремената им.', f'Колоните в гаража и склада започват от +0,26, останалите от +0,44. Колоната в гаража ({N[50]}) стъпва върху Ф1, тази при входа върху Ф2.', 'В ъглите и пресичанията на пояса: ' + f'поз. {pos("П", 2)}, Ø14, 70/70.', 'Допълнителни горе в пояса: ' + ', '.join(f'поз. {pos("П", 3 + i)} {v[3]}' for i, v in enumerate(m.BELT_EXTRA.values())) + '.', 'Щурцовете влизат в колоните или стъпват по 25 см в зида.'])
    rows = [('Греда', 'M поле, kNm', 'M опора, kNm', 'V, kN', 'Нужно горе/долу, mm²', 'Вложено горе/долу, mm²')]
    for n in m.STEEL: t, b = m.STEEL[n]; v = B[n]; rows.append((n, num(max(v['sag'], 0), 0), num(v['hog'], 0), num(v['V'], 0), f'{max(v["At"], v["Amin"]):.0f} / {max(v["As"], v["Amin"]):.0f}', f'{t[0] * m.A1[t[1]]:.0f} / {b[0] * m.A1[b[1]]:.0f}'))
    s.table(572, 356, (18, 32, 34, 20, 56, 58), rows, 2.3, 5.4); s.save(out)


def k8(out):
    s = Sheet('К8', 'РАЗРЕЗ А-А И ДЕТАЙЛИ НА ПОКРИВА, М 1:50 И М 1:10', 'Разрез изток-запад през склада, хола и верандата, по линията А-А в К1 и К3. Коти в метри, размери в сантиметри.', 'K8-section-roof-details'); sp = s.sp; Y = 9.6; p = Pen(sp, 0, 0, 50); cutl = LineString([(-5, Y), (30, Y)])
    p.fill([(-1.5, -1.35), (22, -1.35), (22, 0), (-1.5, 0)], SOIL)
    def span(g): return [(q.bounds[0], q.bounds[2]) for q in getattr(g, 'geoms', [g]) if not q.is_empty]
    for x0, x1, top, h, sc in ((.25, 7.45, .26, .15, 0), (7.7, 16.75, .44, .12, 1), (17.0, 20.8, .44, .12, 0)):
        p.rect(x0, -.3, x1, top - h - .2, (238, 232, 218), 0); p.rect(x0, top - h - .2, x1, top - h, GRAVEL, 9); p.rect(x0, top - h, x1, top, CONC, 25)
        if sc: p.rect(x0, top, x1, top + .1, INS, 9); p.rect(x0, top + .1, x1, top + .16, LEAN, 9)
    p.rect(17.0, .44, 21.0, .6, LEAN, 9)
    for x0, x1 in span(m.STRIPS.intersection(cutl)): p.rect(x0 - .05, -1.1, x1 + .05, -1, LEAN, 9); p.rect(x0, -1, x1, -.6, CONC, 35)
    for x0, x1 in span(m.FWALL.intersection(cutl)): p.rect(x0, -.6, x1, .26 if x0 < 7 else .44, CONC, 35)
    p.rect(20.7, -1, 21.1, -.7, CONC, 25); p.rect(20.8, -.7, 21.0, .44, CONC, 25)
    p.shape(unary_union([box(-.5, SB, 17.5, 3.8), box(-.5, 3.6, -.4, 3.8), box(17.4, 3.6, 17.5, 3.8), *[box(a[0] - .125, 3.8 - z[1], a[0] + .125, 3.8) for a, z in m.BEAMS.values() if a[0] == a[2] and a[1] < Y < a[3]]]), CONC, lw=50)
    for w in m.WALLS:
        if not w[1] <= Y <= w[3] or w[2] - w[0] > .3: continue
        b = .26 if w[0] < 7 else .44; o = next((o for o in m.OPEN if o[0][0] == w[0] and o[0][1] < Y < o[0][3]), None); p.rect(w[0], 3.4, w[2], 3.8, CONC, 35)
        if o: p.rect(w[0], b, w[2], o[1], BLOCK, 25); p.rect(w[0], o[2], w[2], o[2] + .2, CONC, 25); p.rect(w[0], o[2] + .2, w[2], 3.4, BLOCK, 25); [p.ln([(w[0] + k, o[1]), (w[0] + k, o[2])], 'MASONRY', 13) for k in (0, .1, .15, .25)]
        else: p.rect(w[0], b, w[2], 3.4, BLOCK, 25)
    p.rect(5.25, .26, 5.37, SB - .02, (246, 232, 220), 18)
    x = -.5; prof = []
    while x <= 17.501: prof.append((x, 3.8 + roof.R['slope'] * roof.depth(Point(x, Y)))); x += .05
    v = .10; d = .16 / roof.COS; clip = lambda y: max(y, 3.8); up = prof; mid = [(a, clip(b - v)) for a, b in prof]; low = [(a, clip(b - v - d)) for a, b in prof]
    p.fill(up + mid[::-1], TILE); p.fill(mid + low[::-1], WOOD); p.ln(up, 'ROOF', 50); p.ln(mid, 'TIMBER', 13); p.ln(low, 'TIMBER', 25)
    for g, dd in roof.PURLINS:
        q = g.intersection(cutl)
        if q.is_empty or q.geom_type != 'Point': continue
        t = 3.8 + roof.R['slope'] * dd - v - d + .02; p.rect(q.x - .06, 3.88, q.x + .06, t - .16, WOOD, 18, 'TIMBER'); p.rect(q.x - .3, 3.8, q.x + .3, 3.88, WOOD, 18, 'TIMBER'); p.rect(q.x - .07, t - .16, q.x + .07, t, WOOD, 25, 'TIMBER')
    for q in span(roof.inset(roof.RINGS[0]).intersection(cutl)):
        for x in q: p.rect(x - .06, 3.8, x + .06, 3.88, WOOD, 18, 'TIMBER')
    p.rect(20.78, .6, 20.92, 3.1, WOOD, 18, 'TIMBER'); p.rect(20.78, 3.1, 20.92, 3.28, WOOD, 18, 'TIMBER'); p.rect(17, 3.1, 17.08, 3.28, WOOD, 18, 'TIMBER'); p.rect(17, 3.28, 21.3, 3.44, WOOD, 18, 'TIMBER')
    p.ln([(-1.5, 0), (0, 0)], lw=70); p.ln([(21, 0), (22, 0)], lw=70)
    for y, x in ((0, -1.2), (SB, -1.2), (3.8, -1.2), (.26, 2.2), (.6, 10.0), (-1, -1.2)): p.level(x, y, y) if y != SB else (p.ln([(-1.5, SB), (-.5, SB)], 'DIMENSIONS', 9), p.text(lvl(SB), (-1.2, SB - .12), 2.3))
    p.level(8.5, 6.44, 6.44)
    for t, q in (('склад', (2.7, 1.9)), ('котелно', (6.4, 1.9)), ('хол', (12.2, 1.9)), ('веранда с пергола', (19.0, 1.9))): p.text(t, q, 3)
    p.dim((0, -1.1), (7.575, -1.1), -5); p.dim((7.575, -1.1), (17, -1.1), -5); p.dim((17, -1.1), (21, -1.1), -5); p.dim((14.6, .6), (14.6, SB), 0); p.dim((3.6, .26), (3.6, SB), 0)
    s.view(16, 350, 490, 180, -1.9, -1.75, 50)
    # стреха, М 1:10
    q = Pen(sp, 40, 0, 10); R_ = roof.R; f = lambda x: 3.8 + R_['slope'] * x; dv = .16 / roof.COS; E = 2.35
    q.shape(unary_union([box(0, SB, E, 3.8), box(0, 3.6, .1, 3.8), box(.5, 3.4, .75, 3.8)]), CONC, lw=50); q.rect(.5, 3.1, .75, 3.4, BLOCK, 25); start = v / R_['slope']
    body = [(start, 3.8), (E, f(E) - v), (E, f(E) - v - dv), ((dv + v) / R_['slope'], 3.8)]; q.fill(body, WOOD); q.ln(body, 'TIMBER', 35, True); q.fill([(0, 3.8), (E, f(E)), (E, f(E) - v), (start, 3.8)], TILE); q.ln([(0, 3.8), (E, f(E))], 'ROOF', 60)
    r1 = roof.RINGS[0]; yb = f(r1) - v - dv; q.rect(r1 - .06, 3.8, r1 + .06, max(yb, 3.88), WOOD, 35, 'TIMBER'); q.ln([(r1, 3.69), (r1, 3.95)], 'REBAR', 80); q.ln([(r1 - .025, 3.9), (r1 + .025, 3.9)], 'REBAR', 80)
    q.bar([(.03, SB + .03), (E, SB + .03)], 40); q.bar([(.03, 3.77), (E, 3.77)], 40, top=True); q.bar([(.53, 3.77), (.03, 3.77), (.03, 3.63), (.07, 3.63), (.07, SB + .03), (.53, SB + .03)], 50); q.bar([(.53, 3.43), (.72, 3.43), (.72, 3.77), (.53, 3.77)], 35, True)
    for a in (.548, .702):
        for b in (3.448, 3.752): q.dot(a, b, .007)
    q.rect(-.14, 3.68, -.01, 3.79, None, 35, 'ROOF'); q.dim((0, 3.6), (0, 3.8), 3); q.dim((0, 3.6), (.5, 3.6), -5); q.dim((0, f(E) + .02), (r1, f(E) + .02), 2)
    q.text('керемиди, летви 5/5, контралетви 3/5, мембрана, обшивка 2,5', (.02, 4.86), 2.5, align=TA.LEFT); q.ln([(1.17, 4.85), (1.75, f(1.75) - .03)], 'TEXT', 9); q.text('ребро 8/16 през 75', (.2, 4.70), 2.5, align=TA.LEFT); q.ln([(.58, 4.68), (1.4, f(1.4) - .15)], 'TEXT', 9); q.note((r1 + .04, 3.84), (r1 + .3, 3.4), 'легло 12/8, анкер М12 през 100', 2.5); q.note((.68, 3.5), (.95, 3.25), 'пояс П 25/40', 2.5); q.text('улук', (-.17, 3.6), 2.5, 90, align=TA.MIDDLE_RIGHT); q.text(f'U Ø8/20, поз. {pos("ПЛ ръб")}', (.03, 3.35), 2.5, align=TA.LEFT)
    s.P.text('ДЕТАЙЛ 1: СТРЕХА, М 1:10', (16, 300), 3.6, align=TA.LEFT, bold=True); s.view(16, 100, 262, 195, 39.72, 3.0, 10)
    # столица и стойка, М 1:10
    q = Pen(sp, 50, 0, 10); q.rect(-.6, -SH, .6, 0, CONC, 50); q.rect(-.3, 0, .3, .08, WOOD, 35, 'TIMBER'); q.rect(-.06, .08, .06, .95, WOOD, 35, 'TIMBER'); q.rect(-.07, .95, .07, 1.11, WOOD, 35, 'TIMBER'); sl = R_['slope']; b = [(-.62, 1.09 - .62 * sl), (.62, 1.09 + .62 * sl), (.62, 1.09 + .62 * sl + dv), (-.62, 1.09 - .62 * sl + dv)]; q.fill(b, WOOD); q.ln(b, 'TIMBER', 35, True); q.rect(-.55, .72, .55, .86, None, 25, 'TIMBER')
    q.text('клещи 2×5/14', (.33, .79), 2.5); q.note((.05, .5), (.2, .5), 'стойка 12/12', 2.5); q.note((.25, .04), (.2, .24), 'подложка 12/8/60', 2.5); q.note((.05, 1.0), (.17, 1.02), 'столица 14/16', 2.5); q.text('ребро 8/16', (.35, 1.3), 2.5, math.degrees(math.atan(sl))); q.text('плоча 20 см', (0, -SH / 2), 2.5)
    s.P.text('ДЕТАЙЛ 2: СТОЛИЦА, М 1:10', (300, 300), 3.6, align=TA.LEFT, bold=True); s.view(300, 122, 130, 173, 49.35, -.24, 10)
    s.lines(450, 300, 'СВЪРЗВАНЕ НА ДЪРВОТО', ['Ребро към легло: врезка до 3 см и планка от двете страни, 8 гвоздея 4/40 на рамо.', 'Ребро към столица: врезка до 3 см и един винт 8/240.', 'Столица към стойка: длаб 3 см и две ъглови планки 90/90/65.', 'Столица се снажда само върху стойка, с кос зъб и 2 болта М12.', 'Клещи: 2 болта М12 с шайби във всяка стойка.', 'Стойка към подложка: 2 ъглови планки, подложка с 2 дюбела М10 в плочата.', 'Маия и улама: стъпват на стойка в ъгъла на всяка столица.', 'Паянти 5/10 под 45° във всяко крайно поле, в двете посоки.'])
    s.lines(450, 235, 'ВЕРТИКАЛНИ РАЗМЕРИ', ['Светла височина до плочата: 3,00 м в къщата и 3,34 м в гаража, склада и котелното.', 'Под пояса и гредите 25/40: 2,80 м в къщата и 3,14 м в гаража.', 'Било +6,44, комини +6,94, както е на фасадите.']); s.save(out)


def bar_shape(P, r, x, y):
    """Sketch of a bent bar with its sizes, in a 60 x 8 mm cell."""
    d = [num(v).rstrip('0').rstrip(',') for v in r['dims']]; t = lambda s, u, v: P.text(s, (u, v), 1.9); k = r['shape']
    if k == 'I': P.bar([(x + 6, y + 3), (x + 54, y + 3)], 35); t(d[0], x + 30, y + 5)
    elif k == 'L': P.bar([(x + 10, y + 7), (x + 10, y + 1.8), (x + 52, y + 1.8)], 35); a, b = (d[1], d[0]); t(a, x + 6, y + 4.4); t(b, x + 31, y + 3.8)
    elif k == 'U': P.bar([(x + 10, y + 7), (x + 10, y + 1.8), (x + 52, y + 1.8), (x + 52, y + 7)], 35); t(d[0], x + 5.5, y + 4.4); t(d[1], x + 31, y + 3.8); t(d[2], x + 56.5, y + 4.4)
    elif k == 'O': P.bar([(x + 18, y + 1.4), (x + 42, y + 1.4), (x + 42, y + 7), (x + 18, y + 7)], 35, True); P.bar([(x + 18, y + 7), (x + 21, y + 5)], 35); t(d[1], x + 30, y + 3); t(d[0], x + 13, y + 4.2)
    else: P.bar([(x + 14, y + 5.5), (x + 11, y + 3), (x + 49, y + 3), (x + 46, y + 5.5)], 35); t(d[0], x + 30, y + 5)


WHERE = {'ОИ': 'Ивични основи', 'ОС': 'Основни стени', 'Ф1': 'Фундамент Ф1', 'Ф2': 'Фундамент Ф2', 'ОЛ': 'Веранда, тераса', 'К': 'Колони', 'П': 'Пояс П', 'Щ': 'Щурцове', 'ПЛ долу': 'Плоча, долна', 'ПЛ горе': 'Плоча, горна', 'ПЛ ръб': 'Плоча, ръб', 'ПЛ отвор': 'Плоча, отвори', 'ПЛ столчета': 'Плоча'}


def k9(out):
    s = Sheet('К9', 'СПЕЦИФИКАЦИЯ НА АРМИРОВКАТА', 'Стомана B500B. Размерите на огънатите пръти са външни, в метри. Прътите по 12 м се режат на място, снажданията са включени в броя.', 'K9-bar-schedule'); P = s.P; w = (11, 34, 60, 9, 15, 15, 20, 20, 0); n = 47; H_ = 10.6
    def head(x, y):
        cx = x
        for t, a in zip(('Поз.', 'Елемент', 'Форма', 'Ø', 'L, м', 'Брой', 'Общо, м', 'Маса, кг'), w): P.text(t, (cx + 1.5, y + 1.6), 2.3, align=TA.LEFT, bold=True); cx += a
        P.ln([(x, y), (x + sum(w), y)], 'SHEET', 35)
    for i, r in enumerate(m.ROWS):
        c, k = divmod(i, n); x, y = 16 + c * 200, 545 - 5 - H_ * (k + 1)
        if k == 0: head(x, 541)
        cx = x
        for t, a in zip((r['pos'], WHERE.get(r['el'], 'Колони ' + r['el'][2:] if r['el'].startswith('К ') else 'Греда ' + r['el']), None, r['d'], num(r['l']), r['n'], num(r['n'] * r['l'], 1), num(r['kg'], 1)), w):
            if t is None: bar_shape(P, r, cx, y + 1)
            else: P.text(str(t), (cx + 1.5, y + 4), 2.3, align=TA.LEFT)
            cx += a
        P.ln([(x, y), (x + sum(w), y)], 'SHEET', 9)
    by = defaultdict(lambda: [0, 0])
    for r in m.ROWS: by[r['d']][0] += r['n'] * r['l']; by[r['d']][1] += r['kg']
    y = s.table(620, 545, (24, 40, 36, 36), [('Ø', 'Дължина, м', 'кг/м', 'Маса, кг')] + [(f'Ø{d}', num(a, 0), num(m.MASS[d], 3), num(b, 0)) for d, (a, b) in sorted(by.items())] + [('Общо', '', '', num(m.KG, 0))], 2.8, 7)
    y = s.table(620, y, (80, 56), [('Елемент', 'Маса, кг')] + [({'ОИ': 'Ивични основи', 'ОС': 'Основни стени', 'ОЛ': 'Веранда, тераса, площадка', 'К': 'Колони', 'П': 'Пояс', 'Щ': 'Щурцове', 'ПЛ': 'Плоча'}.get(k, ('Фундамент ' if k[0] == 'Ф' else 'Греда ') + k), num(v, 0)) for k, v in m.KG_EL.items()], 2.6, 6)
    s.lines(620, y, 'ИЗВЪН ТАБЛИЦАТА', [f'Мрежа Ø6/15/15 в подовите плочи: {num(m.QTY["mesh6"], 0)} кг.', f'Мрежа Ø8 в пода на гаража и парапета на терасата: {num(m.QTY["mesh8"], 0)} кг.', '2Ø6 във фугите на зида при колоните: виж КСС.', 'Отпадък от рязане не е включен.', '', 'Диаметри на огъване: 4Ø за пръти до Ø16.', 'Снаждане 50Ø, разместено, до половината пръти в сечение.'], 2.6); s.save(out)
