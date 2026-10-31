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

## Beeswarm

Инструменты используют NBT `sim_tool=tool_01`–`tool_30`.
Базовый предмет — `IRON_SHOVEL`; для `tool_04`, `tool_16` и `tool_22` — `SHEARS`.
Правила инструментов находятся в `resourcepacks/beeswarm/pack_config.json`.

Готовая модель: `minecraft:bedrock/beeswarm/hive_slot.model`.
В модели находятся 43 текстуры 128×128; отдельные PNG лежат в `storage/beeswarm/hive_slot/`.
Каталог с номерами текстур: `storage/beeswarm/hive_slot/catalog.json`.
Исходные gifted-слоты используют те же текстуры, но другую геометрию звезды;
здесь выбрана одна обычная основа по заданию.

Пчела: `minecraft:bedrock/beeswarm/bee.model`, для загрузчика `bedrockModel2`.
Полная модель с собственной текстурой 128×128, 40 кубами и 26 костями.
Текстура внутри архива называется `texture.png` (`texture` при выборе текстуры).

| Анимация | Длительность | Повтор | Действие |
|---|---|---|---|
| `fly` | 2 с | да | Полёт, взмахи четырёх крыльев и покачивание |
| `gather` | 2 с | да | Наклон к цветку, работа передних лапок, пыльца на задних |
| `convert` | 2,4 с | да | Переработка пыльцы с появлением и падением капли мёда |
| `attack` | 1 с | нет | Подготовка, выпад жалом вперёд и возврат |
| `idle` | 2 с | да | Копия `fly` для загрузчиков с анимацией по умолчанию |

Анимации, UV и исходник Blockbench проверены в Blockbench 5.2.1.
Запуск действий из игровой логики и проверка в клиенте выполняются отдельно.
