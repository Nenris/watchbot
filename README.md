# 🍿 WatchBot — список фильмов для двоих

Телеграм-бот для семейного чата. Пишешь «посмотреть Название» — бот сохраняет,
автоматически определяет тип (фильм / сериал / мультфильм) через TMDB.

---

## Что умеет

| Действие | Как |
|---|---|
| Добавить | Написать в чат: `посмотреть Интерстеллар` |
| Список | `/list` |
| Отметить просмотренным | `/watched 5` (ID виден в списке) |
| Удалить | `/delete 5` |
| Случайный выбор | `/random` |
| Справка | `/help` |

---

## Шаг 1 — Получить токены

### Telegram Bot Token
1. Открой [@BotFather](https://t.me/BotFather) в Telegram
2. Напиши `/newbot`, следуй инструкциям
3. Получишь токен вида `1234567890:AAFxxxxxx`
4. Добавь бота в ваш с женой групповой чат
5. В настройках группы → **Administrators** → добавь бота (нужно, чтобы читал все сообщения)
6. В BotFather отключи Privacy Mode: `/mybots` → твой бот → **Bot Settings** → **Group Privacy** → **Turn off**

### TMDB API Key (бесплатно)
1. Зарегистрируйся на [themoviedb.org](https://www.themoviedb.org/)
2. Профиль → Settings → API → Request API Key → Developer
3. Скопируй **API Key (v3 auth)**

---

## Шаг 2 — Деплой на Railway

1. Создай аккаунт на [railway.app](https://railway.app) (бесплатный план — 5$/мес кредитов, хватит)
2. Нажми **New Project** → **Deploy from GitHub repo**
   - Либо: **New Project** → **Empty Project** → загрузи файлы через CLI
3. В проекте: **Variables** → добавь:

```
BOT_TOKEN=твой_токен_от_BotFather
TMDB_API_KEY=твой_ключ_от_TMDB
DB_PATH=/data/watchlist.db
```

4. **Volumes** → **Add Volume** → Mount Path: `/data`
   _(это постоянное хранилище — база данных не сотрётся при рестарте)_

5. Railway автоматически задеплоит бота. Готово!

---

## Альтернатива: запуск локально

```bash
# Установить зависимости
pip install -r requirements.txt

# Задать переменные окружения
export BOT_TOKEN="твой_токен"
export TMDB_API_KEY="твой_ключ"
export DB_PATH="watchlist.db"

# Запустить
python bot.py
```

---

## Структура проекта

```
watchbot/
├── bot.py          — основной файл бота
├── database.py     — работа с SQLite
├── tmdb.py         — поиск в TMDB
├── requirements.txt
├── railway.toml    — конфиг для Railway
└── README.md
```

---

## Как это работает

1. Ты или жена пишете в чат: `посмотреть Дюна`
2. Бот ловит сообщение по паттерну
3. Делает запрос к TMDB → находит «Дюна» (2021), тип: фильм
4. Сохраняет в SQLite с типом `movie`
5. В `/list` фильм появляется в разделе 🎬 Фильмы

Если TMDB ничего не нашёл — сохраняется как «Остальное ❓» без года.
