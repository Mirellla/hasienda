# Конструктивен проект на къщата

По `plan/house-plan-v23.dxf`. Документите са за проверка: не се строи без подпис на конструктор с ППП и на технически контрол.

| Файл | Съдържание |
|---|---|
| `house-structure-all.pdf` | всичко в един PDF: записка, К1 до К9, КСС |
| `note-house-structure.pdf` | обяснителна записка и изчисления |
| `KSS-house-structure.xlsx`, `.pdf` | количествено-стойностна сметка и спецификация на армировката |
| `K1-foundation-plan` | план на основите, М 1:50 |
| `K2-foundation-details` | детайли на основите, М 1:20 |
| `K3-slab-formwork` | кофражен план на плочата, М 1:50 |
| `K4-slab-bottom-bars`, `K5-slab-top-bars` | долна и горна армировка на плочата, М 1:50 |
| `K6-columns-beams` | колони, пояси, греди и щурцове |
| `K7-roof-plan` | покривна конструкция, М 1:50 |
| `K8-section-roof-details` | разрез А-А и детайли на покрива |
| `K9-bar-schedule` | спецификация на армировката |

Листовете са А1, всеки в DXF, DWG, PDF и PNG.

## Ново изчисление

Геометрията е в `generator/plan.yaml`, а натоварванията, материалите и цените в `generator/config.yaml`.

```bash
/home/user/work/hasienda/house-structure/generator/build.sh
```

Командата прави всичко без DWG и сверява резултата с плана (около 3 минути). DWG файловете се правят с ODA File Converter от DXF файловете.
