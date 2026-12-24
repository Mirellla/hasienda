"""Bill of quantities workbook with live formulas."""
import math
import sys
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

import model as m
import roof
from draw import num

Q, PR = m.QTY, m.C['prices']
KSUM = sum(max(1, round((m.SOFFIT - .44) / .48)) * 2 for _ in m.COLS) * 1.45 * .222   # 2Ø6 през колоната, по 60 см в зида
PERG = 3 * .14 ** 2 * 2.5 + .14 * .18 * 8 + .08 * .18 * 8 + 17 * .08 * .16 * 4.3
G = [
    ('Земни работи', [
        ('Трасиране на сградата от геодезист', 'бр.', 1, 'survey', '1 сграда'), ('Отнемане на хумус 30 см, складиране на място', 'м³', Q['humus'], 'humus', f'{num(Q["strip_area"], 1)} м² (сграда и веранда + 1 м) × 0,30'),
        ('Машинен изкоп за основи до −1,10', 'м³', Q['exc_m'], 'excavation', '92 % от ивиците с 30 см работно място × 0,80 м'), ('Ръчен изкоп и подравняване на дъното', 'м³', Q['exc_h'], 'excavation_hand', '8 % от изкопа'),
        ('Обратен насип с пръст от изкопа, уплътнен', 'м³', Q['backfill'], 'backfill', 'изкоп минус обема на основите под −0,30'), ('Извозване на излишна пръст', 'м³', Q['haul'], 'haul', 'обемът на основите под −0,30'),
        ('Насип от баластра под подовите плочи, уплътнен', 'м³', Q['fill_buy'], 'fill', 'къща и веранда 42 см, гараж 21 см'), ('Трамбован чакъл 20 см под подовите плочи', 'м³', Q['gravel'], 'gravel', f'{num(Q["a_house"] + Q["a_garage"] + Q["a_out"], 1)} м² × 0,20')]),
    ('Бетон, кофраж и армировка', [
        ('Подложен бетон C12/15, 10 см', 'м³', Q['lean'], 'lean', 'площ на основите + 5 см от всяка страна'), ('Бетон C25/30 за ивици и единични фундаменти', 'м³', Q['c_foot'], 'concrete', 'ивици 60/40 и 80/40, Ф1, Ф2, леки ивици 40/30'),
        ('Бетон C25/30 за основни стени', 'м³', Q['c_fwall'], 'concrete', '25 см до +0,44 и +0,26, леки стени 20 см'), ('Бетон C25/30 за подови плочи върху насип', 'м³', Q['c_ground'], 'concrete', f'къща {num(Q["a_house"], 1)} и веранда {num(Q["a_out"], 1)} м² × 0,12, гараж {num(Q["a_garage"], 1)} м² × 0,15'),
        ('Бетон C25/30 за колони', 'м³', Q['c_col'], 'concrete', f'{Q["n_col"]} колони до +3,40'), ('Бетон C25/30 за пояси, греди и щурцове', 'м³', Q['c_beam'] + Q['c_lintel'], 'concrete', f'пояс {num(Q["l_belt"], 1)} м под плочата, {len(m.BEAMS)} греди, {len(m.LINTELS)} щурца'),
        ('Бетон C25/30 за плоча 20 см', 'м³', Q['c_slab'], 'concrete', f'{num(roof.EAVES.area, 1)} м² × 0,20 без отворите за комини'), ('Бетон C25/30 за външни стъпала и парапет на терасата', 'м³', Q['steps'] + Q['parapet'], 'concrete', 'стъпала при веранда и вход, парапет 5,00 × 1,00 × 0,12'),
        ('Бетонпомпа', 'бр.', 5, 'pump', 'ивици, стени, подове, колони, плоча'), ('Кофраж за основи и основни стени', 'м²', Q['f_foot'] + Q['f_fwall'], 'form_foundation', 'двете страни на стените и ивиците'),
        ('Кофраж за колони', 'м²', Q['f_col'], 'form_column', 'страните без зид'), ('Кофраж за пояси, греди и щурцове', 'м²', Q['f_beam'] + Q['f_lintel'], 'form_beam', 'страници и дъна над отворите'),
        ('Кофраж за плоча с подпори до 3,60 м и ръб', 'м²', Q['f_slab'] + Q['f_edge'], 'form_slab', 'светла площ без стените и гредите, ръб 20 см'), ('Армировка B500B по спецификацията, с 3 % отпадък', 'кг', '=ROUND(Армировка!H{last}*1.03,0)', 'rebar', 'лист „Армировка“'),
        ('Мрежи Ø6 и Ø8 за подови плочи и парапет', 'кг', Q['mesh6'] + Q['mesh8'], 'mesh', 'с 10 % застъпване'), ('Арматура 2Ø6 във фугите на зида при колоните', 'кг', KSUM, 'rebar', 'през 2 реда, по 2 пръта от 1,45 м'), ('Полиетиленово фолио 0,2 мм под плочите', 'м²', Q['foil'], 'foil', 'с 10 % застъпване'), ('Лабораторни проби на бетона и уплътняването', 'бр.', 1, 'lab', 'комплект')]),
    ('Зидария', [
        ('Носеща зидария 25 см, блокове fb ≥ 10, разтвор М10, запълнени фуги', 'м²', Q['m25'], 'masonry25', 'без отвори, колони, щурцове и пояс'), ('Преградни стени 12 см', 'м²', Q['m12'], 'masonry12', 'без отворите, до 2 см под плочата'), ('Готов щурц за врата в стена 12 см', 'бр.', Q['n_l12'], 'lintel12', 'брой врати в стени 12 см'), ('Фасадно скеле', 'м²', Q['ext'] * 3.8, 'scaffold', f'{num(Q["ext"], 1)} м × 3,80')]),
    ('Изолации на основите', [
        ('Хидроизолация по основните стени, 2 пласта с грунд', 'м²', Q['wp'], 'waterproof', f'{num(Q["ext"], 1)} м × 1,04'), ('Хоризонтална изолация под зидарията', 'м²', Q['dpc'], 'dpc', 'площ на всички стени'), ('Топлоизолация XPS 8 см по цокъла и основната стена', 'м²', Q['xps'], 'xps', 'като хидроизолацията'), ('Дренажна мембрана', 'м²', Q['ext'] * .6, 'membrane_drain', f'{num(Q["ext"], 1)} м × 0,60')]),
    ('Покрив', [
        ('Дървена конструкция C24, доставка и монтаж', 'м³', Q['v_timber'] * 1.05, 'timber', 'по таблицата в К7 с 5 % отпадък'), ('Дъсчена обшивка 2,5 см', 'м²', Q['a_roof'], 'boards', f'{num(roof.EAVES.area, 1)} м² в план / cos 18,3°'), ('Импрегниране на дървото', 'м²', Q['a_roof'], 'impregnation', 'по площта на покрива'),
        ('Дифузионна мембрана', 'м²', Q['a_roof'] * 1.1, 'membrane', 'с 10 % застъпване'), ('Контралетви и летви', 'м²', Q['a_roof'], 'battens', 'по площта на покрива'), ('Керемиди, доставка', 'м²', Q['a_roof'] * 1.05, 'tiles', 'с 5 % отпадък'), ('Нареждане на керемиди', 'м²', Q['a_roof'], 'tile_laying', 'по площта на покрива'),
        ('Капаци по било и ръбове', 'м', Q['hips'] + Q['ridge'], 'ridge_caps', f'ръбове {num(Q["hips"], 1)} + била {num(Q["ridge"], 1)}'), ('Обшивка на улами', 'м', Q['valley'], 'valley', '3 улами'), ('Улуци с куки', 'м', Q['gutter'], 'gutter', 'по целия ръб'), ('Водосточни тръби', 'м', Q['down'], 'downpipe', '8 × 4,20'), ('Обшивка на ръба на плочата', 'м', Q['gutter'], 'edge_flashing', 'по целия ръб'),
        ('Анкери М12 за леглото', 'бр.', Q['anch'], 'anchor', 'през 1,00 м'), ('Метални връзки ребро към легло', 'бр.', Q['straps'] * 2, 'strap', f'{Q["straps"]} ребра × 2')]),
    ('Комини и пергола', [
        ('Комин в котелното, керамична тръба и тяло, до +6,94', 'м', Q['chim'][0], 'chimney', 'от +0,26'), ('Комин Ø200 за камината, до +6,94', 'м', Q['chim'][1], 'chimney', 'от +1,70'), ('Шапка и обшивка на комин', 'бр.', 2, 'chimney_head', '2 комина'), ('Пергола на верандата, дърво C24', 'м³', PERG, 'pergola', '3 колони 14/14, греди 14/18 и 8/18, 17 летви 8/16')])]
