"""Sheets E1 (heated boundary, 1:100) and E2 (elements and junctions, 1:10). python drawings.py OUT"""
import sys

import envelope as e

sys.path.insert(0, str(e.SRC))
from ezdxf.enums import TextEntityAlignment as TA  # noqa: E402
from shapely.geometry import LineString, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import draw  # noqa: E402
from draw import Pen, num  # noqa: E402

COLOR = {'plaster_in': (226, 226, 222), 'brick': (238, 200, 176), 'concrete': (196, 200, 207), 'screed': (214, 210, 200), 'eps_wall': (255, 226, 120), 'render': (150, 150, 150), 'wool_garage': (250, 190, 205), 'wool_attic': (250, 190, 205), 'eps_floor': (255, 226, 120), 'xps': (150, 200, 235), 'timber': (214, 176, 128), 'ground': (232, 224, 208), 'fill': (222, 216, 200), 'frame': (255, 255, 255), 'glass': (176, 204, 219), 'tile': (190, 96, 66)}
NAME = {'plaster_in': 'вътрешна мазилка', 'brick': 'керамични блокове', 'concrete': 'стоманобетон', 'screed': 'циментова замазка', 'eps_wall': 'графитен EPS', 'render': 'шпакловка и мазилка', 'wool_garage': 'каменна вата', 'wool_attic': 'минерална вата', 'eps_floor': 'EPS 150'}
WARM, COLD = (253, 238, 222), (228, 233, 240)
DATE = 'декември 2026, по разпределение v23'


class Sheet(draw.Sheet):
    def __init__(self, code, title, sub, name, size):
        self.W, self.H = size; self.d = draw.new_doc(); self.sp = self.d.modelspace(); self.code, self.name = code, name; self.d.layouts.rename('Layout1', code); self.ps = self.d.paperspace(code); self.ps.page_setup(size=size, margins=(0, 0, 0, 0), units='mm')
        P = self.P = Pen(self.ps, k=1); P.ln([(8, 8), (self.W - 8, 8), (self.W - 8, self.H - 8), (8, self.H - 8)], 'SHEET', 50, True); P.text(f'{code}  {title}', (14, self.H - 19), 5, align=TA.LEFT, bold=True); P.text(sub, (14, self.H - 26), 2.5, align=TA.LEFT)
        x, y, w = self.W - 8 - 150, 8, 150; P.ln([(x, y), (x + w, y), (x + w, y + 32), (x, y + 32)], 'SHEET', 35, True)
        for i, (a, b) in enumerate((('Чертеж', f'{code}: {title.split(", М ")[0].capitalize()}'), ('Дата и версия', DATE), ('Проектант ОВК с ППП', 'име, подпис, печат'), ('Обект', 'Едноетажна къща, УПИ 1.43'))):
            if i: P.ln([(x, y + 8 * i), (x + w, y + 8 * i)], 'SHEET', 13)
            P.text(a, (x + 3, y + 2.8 + 8 * i), 2.3, align=TA.LEFT); P.text(b, (x + 45, y + 2.8 + 8 * i), 2.3, align=TA.LEFT, bold=i != 2)
        P.text('ЗА ПРОВЕРКА. НЕ Е ПОДПИСАН ОТ ПРОЕКТАНТ', (x, y + 35), 2.4, align=TA.LEFT, bold=True)


def window_names():
    """П1, П2 ... by size, the widest first."""
    sizes = sorted({(w['w'], w['h'], w['door']) for w in e.WINDOWS}, key=lambda s: (-s[0] * s[1], s[2])); return {s: f'П{i + 1}' for i, s in enumerate(sizes)}


def window_rows():
    out = []
    for (w, h, door), n in window_names().items():
        same = [x for x in e.WINDOWS if (x['w'], x['h'], x['door']) == (w, h, door)]; out.append((n, f'{w * 100:.0f}/{h * 100:.0f}', len(same), 'врата' if door else 'прозорец', num(same[0]['u'])))
    return out


