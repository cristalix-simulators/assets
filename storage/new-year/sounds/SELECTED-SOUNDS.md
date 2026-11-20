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
