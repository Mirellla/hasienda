# План на обзавеждане

`house-plan-v23-furnished.pdf` е за печат (А3, М 1:100), `.dwg` и `.dxf` са за архитект, `.png` е за преглед.

Прегенериране и проверка:

```bash
cd /home/user/work/hasienda
uv run --with ezdxf --with shapely --with pymupdf --with pillow --with pyyaml python furnished-plan/generator/furnish.py plan/house-plan-v23.dxf furnished-plan
```

- Мебели, места за мерене и надписи: `generator/layout.yaml`, в сантиметри от югозападния ъгъл на гаража.
- `ERRORS 0` значи, че никоя мебел не стои в стена или във врата и че пред прозорците има само подвижни мебели и шкафовете с `under_window: true`.
- Под `not reached by the passage` излизат мебелите, до които няма проход от 80 см.
- За нов план сменете пътя до `.dxf`. Стая с друга площ се отчита като грешка, докато не се поправи в `layout.yaml`.
- Командата не обновява `.dwg`. Той се прави от `.dxf` с ODA File Converter.
