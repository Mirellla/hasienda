#!/usr/bin/env bash
# Чертежи, записка, общ PDF и проверки в папката над тази.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
py() { uv run -q --with ezdxf --with shapely --with pymupdf --with numpy --with scipy --with pyyaml --with matplotlib python "$@"; }
py sheets.py ..
py note.py ../note-house-frame.pdf
py - <<'E'
import pymupdf
from pathlib import Path
d = pymupdf.open(); o = Path('..'); num = lambda p: (int(p.name[2:].split('-')[0].rstrip('a')), p.name)
for f in [o / 'note-house-frame.pdf', *sorted(o.glob('KR*.pdf'), key=num)]: d.insert_pdf(pymupdf.open(f))
d.save(o / 'house-frame-all.pdf', garbage=4, deflate=True); print('общ PDF', len(d), 'стр.')
E
py check.py ../../plan/house-plan-v23.dxf ..