def e1(out):
    s = Sheet('Е1', 'ГРАНИЦА НА ОТОПЛЯЕМИЯ ОБЕМ, М 1:100', 'Топлоизолацията обикаля отопляемата част без прекъсване. Гаражът, складът и котелното не се отопляват.', 'E1-heated-boundary', (420, 297))
    p = Pen(s.sp, scale=100); s.view(14, 16, 232, 250, -2.6, -1.6, 100)
    p.shape(e.MASONRY, WARM, lw=0); p.shape(e.GARAGE, COLD, lw=0)
    openings = unary_union([box(*[v / 100 for v in o[:4]]) for o in e.PLAN['openings25'] + e.PLAN['openings12']])
    walls = unary_union(e.WALLS25 + e.WALLS12).difference(openings); p.shape(walls, (120, 122, 128), lw=18)
    through = lambda q, v: box(q.bounds[0] - (0 if v in 'SN' else .2), q.bounds[1] - (.2 if v in 'SN' else 0), q.bounds[2] + (0 if v in 'SN' else .2), q.bounds[3] + (.2 if v in 'SN' else 0)); outer = e.HEATED.difference(e.MASONRY.union(e.GARAGE))
    p.shape(outer.difference(unary_union([through(w['rect'], w['side']) for w in e.WINDOWS + [e.ENTRANCE]])), COLOR['eps_wall'], lw=13)
    inner = unary_union([box(7.37, 1.5, 7.45, 10.75), box(1.0, 10.67, 7.45, 10.75)]).difference(e.GARAGE_DOOR['rect'].buffer(.1, join_style='mitre')).difference(walls); p.shape(inner, COLOR['wool_garage'], lw=13)
    gar = e.GARAGE.exterior.buffer(.05, single_sided=False).difference(e.GARAGE.union(e.MASONRY)); gar = gar.difference(unary_union([box(*[v / 100 for v in o[:4]]).buffer(.1) for o in e.PLAN['openings25']])); p.shape(gar, COLOR['eps_wall'], lw=9)
    for o in e.PLAN['openings25']:
        q = box(*[v / 100 for v in o[:4]])
        if q.distance(e.GARAGE.exterior) < .01 and q.distance(e.MASONRY) > .2: p.shape(q, COLOR['glass'] if o[6] == 'прозорец' else (150, 100, 60), lw=13)
    names = window_names()
    for w in e.WINDOWS:
        r = w['rect']; p.shape(r, COLOR['glass'], lw=13); x, y = r.centroid.coords[0]; d = {'S': (0, -.55), 'N': (0, .55), 'E': (.6, 0), 'W': (-.6, 0)}[w['side']]; p.tag(names[(w['w'], w['h'], w['door'])], (x + d[0], y + d[1]), 2.4, bold=True, rgb=(0, 90, 170))
    p.shape(e.ENTRANCE['rect'], (150, 100, 60), lw=13); p.tag('ВВ', (8.65, 1.0), 2.4, bold=True, rgb=(120, 70, 30)); p.shape(e.GARAGE_DOOR['rect'], (150, 100, 60), lw=13); p.tag('ВГ', (6.95, 6.23), 2.4, bold=True, rgb=(120, 70, 30))
    for l in [l for _, l in e.FACADES] + e.SHARED: p.ln(list(l.coords), 'REBAR', 50)
    for t, q, c in (('Хол', (12.0, 9.6), 1), ('Кухня', (14.8, 15.0), 1), ('Антре', (9.1, 4.2), 1), ('Кабинет', (13.2, 3.9), 1), ('Коридор', (8.0, 15.9), 1), ('Детска', (4.0, 13.0), 1), ('Детска', (3.5, 18.0), 1), ('Род. спалня', (12.2, 19.6), 1), ('Гараж', (2.0, 3.0), 0), ('Склад', (2.8, 8.8), 0)):
        p.text(t, q, 2.8, bold=True); p.text('20 °C' if c else 'без отопление', (q[0], q[1] - .42), 2.3)
    for t, q in (('Баня', (6.7, 17.8)), ('Баня', (11.7, 15.6)), ('Баня', (14.7, 6.65)), ('Антре', (12.0, 6.65))): p.text(t, q, 2.2)
    p.text('Гардеробно, 20 °C', (8.35, 19.4), 2.3, 90); p.text('Пералня', (9.86, 14.2), 1.9); p.text('Котелно', (6.38, 8.5), 2.4, bold=True); p.text('без отопл.', (6.38, 8.1), 2.0)
    p.ln([(18.7, 20.2), (18.7, 21.6), (18.45, 20.9)], 'TEXT', 25); p.ln([(18.7, 21.6), (18.95, 20.9)], 'TEXT', 25); p.text('С', (18.7, 21.95), 3.2, bold=True)
    x, y = 256, 262; g = e.garage()
    y = s.table(x, y, (62, 26, 32, 30), [('Граница', 'Площ, м²', 'U, W/(m²K)', 'До')] + [('Външни стени, 12 см EPS', num(e.WALL, 1), num(e.U_WALL), 'въздух'), ('Таван, 25 см вата', num(e.AREA, 1), num(e.U_CEILING), 'студен покрив'), ('Под, 10 см EPS', num(e.AREA, 1), num(e.ground_u()), 'земя'), ('Стена към гаража, 8 см вата', num(e.SHARED_AREA, 1), num(e.u_value('wall_garage')), 'гараж'), ('Прозорци', num(sum(w['area'] for w in e.WINDOWS), 1), 'по таблицата', 'въздух')], 2.3, 5.6)
    y = s.table(x, y, (18, 32, 20, 44, 36), [('Знак', 'Размер, см', 'Брой', 'Вид', 'Uw, W/(m²K)')] + window_rows() + [('ВВ', '110/210', 1, 'входна врата', f'до {num(e.C["door_entrance"]["u"], 1)}'), ('ВГ', '80/210', 1, 'врата към гаража', f'до {num(e.C["door_garage"]["u"], 1)}')], 2.3, 5.6)
    y -= 1
    for c, t in ((WARM, f'отопляема част, {num(e.AREA, 1)} м² по външни размери'), (COLD, 'неотопляема част'), (COLOR['eps_wall'], 'EPS: 12 см по къщата, 5 см по гаража'), (COLOR['wool_garage'], 'каменна вата 8 см от страната на гаража')): s.P.rect(x, y - 3.4, x + 7, y, c, 13); s.P.text(t, (x + 10, y - 2.6), 2.4, align=TA.LEFT); y -= 5.6
    s.P.ln([(x, y - 1.7), (x + 7, y - 1.7)], 'REBAR', 50); s.P.text('граница на отопляемия обем', (x + 10, y - 2.6), 2.4, align=TA.LEFT); s.save(out)


