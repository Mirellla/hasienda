"""Drawing kit: model space in cm, one paper layout per sheet in mm, export to DXF, PDF and PNG."""
import math

import ezdxf
import pymupdf
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, pymupdf as pm
from ezdxf.enums import TextEntityAlignment as TA
from ezdxf.math import BoundingBox2d
from shapely.geometry import Point

STEEL, TOPS, CONC, BLOCK, SOIL, LEAN, WOOD, TILE, PALE, DARK, GRAVEL = (170, 0, 110), (0, 90, 170), (200, 204, 210), (238, 214, 196), (232, 224, 208), (214, 214, 210), (214, 176, 128), (190, 96, 66), (228, 231, 235), (70, 72, 80), (222, 216, 200)
LAYERS = {'CONCRETE': (7, 25), 'FILL': (7, 0), 'MASONRY': (7, 18), 'REBAR': (7, 35), 'REBAR_TOP': (7, 35), 'TIMBER': (7, 25), 'ROOF': (7, 25), 'AXES': (8, 13), 'DIMENSIONS': (5, 13), 'TEXT': (7, 18), 'SHEET': (7, 25), 'VIEWPORTS': (8, 0)}
num = lambda v, d=2: f'{v:.{d}f}'.replace('.', ',')
lvl = lambda v: ('±' if abs(v) < .005 else '+' if v > 0 else '−') + num(abs(v))


class Pen:
    """Coordinates in metres at an offset; k turns them into sheet units (100 for model cm, 1 for paper mm)."""
    def __init__(self, sp, ox=0, oy=0, scale=50, k=100): self.sp, self.o, self.k, self.mm = sp, (ox, oy), k, scale / 10 if k == 100 else 1; self.style = f'M{scale}'
    def M(self, p): return (self.o[0] + p[0]) * self.k, (self.o[1] + p[1]) * self.k
    def ln(self, pts, layer='CONCRETE', lw=25, close=False, **a): self.sp.add_lwpolyline([self.M(p) for p in pts], close=close, dxfattribs={'layer': layer, 'lineweight': lw, **a})
    def fill(self, pts, rgb, layer='FILL', holes=()):
        h = self.sp.add_hatch(dxfattribs={'layer': layer}); h.set_solid_fill(); h.rgb = rgb; h.paths.add_polyline_path([self.M(p) for p in pts], is_closed=True)
        for q in holes: h.paths.add_polyline_path([self.M(p) for p in q], is_closed=True, flags=16)
    def shape(self, g, rgb=None, layer='CONCRETE', lw=25, dash=False):
        for p in getattr(g, 'geoms', [g]):
            if p.is_empty or p.geom_type != 'Polygon': continue
            p = p.simplify(1e-4); r = [list(q.coords)[:-1] for q in (p.exterior, *p.interiors)]
            if rgb: self.fill(r[0], rgb, holes=r[1:])
            for q in r:
                if lw: self.dash(q + [q[0]], layer, lw) if dash else self.ln(q, layer, lw, True)
    def rect(self, x0, y0, x1, y1, rgb=None, lw=25, layer='CONCRETE'):
        q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        if rgb: self.fill(q, rgb)
        if lw: self.ln(q, layer, lw, True)
    def dash(self, pts, layer='CONCRETE', lw=18, on=2.4, off=1.2, **a):
        on, off = on * self.mm / self.k, off * self.mm / self.k
        for p, q in zip(pts, pts[1:]):
            L = math.dist(p, q); t = 0
            while L and t < L: f = lambda s: (p[0] + (q[0] - p[0]) * s / L, p[1] + (q[1] - p[1]) * s / L); self.ln([f(t), f(min(t + on, L))], layer, lw, **a); t += on + off
    def bar(self, pts, lw=35, close=False, top=False): self.ln(pts, 'REBAR_TOP' if top else 'REBAR', lw, close)
    def dot(self, x, y, r=.009, top=False): self.fill(list(Point(x, y).buffer(r, 6).exterior.coords)[:-1], TOPS if top else STEEL, 'REBAR_TOP' if top else 'REBAR')
    def circle(self, x, y, r, layer='TEXT', lw=18): self.sp.add_circle(self.M((x, y)), r * self.k, dxfattribs={'layer': layer, 'lineweight': lw})
    def text(self, t, p, h=2.5, rot=0, align=TA.MIDDLE_CENTER, bold=False, layer='TEXT', rgb=None):
        e = self.sp.add_text(t, height=h * self.mm, rotation=rot, dxfattribs={'layer': layer, 'style': 'SITE_B' if bold else 'SITE'}); e.set_placement(self.M(p), align=align)
        if rgb: e.rgb = rgb
    def tag(self, t, p, h=2.5, rot=0, rgb=None, bold=False):
        """Text on a white plate, readable over hatching and bars."""
        w, a = len(t) * h * .36 * self.mm / self.k + .3 * h * self.mm / self.k, h * .72 * self.mm / self.k; c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        self.fill([(p[0] + x * c - y * s, p[1] + x * s + y * c) for x, y in ((-w, -a), (w, -a), (w, a), (-w, a))], (255, 255, 255)); self.text(t, p, h, rot, bold=bold, rgb=rgb)
    def note(self, p, q, t, h=2.5, left=False): self.ln([p, q], 'TEXT', 9); d = .8 * self.mm / self.k; self.text(t, (q[0] - d if left else q[0] + d, q[1]), h, align=TA.MIDDLE_RIGHT if left else TA.MIDDLE_LEFT)
    def dim(self, p, q, dist):
        self.sp.add_aligned_dim(p1=self.M(p), p2=self.M(q), distance=dist * self.mm, dimstyle=self.style, dxfattribs={'layer': 'DIMENSIONS'}).render()
    def level(self, x, y, v, left=False):
        s = 1.2 * self.mm / self.k; d = -1 if left else 1; self.ln([(x, y), (x - s, y + 1.4 * s), (x + s, y + 1.4 * s), (x, y)], 'DIMENSIONS', 13); self.ln([(x, y + 1.4 * s), (x + d * 9 * s, y + 1.4 * s)], 'DIMENSIONS', 13); self.text(lvl(v), (x + d * 5 * s, y + 2.9 * s), 2.3)


