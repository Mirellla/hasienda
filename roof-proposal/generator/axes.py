"""Wall axes with bubbles, as in the structural project: digits west to east, letters south to north.

python axes.py PLAN.dxf OUT_NAME    writes a copy of a 1:100 plan with the axes as DXF, PDF and PNG
"""
import math
import sys
from pathlib import Path

import ezdxf
import pymupdf
import yaml
from ezdxf import bbox
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout
from ezdxf.addons.drawing.pymupdf import PyMuPdfBackend
from ezdxf.enums import TextEntityAlignment as TA
from shapely.geometry import LineString, box
from shapely.ops import unary_union

LAYER = dict(color=8, lineweight=9, linetype="CENTER")


def grid(m, axes, base, end, chain, short={}, r=35, h=28):
    """base and end are (x, y): the dimension chain on the south and west side, and where the lines stop, unless short names another stop."""
    texts = [*m.query("TEXT")] + [e for d in m.query("DIMENSION") for e in d.virtual_entities() if e.dxftype() in ("TEXT", "MTEXT")]
    clear = unary_union([box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y).buffer(h * .3) for b in (bbox.extents([t]) for t in texts)])
    draw = lambda pts, **kw: m.add_lwpolyline(pts, dxfattribs={"layer": "AXES", **kw})
    for key, start, stop in (("x", base[1], end[1]), ("y", base[0], end[0])):
        at, flip = list(axes[key].values()), (lambda u, v: (u, v)) if key == "x" else (lambda u, v: (v, u))
        for name, v in axes[key].items():
            near = [w for w in at if 0 < abs(w - v) < 2 * r]
            c = v + sum(math.copysign(r + 4 - abs(w - v) / 2, v - w) for w in near)
            stem = start - 15
            rest = LineString([flip(v, stem), flip(v, short.get(name, stop))]).difference(clear)
            for g in getattr(rest, "geoms", [rest]): draw(list(g.coords))
            draw([flip(v, stem), flip(c, start - 45)], linetype="CONTINUOUS")
            x, y = flip(c, start - 45 - r)
            m.add_circle((x, y), r, dxfattribs={"layer": "AXES", "linetype": "CONTINUOUS", "lineweight": 18})
            m.add_text(name, height=h, dxfattribs={"layer": "AXES", "color": 7, "style": "PLAN"}).set_placement((x, y), align=TA.MIDDLE_CENTER)
        chain(at, start, key == "y")


def main(src, out, w=2970, h=4200):
    cfg = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text())["plans"][23]
    doc = ezdxf.readfile(src)
    m = doc.modelspace()
    doc.layers.add("AXES", **LAYER)
    for e in m.query(f'*[layer=="{cfg["plan_drop"]}"]'): m.delete_entity(e)

    def chain(at, base, vertical):
        for p in zip(at, at[1:]):
            p1, p2 = (((base + 30, v) if vertical else (v, base + 30)) for v in p)
            m.add_linear_dim(base=(base, base), p1=p1, p2=p2, angle=90 if vertical else 0, dimstyle="PLAN", override={"dimdec": 1, "dimrnd": .5, "dimdsep": 44}, dxfattribs={"layer": "DIMENSIONS_OUTSIDE"}).render()
    more = cfg["plan_only_axes"]
    x = cfg["axes"]["x"] | {k: at for k, (at, _) in more.items()}
    grid(m, cfg["axes"] | {"x": dict(sorted(x.items(), key=lambda a: a[1]))}, **cfg["plan_axes"], chain=chain, short={k: stop for k, (_, stop) in more.items()})
    assert not doc.audit().has_errors
    b = bbox.extents(m)
    x, y = (b.extmin.x + b.extmax.x - w) / 2, (b.extmin.y + b.extmax.y - h) / 2
    doc.set_modelspace_vport(height=h + 100, center=(x + w / 2, y + h / 2))
    doc.saveas(f"{out}.dxf")
    be = PyMuPdfBackend()
    look = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.COLOR)
    Frontend(RenderContext(doc), be, config=look).draw_layout(m, filter_func=lambda e: e.dxf.layer != "Defpoints")
    side, top = (w - b.size.x) / 20, (h - b.size.y) / 20
    assert min(side, top) > 5, "the plan does not fit A3"
    page = layout.Page(w / 10, h / 10, layout.Units.mm, margins=layout.Margins(top=top, right=side, bottom=top, left=side))
    pdf = be.get_pdf_bytes(page, settings=layout.Settings(fit_page=False, scale=.1))
    Path(f"{out}.pdf").write_bytes(pdf)
    pymupdf.open(stream=pdf)[0].get_pixmap(dpi=170).save(f"{out}.png")


if __name__ == "__main__":
    main(*sys.argv[1:3])