def layers(p, name, x, y, title):
    """Horizontal stack of one element with thickness, material and λ. Outside or top is on the right."""
    w, h = e.EL[name], .62; q = x
    for m, d in w['layers']: p.rect(q, y, q + d, y + h, COLOR[m], 18); q += d
    p.text(title, (x, y + h + .16), 3, align=TA.LEFT, bold=True); p.text('вътре' if name not in ('ceiling', 'floor') else 'горе' if name == 'floor' else 'долу', (x - .03, y + h / 2), 2.2, 90); p.text({'wall': 'вън', 'wall_garage': 'гараж', 'ceiling': 'студен покрив', 'floor': 'земя'}[name], (q + .05, y + h / 2), 2.2, 90)
    q = x; r = y - .10
    for i, (m, d) in enumerate(w['layers']): p.text(f'{i + 1}. {NAME[m]}, {num(d * 100, 1).replace(",0", "")} см, λ = {num(e.lam(m), 3).rstrip("0")}', (x, r - i * .062), 2.3, align=TA.LEFT); p.text(str(i + 1), (q + d / 2, y + h + .04), 2.2); q += d
    r -= len(w['layers']) * .062 + .02; t = {'wall': f'U = {num(e.u_value("wall"))}, при бетон {num(e.u_value("wall_concrete"))}, допустимо 0,26', 'wall_garage': f'U = {num(e.u_value("wall_garage"))}, допустимо 0,50', 'ceiling': f'R = {num(e.resistance("ceiling"))}, нужно 3,13. U = {num(e.U_CEILING)}', 'floor': f'R = {num(e.resistance("floor"))}, нужно 2,01. U = {num(e.ground_u())}'}[name]; p.text(t, (x, r), 2.5, align=TA.LEFT, bold=True)


