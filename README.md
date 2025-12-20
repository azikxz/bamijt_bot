# 【 giga_RW_helper 】

---

## Общая информация:

1. Репозиторий содержит [самого бота](./bot.py) с шебангом на _/usr/bin/env_ для совместимости
2. [Локальную датабазу](./db.json), в json потому что в других я хз как делать
3. [Файл с секретами](./secrets.env) потому что хранить токены в скрипте или вводить постоянно кринж
   - ps. в репе его нет по соображениям безопасности
4. Бот имеет два режима работы: из локальной БД и работа через ИИ (Гигачат, потому что **Z ГОЙДА ZOV**)

---

## Доступ к боту:

https://bamijt_real_human_bot.t.me бот в телеграме,
возможно будет 24/7, возможно нет,
а может пошли вы ~нахуй~ трижды с такими хотелками, нету деняг на сервер
токены естественно ограничены, покупать не хочу, вот так мы и живем

---

## Переменные окружения:

- `DB_BOT_PATH` -> путь до локальной датабазы
- `TELEGRAM_BOT_TOKEN` -> токен вашего бота, получать у https://BotFather.t.me
- `GIGACHAT_AUTH_KEY` -> ключик для доступа к апишке gigachat

---

## Установка и запуск:

#### Для nix пользователей:

```sh
nix build --option substituters 'https://cache.nixos.org'
```

`--option substituters 'https://cache.nixos.org'`
опция для быстрейшего билда,
заранее задайте переменные,
запуск `./result/bin/telebot`

```sh
nix develop --option substituters 'https://cache.nixos.org'
# это запустит withoutAutoLaunch пакетё

nix develop .#withAutoLaunch --option substituters 'https://cache.nixos.org'
# это запустит withAutoLaunch пакетё
```

заранее советую задать `secrets.env`
в шелле запускайте `telebot`
выход `exit` или `ctrl+d`

#### Для остальных пользователей:

1. Установите `python`, https://www.python.org/downloads
2. через встроенный `pip install` поставьте библиотеки:
   - `python-telegram-bot`
   - `requests`
3. Задайте переменные или сделайте `export $(grep -v '^#' secrets.env | xargs)`
4. Запустите [скрипт](./bot.py)

---

## Цели:

- [x] Режим локальной БД
- [x] Режим ИИ
- [ ] Отправка фото и распознавание текста

---

## Благодарности:

- [@anxety-solo](https://github.com/anxety-solo) за раннюю реализацию проекта W
- [@witttccchhher](https://github.com/witttccchhher) за идеи и тестрирования сия убожества бота
