#!/usr/bin/env bash
# Чертежи, записка и проверки в папката над тази.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
py() { uv run -q --with ezdxf --with shapely --with pyyaml --with scipy --with numpy --with pymupdf --with pillow python "$@"; }
py check.py
py drawings.py ..
py note.py ../note-energy-efficiency.pdf
py - <<'E'
import pymupdf
d = pymupdf.open()
for f in ('note-energy-efficiency', 'E1-heated-boundary', 'E2-elements-junctions'): d.insert_pdf(pymupdf.open(f'../{f}.pdf'))
d.save('../energy-efficiency-all.pdf', garbage=4, deflate=True)
E
