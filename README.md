# Simulator Assets

Общий репозиторий ресурс-паков и файлов storage. Каждый режим получает `shared`
и свой слой: `alien`, `new-year` или `beeswarm`.

## Структура

- `resourcepacks/shared/` — общие UI-текстуры, звуки и символы из коры.
- `resourcepacks/alien/` — Alien Simulator, его модели и правила предметов.
- `resourcepacks/new-year/` — весь ресурс-пак New Year's Eve из `nye-dev`.
- `resourcepacks/beeswarm/` — 30 инструментов и общая модель слота с вариантами текстур.
- `resourcepacks/<simulator>/pack_config.json` — настройки конкретного режима.
- `storage/` — файлы для загрузки по URL; `storage/new-year/` сохранён целиком.
- `model_sources/beeswarm/hive_slot/` — редактируемый `.bbmodel`, экспорт геометрии и превью.
- `tools/beeswarm_tools.json` — порядок 30 инструментов и их исходники.
- `дизайн/New Year's Eve/` — перенесённое ТЗ НГ-сима.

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
Каталог и лицензии сохранены рядом с исходниками.

Слот: [hive_slot.bbmodel](model_sources/beeswarm/hive_slot/hive_slot.bbmodel).
В одном проекте Blockbench находятся 43 встроенные текстуры 128×128.
Для смены внешнего вида выберите нужную текстуру в списке.
Готовая модель: `minecraft:bedrock/beeswarm/hive_slot.model`.
Каталог с номерами текстур: `storage/beeswarm/hive_slot/catalog.json`.
Исходные gifted-слоты используют те же текстуры, но другую геометрию звезды;
здесь выбрана одна обычная основа по заданию.

```powershell
py -3 tools/import_beeswarm_tools.py "C:/path/to/source-archives"
py -3 tools/package_hive_slot.py
```

Первый скрипт проверяет SHA-512 архивов инструментов. Второй собирает модель
слота и отдельные PNG из встроенных текстур `.bbmodel` и нативного Bedrock-экспорта.

Документация НГ-сима: [docs/new-year/README.md](docs/new-year/README.md).
