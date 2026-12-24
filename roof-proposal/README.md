# Предложения за покрив

Избрана е формата на `corners-50/`, с дървена стреха 60 см. Окончателните чертежи по план v23 са в `../roof/`.

Покрив с керемиди и наклон 33 % върху план v18, в пет варианта:

| Папка | Стреха | Било | Улами | Най-високо |
|---|---|---|---|---|
| тази папка | 60 см, при прибраните стени 33–43 см по-високо | 5,30 м | няма | +6,80 |
| `straight-50/` | права козирка 50 см на едно ниво, при прибраните стени 150–180 см | 5,30 м | няма | +6,77 |
| `corners-50/` | козирка 50 см на едно ниво по всички чупки | 9,30 м, 4 била | 27,1 м | +6,44 |
| `gable-50/` | права козирка 50 см, при прибраните стени 150–180 см, и фронтон над верандата | 9,30 м, 2 била | 11,6 м, 2 улами | +6,77 |
| `valley-50/` | козирка 50 см на едно ниво, при две чупки 150 см | 5,30 м, 2 била | 7,7 м, 1 улама | +6,77 |

Файловете във всяка папка:

| Файл | Съдържание |
|---|---|
| `roof-proposal.pdf` | Целият комплект, А3: изгледи и сравнение, план на покрива, фасади |
| `roof-plan.dwg/.dxf/.png` | План на покрива, М 1:100 |
| `roof-facades.dwg/.dxf/.png` | Четирите фасади, М 1:100 |
| `roof-view.png` | Изгледи и сравнение на три форми |

- Стрехата е на +3,80. Само при варианта с 60 см скатът на прибраните стени спира пред стената и стрехата там е на +4,13 (изток, запад) и +4,23 (север).
- Керемидата трябва да е за наклон под 18,3°. В каталога на Wienerberger Tondach от 2019 г. Болеро, Туист и Танго Плюс са от 15° с обшивка. Бибер (23°), Фигаро и Констант Еко (20°) не стават.
- Чертежът е идеен. Конструкцията и снегът се оразмеряват от инженер конструктор.

Варианти, размери, височини и цветове се сменят в `generator/config.yaml`. После:

```bash
cd /home/user/work/hasienda/roof-proposal
export PYTHONDONTWRITEBYTECODE=1
uv run --with ezdxf --with shapely --with pyyaml --with pymupdf --with pillow --with numpy python generator/drawings.py cut-60 .
uv run --with ezdxf --with shapely --with pyyaml --with pymupdf --with pillow --with numpy python generator/drawings.py straight-50 straight-50
uv run --with ezdxf --with shapely --with pyyaml --with pymupdf --with pillow --with numpy python generator/drawings.py corners-50 corners-50
uv run --with ezdxf --with shapely --with pyyaml --with pymupdf --with pillow --with numpy python generator/drawings.py gable-50 gable-50
uv run --with ezdxf --with shapely --with pyyaml --with pymupdf --with pillow --with numpy python generator/drawings.py valley-50 valley-50
```

Осите са в `plans: 23: axes` на `generator/config.yaml`, а 1а (гараж) и 9 (веранда), които са само в разпределението, са в `plan_only_axes`. Разпределението с оси се прави така:

```bash
cd /home/user/work/hasienda/roof-proposal
PYTHONDONTWRITEBYTECODE=1 uv run --with ezdxf --with shapely --with pyyaml --with pymupdf --with pillow python generator/axes.py ../plan/house-plan-v23.dxf ../plan/house-plan-v23-axes
```

`python generator/roof.py` печата дължини, площи и височини. Командите не обновяват `.dwg`. Той се прави от `.dxf` с ODA File Converter.
