# YouTube Channel Assistant

Инструмент для управления вашим YouTube-каналом: загрузка видео, обновление
метаданных, чтение статистики, работа с комментариями и AI-генерация
названий/описаний/тегов по теме видео.

Важно: сам ассистент не создаёт и не владеет вашим Google/YouTube аккаунтом.
Авторизацию (OAuth2) вы проходите один раз лично, под своим аккаунтом —
это обязательное требование Google для доступа к чужим данным API.

## 1. Настройка Google Cloud (один раз, делаете сами)

1. Откройте https://console.cloud.google.com/ и создайте новый проект (или
   выберите существующий).
2. В разделе **APIs & Services → Library** включите:
   - `YouTube Data API v3`
   - `YouTube Analytics API` (если нужна статистика)
3. В разделе **APIs & Services → Credentials** создайте
   **OAuth client ID** типа **Desktop app**.
4. Скачайте JSON-файл с учётными данными и сохраните его как
   `youtube_assistant/client_secret.json` (файл в `.gitignore`, в репозиторий
   не попадёт).
5. При первом запуске любой команды откроется браузер для входа в ваш
   Google-аккаунт и подтверждения доступа. Токен сохранится в
   `youtube_assistant/token.json` для последующих запусков без повторного
   логина.

## 2. Установка зависимостей

```bash
cd youtube_assistant
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. (Опционально) AI-генерация контента

Для генерации названий/описаний/тегов через OpenAI задайте переменную
окружения:

```bash
export OPENAI_API_KEY="sk-..."
```

Без этого ключа команда `generate` работать не будет, но остальные команды
(`upload`, `list`, `update`, `comments`, `analytics`) не зависят от AI и
работают только через YouTube API.

## 4. Использование CLI

```bash
# Список последних видео на канале
python3 cli.py list --max-results 10

# Сгенерировать название/описание/теги по теме (нужен OPENAI_API_KEY)
python3 cli.py generate --topic "Обзор нового iPhone" --keywords "iphone,обзор,технологии"

# Загрузить видео на канал
python3 cli.py upload path/to/video.mp4 \
  --title "Мой заголовок" \
  --description "Описание видео" \
  --tags "tag1,tag2" \
  --privacy unlisted

# Обновить метаданные уже загруженного видео
python3 cli.py update VIDEO_ID --title "Новое название"

# Посмотреть последние комментарии к видео
python3 cli.py comments VIDEO_ID --max-results 20

# Ответить на комментарий
python3 cli.py reply COMMENT_ID "Спасибо за отзыв!"

# Базовая статистика канала за период
python3 cli.py analytics --start-date 2026-06-01 --end-date 2026-07-11
```

Флаг `--dry-run` у команд `upload`, `update` и `reply` печатает, что было бы
отправлено в API, без реального вызова — удобно для проверки перед боевым
запуском.

## Структура проекта

```
youtube_assistant/
├── auth.py            # OAuth2-авторизация и получение клиента API
├── youtube_api.py      # Обёртка над YouTube Data/Analytics API
├── content_ai.py       # AI-генерация названий/описаний/тегов
├── cli.py               # Командная строка, объединяющая всё вместе
├── tests/                # Юнит-тесты (без реальных сетевых вызовов)
├── requirements.txt
└── README.md
```