DEC = {'м³': 1, 'м²': 1, 'м': 1, 'кг': 0, 'бр.': 0}


def qty(u, q): return round(m.KG * 1.03) if isinstance(q, str) else round(q, DEC[u])


def total(groups=G): return sum(round(qty(u, q) * PR[p][0], 2) for _, rows in groups for _, u, q, p, _ in rows)


def pdf_copy(path):
    from report import pdf, table
    e = lambda v, d=2: f'{v:,.{d}f}'.replace(',', ' ').replace('.', ','); W = ('6%', '48%', '8%', '12%', '11%', '15%'); o = ['<h1>Количествено-стойностна сметка</h1><p class=sub>Груб строеж с покрив. Едноетажна къща, УПИ 1.43. Цени в евро без ДДС, декември 2026. Произходът на всяка цена е в Excel файла.</p>']
    for g, (name, rows) in enumerate(G, 1): o.append(f'<h2>{g}. {name}: {e(total([(name, rows)]))} EUR</h2>' + table([('№', 'Вид работа', 'Мярка', 'Количество', 'Ед. цена', 'Стойност')] + [(f'{g}.{k}', t, u, e(qty(u, q), DEC[u]), e(PR[p][0]), e(round(qty(u, q) * PR[p][0], 2))) for k, (t, u, q, p, _) in enumerate(rows, 1)], W))
    s = total(); c = round(s * m.C['contingency'], 2); v = round((s + c) * m.C['vat'], 2); o.append('<h2>Обобщение</h2>' + table([('Показател', 'EUR'), ('Сбор без ДДС', e(s)), ('Непредвидени 10 %', e(c)), ('Общо без ДДС', e(s + c)), ('ДДС 20 %', e(v)), ('<b>Общо с ДДС</b>', f'<b>{e(s + c + v)}</b>')], ('75%', '25%'))); o.append('<p>Не са включени: прозорци, врати, мазилки, фасадна изолация, замазки, настилки и инсталации.</p>'); pdf(path, ''.join(o), 'КСС, част „Конструктивна“')


