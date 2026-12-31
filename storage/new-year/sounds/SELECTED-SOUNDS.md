# Выбранные звуки New Year

Файлы для загрузки через `${newYear.sounds.baseUrl}<имя>.ogg`. Регистрация в sounds.json сама по себе не подключает обработчики игровых событий.

| Файл | Действие | Выбор на сайте |
|---|---|---|
| `nye/npc_click.ogg` | Нажатие на NPC | Клики · 003 |
| `nye/notification.ogg` | Уведомление (первый Notify в подборке) | Notify |
| `nye/interface_button_click.ogg` | Нажатие кнопки интерфейса | Pop |
| `nye/santa_gift_fall.ogg` | Падение подарка Санты | Воздушный бросок |
| `nye/santa_flight.ogg` | Полёт Санты | Бубенцы из storage |
| `nye/gift_roll_reward.ogg` | Выпадение подарка из ролла | Стекло · 004 |
| `nye/gift_roll_spin.ogg` | Кручение ролла подарка | 1. Только кручение |
| `nye/gift_confetti_burst.ogg` | Хлопушка подарка / окончание ивента с мешком | БАМ — пушка с конфетти |

## Источники и лицензии

- `npc_click`, `gift_roll_reward`: Kenney Interface Sounds, CC0 — https://kenney.nl/assets/interface-sounds
- `gift_roll_spin`: монтаж повторов Kenney tick_001 с замедлением; пример длительности, синхронизацию с роллом задаёт код
- `notification`, `interface_button_click`: Soft UI SFX Free, heyheytheree, CC BY 4.0. Использованы неизменённые OGG-превью. Атрибуцию сохранить при публикации
- `santa_gift_fall`: DJT4NN3R, CC0 — https://freesound.org/people/DJT4NN3R/sounds/449996/
- `santa_flight`: точная копия существующего `nye/bells.ogg`
- `gift_confetti_burst`: SFXMint, CC0, AI-generated — https://sfxmint.com/sounds/party-popper-01. Конвертация MP3 → OGG

Точные ссылки на выбранные Soft UI файлы и SHA-256 всех файлов: `selected-sounds.json`.

Первый Notify выбран по порядку карточек на сайте. Старые ui_click.ogg и bells.ogg сохранены.
- Notify: https://freesound.org/people/heyheytheree/sounds/871924/
- Pop: https://freesound.org/people/heyheytheree/sounds/871926/

## Ивенты (issue «звуки»), круг 1

| Файл | Действие | Выбор на сайте |
|---|---|---|
| `nye/event_player_eliminated.ogg` | Игрок выбыл из ивента | Выбывший игрок · Аркадный game over |
| `nye/snowball_hit.ogg` | Попадание по игроку снежком | Попадание снежком · Снег об бетон |
| `nye/race_ring_pass.ogg` | Пролёт через кольцо в гонке | Пролёт в кольцо · Искры |
| `nye/race_nitro.ogg` | Нитро: 100 мс, играть каждый тик, пока зажато | Нитро (тик) · Реактивное пламя — 100 мс |
| `nye/gift_drop_success.ogg` | Удачный сброс подарка | Сброс подарка: удачно · Подтверждение |
| `nye/gift_drop_fail.ogg` | Неудачный сброс подарка | Сброс подарка: неудачно · Глухой удар о землю |
| `nye/artifact_obtain.ogg` | Получение артефакта | Получение артефакта · Открытие сокровища |

Источники (все CC0):

- `event_player_eliminated`: Freesound · Mountain_Man · CC0 · превью — https://freesound.org/people/Mountain_Man/sounds/382310/
- `snowball_hit`: Freesound · Julien_Matthey · CC0 · превью — https://freesound.org/people/Julien_Matthey/sounds/167080/
- `race_ring_pass`: Freesound · Qvantor · CC0 · превью — https://freesound.org/people/Qvantor/sounds/880771/
- `race_nitro`: Kenney sci-fi-sounds · CC0 · thrusterFire_000 · вырезано 100 мс — https://kenney.nl/assets/sci-fi-sounds
- `gift_drop_success`: Kenney interface-sounds · CC0 · confirmation_002 — https://kenney.nl/assets/interface-sounds
- `gift_drop_fail`: Kenney impact-sounds · CC0 · impactSoft_heavy_002 — https://kenney.nl/assets/impact-sounds
- `artifact_obtain`: Freesound · Qvantor · CC0 · превью — https://freesound.org/people/Qvantor/sounds/878615/

