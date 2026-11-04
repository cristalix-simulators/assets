# Иконки переработки New Year's Eve

Пять статичных PNG-рендеров исходных цветов и существующий спрайт брёвен.
Фон прозрачный, PNG RGBA. Основной размер — 128×128, отдельные рендеры
64×64 лежат в `64/`. `preview.png` показывает набор и уменьшение до 32×32.
Цветы отрисованы из геометрии и встроенных текстур `.model` в начальной
позе `idle`; исходные модели не изменены. Иконка древесины взята из
`resourcepacks/new-year/assets/minecraft/mcpatcher/cit/resources/wood.png`.

Основные файлы продублированы для двух способов подключения:

- Ресурс-пак: `resourcepacks/new-year/assets/simulator/textures/recycler/`.
- Storage: `storage/new-year/recycler/`.

| Ресурс | Путь текстуры в ресурс-паке |
|---|---|
| Снежный первоцвет | `simulator:textures/recycler/snow-primrose.png` |
| Морозный огнецвет | `simulator:textures/recycler/frost-fireflower.png` |
| Ледяная орхидея | `simulator:textures/recycler/ice-orchid.png` |
| Цветок северного сияния | `simulator:textures/recycler/aurora-bloom.png` |
| Звезда зимнего солнцестояния | `simulator:textures/recycler/winter-solstice-star.png` |
| Древесина | `simulator:textures/recycler/wood.png` |

Для прямой загрузки соответствующий адрес:
`${simulator.storage}/new-year/recycler/<имя>.png` после публикации ассетов.

В проверенном локальном клиенте `RecyclerBar.rebuildStocks()` получает
`item.getDisplay()`: сервер передаёт модель цветка или предмет древесины.
Для плоского отображения следует выбирать эти PNG по `item.getName()`
и выводить их как текстуры. Одного добавления PNG в ресурс-пак недостаточно.

`manifest.json` содержит источники, SHA-256, ракурсы и границы силуэтов.
Повторная выпечка: `py -3 designs/recycler-icons-2026-11-04/bake_icons.py`.
Для неё нужны Pillow, numpy и установленный локальный скилл
`cristalix-minecraft-modeler` с модулем чтения геометрии `preview.py`.
Клиентская проверка на сервере не выполнялась.
