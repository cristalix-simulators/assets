# Simulator Assets

Общий репозиторий ресурс-паков и файлов storage. Каждый режим получает `shared`
и свой слой: `alien`, `new-year` или `beeswarm`.

## Структура

- `resourcepacks/shared/` — общие UI-текстуры, звуки и символы из коры.
- `resourcepacks/alien/` — Alien Simulator, его модели и правила предметов.
- `resourcepacks/new-year/` — весь ресурс-пак New Year's Eve из `nye-dev`.
- `resourcepacks/beeswarm/` — 30 инструментов, модель слота с вариантами текстур и анимированная пчела.
- `resourcepacks/<simulator>/pack_config.json` — настройки конкретного режима.
- `storage/` — файлы для загрузки по URL; `storage/new-year/` сохранён целиком.

Файлы режима перекрывают одноимённые файлы `shared`. `sounds.json` объединяется
по ключам. Правила предметов Alien находятся в его собственном конфиге.
Текстуры НГ-сима, отличающиеся от общих, остаются в `new-year` и имеют приоритет.
Нормализация альфа-канала питомцев включена только для Alien; модели НГ-сима
сохраняют исходные байты.

## Сборка

Python 3.11+; для сборки Alien нужен Pillow.

```powershell
py -3 -m pip install Pillow
py -3 builder.py --list
py -3 builder.py --output-dir "build/resourcepack/{pack}"
py -3 builder.py beeswarm --output-dir build/resourcepack/beeswarm
```

Без указания режима собираются все три пака. Локальный путь по умолчанию задан
в `rp_config.json`. `{pack}` подставляет имя каталога режима.

## Публикация

CI собирает паки командой:

```bash
python builder.py --output-dir "build/resourcepack/{pack}" --output-name "$CI_COMMIT_SHA"
```

Путь SFTP: `${DEPLOY_PATH}/${CI_COMMIT_BRANCH}/rp/<simulator>/<commit>.zip`.
Для ветки `dev` публичный адрес имеет вид:

```text
https://storage.c7x.dev/matswuuu/simulators/dev/rp/alien/<commit>.zip
https://storage.c7x.dev/matswuuu/simulators/dev/rp/new-year/<commit>.zip
https://storage.c7x.dev/matswuuu/simulators/dev/rp/beeswarm/<commit>.zip
```

`<commit>` — полный SHA коммита с успешной сборкой. Это имя версии, а не SHA-1
содержимого ZIP; контрольная сумма архива отдельно выводится сборщиком.

Storage публикуется в `${DEPLOY_PATH}/${CI_COMMIT_BRANCH}/` с сохранением
внутренних путей. Например, `storage/new-year/sounds/nye/ui_click.ogg` доступен
по адресу `.../dev/new-year/sounds/nye/ui_click.ogg`. Обновление только storage
не создаёт новую версию ресурс-пака. Перед использованием НГ-сима из общего
`dev` задайте потребителю новый путь `rp/new-year/` и базовый адрес storage `dev/`.

## Артефакты НГ-сима

40 моделей: по 10 кубков, корон, цветов и часов. Модели находятся в
`resourcepacks/new-year/assets/minecraft/bedrock/artifacts/`, иконки предметов —
в `mcpatcher/cit/artifacts/` того же слоя. Базовый предмет — `CLAY_BALL`,
NBT — `nye=artifact_<id>`, например `artifact_02_amber_goblet`.

Путь модели: `minecraft:bedrock/artifacts/<id>.model`; анимация — `idle`.
Текстуры моделей встроены в `.model`, иконки 64×64 включены в ресурс-пак.

## Beeswarm

Инструменты используют NBT `sim_tool=tool_01`–`tool_30`.
Базовый предмет — `IRON_SHOVEL`; для `tool_04`, `tool_16` и `tool_22` — `SHEARS`.
Правила инструментов находятся в `resourcepacks/beeswarm/pack_config.json`.

Готовая модель: `minecraft:bedrock/beeswarm/hive_slot.model`.
В модели находятся 43 исходные текстуры 128×128, новые `texture_44` (windy) и `texture_45` (electro)
и дополнительная `texture_empty` —
сота без пчелы. Для пустого варианта укажите `texturePath: texture_empty`.
Отдельные PNG лежат в `storage/beeswarm/hive_slot/`; чистая сота — `empty.png`.

Метки способностей: `minecraft:bedrock/beeswarm/mark.model` — табличка на столбе,
перенесённая из старых Java-моделей `pollen-mark-model.json` и `honey-mark-model.json`.
Текстуры: `pollen-mark` (по умолчанию, также `texture`) и `honey-mark`.
Каталог с номерами текстур: `storage/beeswarm/hive_slot/catalog.json`.

Скины медвежьего воплощения (способность `bear-morph`): `storage/beeswarm/skin/bear/` —
`black-bear`, `brown-bear`, `panda-bear`, `polar-bear`, `science-bear`, 64×64.
Перенесены из старого режима (`entity/bear/<name>bear.png` в storage `v2.0.2`),
байт в байт совпадают со скинами NPC-медведей. Игрок носит скин, пока длится эффект.