def new_doc():
    d = ezdxf.new('R2010', setup=True); d.header['$INSUNITS'] = 5; d.header['$MEASUREMENT'] = 1
    for n, (c, lw) in LAYERS.items(): d.layers.add(n, color=c, lineweight=lw)
    d.layers.get('REBAR').rgb = STEEL; d.layers.get('REBAR_TOP').rgb = TOPS; d.layers.get('TIMBER').rgb = (120, 74, 30); d.layers.get('ROOF').rgb = (150, 60, 36); d.layers.get('VIEWPORTS').off()
    d.styles.add('SITE', font='DejaVuSans.ttf'); d.styles.add('SITE_B', font='DejaVuSans-Bold.ttf')
    for sc in (10, 20, 50, 100):
        h = 2.2 * sc / 10; s = d.dimstyles.add(f'M{sc}')
        for k, v in dict(dimtxsty='SITE', dimtxt=h, dimlfac=1, dimdec=1, dimdsep=44, dimzin=8, dimtsz=h * .35, dimasz=h * .35, dimgap=h * .3, dimexe=h * .4, dimexo=h * .5, dimtad=1, dimtih=0, dimtoh=0, dimclrd=256, dimclre=256, dimclrt=256).items(): s.set_dxf_attrib(k, v)
    return d


