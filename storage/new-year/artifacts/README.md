# Артефакты НГ-сима

40 артефактов: по 10 кубков, корон, цветов и часов. Геометрия — редакция 03,
модельные текстуры — редакция 02. Все ID, названия, пути и SHA-256 перечислены
в [catalog.json](catalog.json).

## Подключение

- Модель: `minecraft:bedrock/artifacts/<id>.model`.
- Текстура внутри модели: `texture`; анимация: `idle`, цикл 4 секунды.
- Иконка предмета: `CLAY_BALL`, строковый NBT `nye=artifact_<id>`.
- PNG иконки в паке: `minecraft:mcpatcher/cit/artifacts/artifact_<id>.png`.

Например, янтарный кубок:

```text
minecraft:bedrock/artifacts/02_amber_goblet.model
CLAY_BALL + nye=artifact_02_amber_goblet
```

Иконки используют существующий механизм CIT сборщика; отдельные записи
в `pack_config.json` им не нужны. Модели предназначены для самостоятельного
показа, например через `WorldBedrockModel` / `UIBedrockModel` или `bedrockModel`.
Для `bedrockModel2` и показа 3D-предмета в руке требуется отдельная настройка
загрузчика и преобразований; в этом наборе она не задана.

## Файлы storage

- `icons/64/<id>.png` — иконка 64×64 с прозрачностью.
- `icons/128/<id>.png` — та же иконка 128×128.
- `textures/<id>.png` — модельный UV-атлас 512×512, совпадающий с PNG внутри `.model`.

Базовый адрес ветки `dev`:

```text
https://storage.c7x.dev/matswuuu/simulators/dev/new-year/artifacts/
```

Пример иконки:
`https://storage.c7x.dev/matswuuu/simulators/dev/new-year/artifacts/icons/64/02_amber_goblet.png`.

Каталог содержит только сведения об ассетах. Редкости, эффекты, выдача и выпадение
из деревьев или цветов задаются игровой логикой отдельно. Геометрия, UV и анимации
проверены в Blockbench и офлайн-превью; проверка в клиенте Cristalix ещё не выполнена.
