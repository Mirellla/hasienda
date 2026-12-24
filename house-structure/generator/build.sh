#!/usr/bin/env bash
# Чертежи, записка, КСС и проверки в папката над тази.
set -euo pipefail
cd "$(dirname "$0")"
py() { uv run -q --with ezdxf --with shapely --with pymupdf --with numpy --with scipy --with pyyaml --with openpyxl --with matplotlib python "$@"; }
py sheets.py ..
py boq.py ../KSS-house-structure.xlsx
py report.py ../note-house-structure.pdf
py - <<'P'
import glob, pymupdf
d = pymupdf.open()
for f in ['../note-house-structure.pdf', *sorted(glob.glob('../K[1-9]-*.pdf')), '../KSS-house-structure.pdf']: d.insert_pdf(pymupdf.open(f))
d.save('../house-structure-all.pdf', garbage=4, deflate=True)
P
py check.py ../../plan/house-plan-v23.dxf ..