class Sheet:
    W, H = 841, 594
    def __init__(self, code, title, sub, name):
        self.d = new_doc(); self.sp = self.d.modelspace(); self.code, self.name = code, name; self.d.layouts.rename('Layout1', code); self.ps = self.d.paperspace(code); self.ps.page_setup(size=(self.W, self.H), margins=(0, 0, 0, 0), units='mm')
        P = self.P = Pen(self.ps, k=1); P.ln([(8, 8), (self.W - 8, 8), (self.W - 8, self.H - 8), (8, self.H - 8)], 'SHEET', 50, True); P.text(f'{code}  {title}', (16, self.H - 22), 6, align=TA.LEFT, bold=True); P.text(sub, (16, self.H - 31), 3, align=TA.LEFT)
        x, y = self.W - 8 - 180, 8
        P.ln([(x, y), (x + 180, y), (x + 180, y + 50), (x, y + 50)], 'SHEET', 35, True)
        for i, (a, b) in enumerate((('Чертеж', f'{code}: {title.split(", М ")[0].capitalize().replace("а-а", "А-А")}'), ('Дата и версия', 'декември 2026, по разпределение v23'), ('Конструктор с ППП (КИИП)', 'име, подпис, печат'), ('Технически контрол (ТК)', 'име, подпис, печат'), ('Обект', 'Едноетажна къща, УПИ 1.43'))):
            if i: P.ln([(x, y + 10 * i), (x + 180, y + 10 * i)], 'SHEET', 13)
            P.text(a, (x + 3, y + 3.6 + 10 * i), 2.6, align=TA.LEFT); P.text(b, (x + 56, y + 3.6 + 10 * i), 2.6, align=TA.LEFT, bold=i != 2 and i != 3)
        P.text('ЗА ПРОВЕРКА. НЕ СЕ СТРОИ БЕЗ ПОДПИС НА КОНСТРУКТОР И ТК', (x, y + 53), 2.7, align=TA.LEFT, bold=True)
    def view(self, x0, y0, w, h, vx, vy, scale):
        """Viewport whose lower left corner shows model point (vx, vy) in metres."""
        v = self.ps.add_viewport(center=(x0 + w / 2, y0 + h / 2), size=(w, h), view_center_point=(vx * 100 + w * scale / 20, vy * 100 + h * scale / 20), view_height=h * scale / 10); v.dxf.layer = 'VIEWPORTS'; v.dxf.status = 1
    def lines(self, x, y, head, rows, h=2.7, step=5):
        if head: self.P.text(head, (x, y), 3.6, align=TA.LEFT, bold=True); y -= 7
        for t in rows: self.P.text(t, (x, y), h, align=TA.LEFT); y -= step
        return y - 4
    def table(self, x, y, widths, rows, h=2.5, step=6, head=True):
        P = self.P; W = sum(widths)
        for r, row in enumerate(rows):
            cx = x
            for w, t in zip(widths, row): P.text(str(t), (cx + 1.5, y - step * (r + 1) + step * .3), h, align=TA.LEFT, bold=head and r == 0); cx += w
            P.ln([(x, y - step * (r + 1)), (x + W, y - step * (r + 1))], 'SHEET', 25 if r == 0 and head else 9)
        cx = x; P.ln([(x, y), (x + W, y)], 'SHEET', 25)
        for w in [0, *widths]: cx += w; P.ln([(cx, y), (cx, y - step * len(rows))], 'SHEET', 13)
        return y - step * len(rows) - 8
    def save(self, out):
        assert not self.d.audit().has_errors
        self.d.saveas(f'{out}/{self.name}.dxf'); be = pm.PyMuPdfBackend(); Frontend(RenderContext(self.d), be, config=config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.COLOR)).draw_layout(self.ps)
        b = be.get_pdf_bytes(layout.Page(self.W, self.H, layout.Units.mm, margins=layout.Margins.all(0)), settings=layout.Settings(fit_page=False, scale=1), render_box=BoundingBox2d([(0, 0), (self.W, self.H)]))
        open(f'{out}/{self.name}.pdf', 'wb').write(b); pymupdf.open('pdf', b)[0].get_pixmap(dpi=130).save(f'{out}/{self.name}.png'); print(self.name)