def e2(out):
    import junctions
    J = junctions.table(); s = Sheet('Е2', 'ОГРАЖДАЩИ ЕЛЕМЕНТИ И ВЪЗЛИ, М 1:10', 'Размери в сантиметри, U в W/(m²K), R в m²K/W, λ в W/(mK). ψ е допълнителната загуба на метър от възела, W/(mK).', 'E2-elements-junctions', (841, 594))
    s.view(14, 14, 813, 540, 0, 0, 10); M = lambda ox, oy: Pen(s.sp, ox, oy, 10)
    for i, (n, t) in enumerate((('wall', 'Външна стена'), ('wall_garage', 'Стена към гаража, склада и котелното'), ('ceiling', 'Таван под студения покрив'), ('floor', 'Под върху земята'))): layers(M(0, 0), n, .25 + i * 1.95, 4.55, t)
    head = lambda p, x, y, t, k: (p.text(t, (x, y), 3.2, align=TA.LEFT, bold=True), p.text(f'ψ = {num(J[k]["psi"])}, най-студено място вътре {num(20 - 37 * (1 - J[k]["f"]), 1)} °C при −17 °C', (x, y - .085), 2.4, align=TA.LEFT))
    tw, tc, tf = e.EL['wall']['layers'][2][1], e.EL['ceiling']['layers'][2][1], e.EL['floor']['layers'][1][1]; r = .012

    p = M(1.35, 3.05); head(p, -1.1, .86, 'Стреха', 'Стреха: стена, пояс и таван')                 # y = 0 is the slab top
    p.rect(-1.05, -.20, 0, 0, COLOR['concrete']); p.rect(-.25, -.40, 0, -.20, COLOR['concrete']); p.rect(-.25, -.85, 0, -.40, COLOR['brick']); p.rect(0, -.85, tw, .06, COLOR['eps_wall']); p.rect(tw, -.85, tw + r, .06, COLOR['render'], 9); p.rect(-.27, -.85, -.25, -.215, COLOR['plaster_in'], 9); p.rect(-1.05, -.215, -.25, -.20, COLOR['plaster_in'], 9)
    top = lambda x: .05 + .33 * (-.13 - x); xs = [-1.05, -.13, tw]
    p.fill([(-1.05, 0), (0, 0), (0, .12), (-.13, .17), (-.38, .25), (-1.05, .25)], COLOR['wool_attic']); p.ln([(-1.05, .25), (-.38, .25), (-.13, .17), (0, .12), (0, 0)], lw=18); p.rect(-.19, 0, -.07, .08, COLOR['timber'])
    p.fill([(-1.05, top(-1.05)), (.57, top(.57)), (.57, top(.57) + .169), (-1.05, top(-1.05) + .169)], (236, 214, 184)); p.ln([(-1.05, top(-1.05)), (.57, top(.57)), (.57, top(.57) + .169), (-1.05, top(-1.05) + .169)], 'TIMBER', 25, True); p.fill([(-1.05, top(-1.05) + .169), (.57, top(.57) + .169), (.57, top(.57) + .27), (-1.05, top(-1.05) + .27)], COLOR['tile']); p.ln([(-1.05, top(-1.05) + .27), (.57, top(.57) + .27)], 'ROOF', 35)
    p.note((-.75, .12), (-1.0, -.36), 'вата 25 см върху плочата', 2.3); p.note((-.2, .13), (.2, -.34), 'между ребрата ватата изтънява,', 2.3); p.text('над нея 5 см канал за въздух', (.208, -.40), 2.3, align=TA.LEFT); p.note((.06, -.6), (.2, -.6), f'EPS {tw * 100:.0f} см без прекъсване пред пояса', 2.3)

    p = M(3.55, 2.95); head(p, -1.05, .96, 'Цокъл', 'Цокъл: стена, основа и под'); g = -.44            # y = 0 is +0,44
    p.rect(-1.0, -.74, -.25, -.12, COLOR['fill'], 0); p.rect(tw, -.74, .75, g, COLOR['ground'], 0); p.rect(-.25, -.74, 0, 0, COLOR['concrete']); p.rect(-.25, 0, 0, .8, COLOR['brick']); p.rect(-1.0, -.12, -.25, 0, COLOR['concrete']); p.rect(-1.0, 0, -.25, tf, COLOR['eps_floor']); p.rect(-1.0, tf, -.26, tf + .06, COLOR['screed']); p.rect(-.27, tf + .06, -.25, .8, COLOR['plaster_in'], 9)
    p.rect(0, 0, tw, .8, COLOR['eps_wall']); p.rect(tw, 0, tw + r, .8, COLOR['render'], 9); p.rect(0, -.74, .08, 0, COLOR['xps']); p.ln([(.08, g), (.75, g)], lw=50); p.ln([(0, 0), (-.25, 0)], 'REBAR', 50); p.level(-.75, tf + .06, .60); p.level(.55, g, 0)
    p.note((.05, -.25), (.2, -.2), 'XPS 8 см до −0,60', 2.3); p.note((-.6, tf / 2), (-.72, -.3), f'EPS 150, {tf * 100:.0f} см', 2.3); p.note((-.255, tf + .03), (-.72, .45), 'ивица 1 см по стената', 2.3, False); p.note((.06, .5), (.2, .5), f'EPS {tw * 100:.0f} см', 2.3)

    p = M(5.55, 2.55); head(p, -.75, 1.36, 'Прозорец, хоризонтален разрез', 'Прозорци и врати по контура')                                 # masonry face at y = 0, outside is up
    p.rect(-.7, -.25, 0, 0, COLOR['concrete']); p.rect(-.7, -.27, 0, -.25, COLOR['plaster_in'], 9); p.rect(-.7, 0, .04, tw, COLOR['eps_wall']); p.rect(-.7, tw, .04, tw + r, COLOR['render'], 9); p.rect(0, -.08, .115, 0, COLOR['frame'], 35); p.rect(.09, -.062, .6, -.018, COLOR['glass'], 18)
    p.note((.02, .06), (.18, .25), 'EPS покрива касата с 4 см', 2.3); p.note((.06, -.04), (.18, -.25), 'касата е в равнината на зида, с ленти:', 2.3); p.text('паронепропусклива вътре, дифузна вън', (.188, -.31), 2.3, align=TA.LEFT); p.note((.45, -.04), (.45, .13), 'троен пакет, Ug = 0,6', 2.3); p.text('ВЪН', (-.35, .3), 2.6, bold=True); p.text('ВЪТРЕ', (-.35, -.42), 2.6, bold=True)

    p = M(7.25, 3.05); head(p, -.75, .86, 'Плоча към гаража', 'Таван до гаража')
    p.rect(-.7, -.20, .75, 0, COLOR['concrete']); p.rect(-.25, -.40, 0, -.20, COLOR['concrete']); p.rect(-.25, -.85, 0, -.40, COLOR['brick']); p.rect(0, -.85, .08, -.20, COLOR['wool_garage']); p.rect(.08, -.85, .08 + r, -.20, COLOR['render'], 9); p.rect(-.7, 0, .75, tc, COLOR['wool_attic']); p.rect(-.27, -.85, -.25, -.215, COLOR['plaster_in'], 9); p.rect(-.7, -.215, -.25, -.20, COLOR['plaster_in'], 9)
    p.text('ДЕТСКА, ХОЛ', (-.48, -.55), 2.4, bold=True); p.text('ГАРАЖ', (.42, -.72), 2.4, bold=True); p.note((.4, .12), (.05, .42), 'ватата продължава 1 м над гаража', 2.3); p.note((.04, -.5), (.16, -.5), 'каменна вата 8 см', 2.3)

    p = M(1.35, .95); head(p, -1.1, .62, 'Плоча над терасата и входа', 'Плоча над терасата и входа')
    p.rect(-.9, -.20, 1.45, 0, COLOR['concrete']); p.rect(-.25, -.40, 0, -.20, COLOR['concrete']); p.rect(-.25, -.75, 0, -.40, COLOR['brick']); p.rect(0, -.75, tw, -.20, COLOR['eps_wall']); p.rect(tw, -.75, tw + r, -.28, COLOR['render'], 9); p.rect(tw, -.28, 1.0, -.20, COLOR['wool_garage']); p.rect(-.9, 0, 1.0, tc, COLOR['wool_attic']); p.rect(-.27, -.75, -.25, -.215, COLOR['plaster_in'], 9); p.rect(-.9, -.215, -.25, -.20, COLOR['plaster_in'], 9)
    p.note((.6, -.24), (.7, -.45), 'вата 8 см отдолу, 1 м от стената', 2.3); p.note((.6, .12), (.7, .36), 'вата 25 см отгоре, 1 м от стената', 2.3)
    s.lines(330, 205, 'УКАЗАНИЯ', ['1. EPS по фасадата: графитен, λD до 0,031, залепен по контура и в средата, с по 6 пластмасови дюбела на м².', '2. Към гаража се слага само каменна вата, клас А1 по реакция на огън.', '3. Ватата върху плочата е на два пласта с разместени фуги. Под нея няма нужда от фолио: плочата спира парата.', '4. Пътека до комините от дъски върху летви. Ватата не се настъпва.', '5. Всяка тръба и кабел през плочата се уплътнява с лента, преди да се положи ватата.', '6. Замазката не опира в стените. Ивицата по контура се реже след настилката.', '7. Около комините ватата е каменна, с отстоянието, което дава производителят на комина.', '8. Дебелините важат за λ от чертежа. При друга λ дебелината се смята наново.'], 2.7, 6)
    s.save(out)


if __name__ == '__main__':
    for f in (e1, e2): f(sys.argv[1])
