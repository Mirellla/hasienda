# Конструктивен проект на оградата

`fence-project.pdf` е целият комплект: записка с изчисления, чертежи К1, К2 и К3, КСС. `KSS.xlsx` е сметката с формули; сините клетки са единичните цени. Чертежите са и в `.dwg` и `.dxf`.

Проектът не е подписан. Преди подаване в общината го проверява и подписва инженер конструктор (ППП, КИИП).

Населено място, почва, размери и цени се сменят в `generator/config.yaml`. После:

```bash
cd /home/user/work/hasienda/резултати/fence-project
export LD_LIBRARY_PATH=$HOME/.imba/browser-libs PYTHONDONTWRITEBYTECODE=1
uv run --with pyyaml --with ezdxf --with shapely --with pymupdf --with pillow python generator/drawings.py .
uv run --with pyyaml --with pymupdf --with xlsxwriter python generator/documents.py .
```

`documents.py` спира, ако някоя опора не минава проверките. `python generator/model.py` показва запасите по типове.

Командите не обновяват `.dwg`. Той се прави от `.dxf` с ODA File Converter.