def main(path):
    wb = Workbook(); ws = wb.active; ws.title = 'КСС'; thin = Side(style='thin', color='B8BCC4'); box_ = Border(top=thin, bottom=thin, left=thin, right=thin); head = PatternFill('solid', fgColor='2F3B4C'); grp = PatternFill('solid', fgColor='E3E8EF'); inp = Font(name='Arial', size=10, color='0000FF'); F = lambda **k: Font(name='Arial', size=k.pop('size', 10), **k)
    ws['A1'] = 'КОЛИЧЕСТВЕНО-СТОЙНОСТНА СМЕТКА: груб строеж с покрив'; ws['A1'].font = F(bold=True, size=14); ws['A2'] = 'Едноетажна къща, УПИ 1.43. Застроена площ 329,35 м², с терасата и верандата 369,23 м². По чертежи К1 до К9. Цени в евро без ДДС, декември 2026.'
    ws['A3'] = 'Сините цени се сменят с офертата на изпълнителя и сборовете се преизчисляват. Не са включени: прозорци, врати, мазилки, фасадна изолация, замазки, настилки, инсталации.'
    for c in ('A2', 'A3'): ws[c].font = F(italic=c == 'A3')
    r = 5
    def row(vals, fonts=None, fill=None):
        nonlocal r
        for i, v in enumerate(vals, 1):
            c = ws.cell(r, i, v); c.font = (fonts or {}).get(i, F()); c.border = box_; c.alignment = Alignment(wrap_text=i in (2, 7, 8), vertical='top', horizontal='right' if i in (4, 5, 6) else 'left')
            if fill: c.fill = fill
        r += 1
    hf = F(bold=True, color='FFFFFF'); row(('№', 'Вид работа', 'Мярка', 'Количество', 'Ед. цена', 'Стойност', 'Как е сметнато', 'Произход на цената'), {i: hf for i in range(1, 9)}, head); ws.freeze_panes = 'A6'; subs = []; last = len(m.ROWS) + 5
    for g, (name, rows) in enumerate(G, 1):
        top = r; row((g, name, None, None, None, None, None, None), {i: F(bold=True) for i in range(1, 9)}, grp); a = r
        for k, (t, u, q, p, how) in enumerate(rows, 1):
            row((f'{g}.{k}', t, u, q.format(last=last) if isinstance(q, str) else round(q, DEC[u]), PR[p][0], f'=ROUND(D{r}*E{r},2)', how, PR[p][1]), {5: inp}); ws.cell(r - 1, 4).number_format = '#,##0' if DEC[u] == 0 else '#,##0.0'; ws.cell(r - 1, 5).number_format = ws.cell(r - 1, 6).number_format = '#,##0.00'
        ws.cell(top, 6, f'=SUM(F{a}:F{r - 1})').number_format = '#,##0.00'; ws.cell(top, 6).font = F(bold=True); subs.append(top)
    r += 1; s0 = r
    for t, f in (('Сбор без ДДС', '=' + '+'.join(f'F{x}' for x in subs)), (f'Непредвидени {m.C["contingency"] * 100:.0f} %', f'=ROUND(F{s0}*{m.C["contingency"]},2)'), ('Общо без ДДС', f'=F{s0}+F{s0 + 1}'), (f'ДДС {m.C["vat"] * 100:.0f} %', f'=ROUND(F{s0 + 2}*{m.C["vat"]},2)'), ('Общо с ДДС', f'=F{s0 + 2}+F{s0 + 3}'), ('На м² от 329,35 м², с ДДС', f'=F{s0 + 4}/329.35')):
        row((None, t, 'EUR', None, None, f, None, None), {i: F(bold=True) for i in range(1, 9)}, grp if 'Общо' in t else None); ws.cell(r - 1, 6).number_format = '#,##0.00'
    for c, w in zip('ABCDEFGH', (6, 56, 8, 12, 11, 15, 52, 48)): ws.column_dimensions[c].width = w
    ws.page_setup.orientation = 'landscape'; ws.page_setup.paperSize = 9; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True; ws.print_title_rows = '5:5'
    wa = wb.create_sheet('Армировка'); wa['A1'] = 'СПЕЦИФИКАЦИЯ НА АРМИРОВКАТА, стомана B500B'; wa['A1'].font = F(bold=True, size=13); wa['A2'] = 'Формите на прътите са в чертеж К9.'; wa['A2'].font = F()
    for i, t in enumerate(('Поз.', 'Елемент', 'Бележка', 'Ø, мм', 'Дължина, м', 'Брой', 'Общо, м', 'Маса, кг', 'кг/м'), 1): c = wa.cell(4, i, t); c.font = hf; c.fill = head; c.border = box_
    from details import WHERE
    for k, b in enumerate(m.ROWS, 5):
        for i, v in enumerate((b['pos'], WHERE.get(b['el'], ('Колони ' if b['el'][0] == 'К' else 'Греда ') + b['el'].replace('К ', '')), b['note'] if 'key' not in b else 'допълнителна над опора', b['d'], b['l'], b['n'], f'=E{k}*F{k}', f'=G{k}*I{k}', m.MASS[b['d']]), 1): c = wa.cell(k, i, v); c.font = F(); c.border = box_; c.number_format = {5: '0.00', 7: '#,##0.0', 8: '#,##0.0', 9: '0.000'}.get(i, 'General')
    k = len(m.ROWS) + 5; assert k == last; wa.cell(k, 2, 'Общо').font = F(bold=True); wa.cell(k, 8, f'=SUM(H5:H{k - 1})').font = F(bold=True); wa.cell(k, 8).number_format = '#,##0'
    for j, d in enumerate(sorted({b['d'] for b in m.ROWS})): wa.cell(5 + j, 11, f'Ø{d}').font = F(); c = wa.cell(5 + j, 12, f'=SUMIF(D5:D{k - 1},{d},H5:H{k - 1})'); c.font = F(); c.number_format = '#,##0'
    wa.cell(4, 11, 'Диаметър').font = F(bold=True); wa.cell(4, 12, 'Маса, кг').font = F(bold=True); wa.freeze_panes = 'A5'
    for c, w in zip('ABCDEFGHIKL', (6, 24, 42, 8, 12, 9, 11, 11, 8, 11, 11)): wa.column_dimensions[c].width = w
    wb.save(path); s = total(); print('KSS', round(s), 'с непредвидени и ДДС', round(s * 1.1 * 1.2)); return s


if __name__ == '__main__': main(sys.argv[1]); pdf_copy(sys.argv[1].replace('.xlsx', '.pdf'))