Слот пропорционально уменьшен и отцентрирован в пределах одного блока:
габариты с учётом поворотов деталей — 0,999 × 0,928 × 0,893 блока при масштабе 1.
Исходные gifted-слоты используют те же текстуры, но другую геометрию звезды;
здесь выбрана одна обычная основа по заданию.

Пчела: `minecraft:bedrock/beeswarm/bee.model`, для загрузчика `bedrockModel2`.
Основа — [Minecraft Bee](https://sketchfab.com/3d-models/minecraft-bee-c9937e06e98c463c9a645b299b24cd2f)
автора Marina Vildanova (kittenpuff), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Из предоставленного `minecraft_bee.glb` перенесена пчела с цельным кубическим
телом, короткими лапками и ступенчатыми крыльями. Цветок из сцены исключён.
В модели 34 куба и 19 костей: 30 исходных деталей и 4 дополнительных для мёда
и пыльцы. Исходное жало сохранено.

Внутри 45 сменных текстур 512×512: исходная `texture.png`, 42 скина пчёл
с лицами из ресурс-пака AnolXD, перенесёнными на новую развёртку,
и новые `texture_44` — windy, `texture_45` — electro. Исходный
материал GLB запечён на грани; тело, лапки и основания крыльев перекрашены
под каждый тип пчелы. PNG и соответствие типов
ключам текстур лежат в `storage/beeswarm/bee/`, в том числе `catalog.json`.

Выбор текстуры: `texture` — исходная; `texture_1` — basic, `texture_2` — baby,
`texture_24` — gummy, `texture_41` — tabby, `texture_43` — vicious.
Номера совпадают с каталогом слотов; номер 18 относится к пустому слоту и пропущен.
Имя без `.png` передаётся в `ModelDisplay.texturePath`, `bedrockTexture` или
`WorldBedrockModel.setTexture(...)`. В исходнике Blockbench все 43 PNG встроены;
выбор текстуры в панели меняет внешний вид всей модели.

| Анимация | Длительность | Повтор | Действие |
|---|---|---|---|
| `fly` | 2 с | да | Полёт, взмахи крыльев и покачивание |
| `gather` | 2 с | да | Наклон мордочкой вниз на 45°, небольшие повороты вправо-влево и возврат |
| `convert` | 0,8 с | нет | Два быстрых оборота вокруг вертикальной оси на месте |
| `attack` | 1 с | нет | Разворот хвостом вперёд, выпад жалом и возврат |
| `idle` | 2 с | да | Копия `fly` для загрузчиков с анимацией по умолчанию |

Геометрия и внешний вид сверены с GLB; ориентация и масштаб приведены к модели
питомца, UV перенесены выборкой ближайшего пикселя. Смена всех 43 скинов и
анимации проверены после повторного открытия `.model` и исходника в Blockbench
5.2.1. Крылья восстановлены кубами по исходному ступенчатому контуру.
Запуск действий из игровой логики и проверка в клиенте выполняются отдельно.

Обновлённые исходники Blockbench, GIF анимаций, сравнение размеров слота и отчёты
хранятся локально в `designs/beeswarm-bee-actions-2026-11-05/` (каталог не публикуется
в Git). Геометрия пчелы, текстуры и анимации
`fly`, `idle`, `attack` сохранены; новые `convert` и `gather` скрывают мёд и пыльцу.

### Токены BeeSwarm

Одна общая модель: `minecraft:bedrock/beeswarm/token.model`.
Внутри 54 текстуры токенов из `resource-pack-5.0.0-1.zip`, новые `tornado`, `electro-field`,
`lightning-strike` и `blue-pulse` (синий вариант `red-pulse`), а также исходный шаблон
и резервный дубль. Геометрия всех исходных токенов одинакова: 17 кубов; PNG 32×32
и анимации перенесены без изменений.

Текстура выбирается по имени без `.png`: `red-boost`, `blue-boost`, `haste`,
`token-link` и так далее. По умолчанию используется `red-boost` (также `texture`).
Полный каталог и PNG — в `storage/beeswarm/token/`.
Анимации: `idle` — 5 секунд, зациклена; `collect` — 1,5 секунды, однократно.

### Иконки баффов способностей

Плоские иконки 32×32 для HUD баффов: `resourcepacks/beeswarm/assets/simulator/textures/buff/ability/`,
перенесены из старого `textures/effect/ability/` (без `template.png`). Подкаталоги `bean`,
`easter`, `morph` и `vicious` сохранены. Добавлены `tornado`, `electro-field`,
`lightning-strike` и `blue-pulse` — те же PNG, что и в токенах.
В конфиге способности указываются в
`buffTextureDisplay.path`, например `simulator:textures/buff/ability/focus.png`.

Иконки разделов инвентаря 32×32: `simulator:textures/menu/menu_bee.png` (пчелиные
предметы: угощения, royal jelly, яйца) и `simulator:textures/menu/menu_equipment.png`
(инструменты, одежда, спринклер).

Исходник Blockbench, превью и проверки хранятся локально в
`designs/beeswarm-tokens-2026-11-05/` (каталог не публикуется в Git).
Переключение текстур и анимации проверены
в Blockbench 5.2.1; проверка в клиенте выполняется отдельно.
