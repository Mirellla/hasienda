#!/usr/bin/env bash
# Проверки, чертежи и записка в папката над тази.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
py() { uv run -q --with ezdxf --with shapely --with pyyaml --with scipy --with numpy --with pymupdf --with pillow python "$@"; }
py checks.py
py sheets.py ..
py report.py ../note-heating.pdf
py - <<'E'
import pymupdf
d = pymupdf.open()
for f in ('note-heating', 'O1-radiators-pipes', 'O2-scheme', 'O3-boiler-room'): d.insert_pdf(pymupdf.open(f'../{f}.pdf'))
d.save('../heating-all.pdf', garbage=4, deflate=True)
E