## Ивенты (issue «звуки»), круг 1

| Файл | Действие | Выбор на сайте |
|---|---|---|
| `nye/abuse_roll_money_x3.ogg` | Рулетка абузов: выпал x3 монеты | Рулетка: x3 монеты · Джекпот · 2.5 с |
| `nye/abuse_roll_production_x2.ogg` | Рулетка абузов: выпал x2 производство | Рулетка: x2 производство · Игровой пауэрап · 1.1 с |
| `nye/abuse_roll_sleigh_race.ogg` | Рулетка абузов: выпала Гонка на санях | Рулетка: Гонка на санях · Удар бубенцов · 0.9 с |
| `nye/event_join.ogg` | Запись на ивент | Запись на ивент · Магическое сияние · 1.5 с |
| `nye/event_end.ogg` | Окончание ивента | Окончание ивента · Фанфары трубы · 4.0 с |
| `nye/zone_shrink.ogg` | Сужение зоны | Сужение зоны · Туманный горн · 3.0 с |

Источники (все CC0):

- `abuse_roll_money_x3`: Freesound · Qvantor · CC0 · превью · обрезано 2.9 → 2.5 с — https://freesound.org/people/Qvantor/sounds/878618/
- `abuse_roll_production_x2`: Freesound · Jofae · CC0 · превью — https://freesound.org/people/Jofae/sounds/368651/
- `abuse_roll_sleigh_race`: Freesound · Selector · CC0 · превью — https://freesound.org/people/Selector/sounds/369506/
- `event_join`: Freesound · newagesoup · CC0 · превью · обрезано 3.9 → 1.5 с — https://freesound.org/people/newagesoup/sounds/351408/
- `event_end`: Freesound · FunWithSound · CC0 · превью · обрезано 4.4 → 4.0 с — https://freesound.org/people/FunWithSound/sounds/456966/
- `zone_shrink`: Freesound · tec_studio · CC0 · превью · обрезано 8.0 → 3.0 с — https://freesound.org/people/tec_studio/sounds/99630/

## Ивенты (issue «звуки»), круг 3

| Файл | Действие | Выбор на сайте |
|---|---|---|
| `nye/event_leave.ogg` | Отписка от ивента | Отписка от ивента · Магия исчезает · 1.5 с |
| `nye/abuse_roll_snow_sumo.ogg` | Рулетка абузов: выпало Снежное сумо | Рулетка: Снежное сумо · Гонг · 2.5 с |
| `nye/abuse_roll_frost_hydra.ogg` | Рулетка абузов: выпала Ледяная гидра | Рулетка: Ледяная гидра · Ледяное заклинание — заморозка · 2.3 с |
| `nye/event_player_killed.ogg` | Убийство игрока | Убийство игрока · Гонг-сигнал · 1.5 с |
| `nye/snowball_hit.ogg` (событие `nye.boss_hit`) | Попадание по боссу | A — как снежок по игроку · 0.85 с |

Источники (все CC0):

- `event_leave`: Freesound · Tetoszka · CC0 · превью · обрезано 2.2 → 1.5 с — https://freesound.org/people/Tetoszka/sounds/538013/
- `abuse_roll_snow_sumo`: Freesound · BOSS%20MUSIC · CC0 · превью · обрезано 5.9 → 2.5 с — https://freesound.org/people/BOSS%20MUSIC/sounds/121800/
- `abuse_roll_frost_hydra`: Freesound · Qvantor · CC0 · превью — https://freesound.org/people/Qvantor/sounds/880760/
- `event_player_killed`: Freesound · Mateusz_Chenc · CC0 · превью · обрезано 32.7 → 1.5 с — https://freesound.org/people/Mateusz_Chenc/sounds/520998/
