# Слот Beeswarm

Откройте `hive_slot.bbmodel` в Blockbench. Все 43 PNG встроены в файл;
в формате Bedrock выбор текстуры в панели меняет внешний вид общей модели.

`hive_slot.geo.json` — экспорт той же геометрии нативным кодеком Blockbench.
`basic_hive_slot.source.json` — исходная Java-модель для сравнения.
`source-*.png` и `converted-*.png` показывают исходник и результат в трёх ракурсах.
`blockbench-validation.json` содержит количество кубов, UV и размеры текстур.

Геометрия обычного слота сохранена: 9 кубов, 2 группы. Gifted-варианты исходного
пака добавляют геометрию звезды, используя те же PNG. В проекте одна выбранная
основа; звезда не имитируется текстурой.

Пересборка `.model` и отдельных PNG из корня репозитория:

```powershell
py -3 tools/package_hive_slot.py
```

Соответствие PNG номерам `texture_1`–`texture_43` находится в
`storage/beeswarm/hive_slot/catalog.json`. Основная текстура — `basic_icon.png`.
