# NeJJv — универсальный ИИ-агент в Telegram

Telegram-бот на базе Claude (Anthropic), который умеет:

- вести обычный диалог как универсальный ассистент;
- по вашей просьбе управлять компьютером — делать скриншоты, кликать,
  печатать, скроллить, открывать и вести браузер точно так же, как это
  делает человек (через Anthropic Computer Use tool);
- опционально выполнять shell-команды на управляемом компьютере (выключено
  по умолчанию из соображений безопасности).

## Архитектура

Два отдельных компонента:

- **`server/`** — Telegram-бот (long polling) + WebSocket-relay. Работает
  где угодно с доступом в интернет (эта VM, VPS, домашний сервер и т.д.).
- **`client/`** — локальный агент, который вы запускаете на *своём*
  компьютере (том, которым должен управлять бот). Он сам подключается к
  серверу через WebSocket, поэтому на вашей машине не нужно открывать
  входящие порты.

```
Telegram <-> server (aiogram bot) <-> Claude API (computer-use tool)
                    |
                    v
             WebSocket relay <==> client (на вашем ПК): мышь/клавиатура/скриншоты
```

## Быстрый старт

### 1. Подготовка секретов

1. Создайте бота у [@BotFather](https://t.me/BotFather) командой `/newbot`,
   получите `TELEGRAM_BOT_TOKEN`.
2. Получите `ANTHROPIC_API_KEY` в [console.anthropic.com](https://console.anthropic.com).
3. Сгенерируйте случайный `CLIENT_AUTH_TOKEN` (любая длинная случайная
   строка) — общий секрет между сервером и локальным клиентом.
4. Скопируйте `.env.example` в `.env` и заполните значения:
   ```bash
   cp .env.example .env
   ```

### 2. Запуск сервера (бот + relay)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r server/requirements.txt
python -m server.main
```

При первом запуске `TELEGRAM_ALLOWED_USER_IDS` можно оставить пустым только
для того, чтобы написать боту `/whoami` и узнать свой числовой id — сам бот
при этом всё равно откажет в выполнении остальных команд, пока id не
добавлен в `.env` (после изменения `.env` перезапустите сервер).

### 3. Запуск локального клиента (на управляемом компьютере)

На той машине, которой должен управлять агент:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r client/requirements.txt
export SERVER_WS_URL=ws://ваш-сервер:8765
export CLIENT_AUTH_TOKEN=тот-же-секрет-что-на-сервере
python client/agent_client.py
```

Если сервер работает на этой же машине, `SERVER_WS_URL=ws://localhost:8765`.

> На Linux для скриншотов `pyautogui` нужен `gnome-screenshot` или `scrot`
> (`sudo apt install gnome-screenshot`). На Windows и macOS ничего
> дополнительно устанавливать не нужно.

### 4. Пишите боту в Telegram

- Обычные сообщения — просто диалог с Claude.
- Просьбы вида «открой браузер и найди погоду в Москве», «сделай
  скриншот», «напиши текст в открытое окно» — агент вызывает инструмент
  `computer`, команды уходят на ваш локальный клиент через relay, а
  результат (скриншот/статус) возвращается обратно в диалог с Claude.
- `/whoami` — узнать свой Telegram user id.
- `/reset` — очистить историю диалога в текущем чате.

## Безопасность

- Бот отвечает **только** пользователям из `TELEGRAM_ALLOWED_USER_IDS`.
- Локальный клиент подключается к relay только с правильным
  `CLIENT_AUTH_TOKEN`.
- Инструмент `bash` (выполнение shell-команд на вашем компьютере) выключен
  по умолчанию (`ENABLE_SHELL_TOOL=false`). Включайте только если полностью
  осознаёте риски — по сути это удалённое выполнение кода со стороны
  Telegram-чата.
- Управление компьютером через LLM в принципе рискованно (агент может
  ошибиться и кликнуть не туда, ввести не тот текст и т.п.). Системный
  промпт просит Claude подтверждать разрушительные действия, но это не
  гарантия — не давайте боту доступ к чувствительным системам без крайней
  необходимости.

## Структура репозитория

```
server/
  config.py        # переменные окружения (.env)
  relay.py          # WebSocket-сервер: авторизация клиента, request/response
  agent.py          # цикл агента: вызов Claude, обработка tool_use
  telegram_bot.py    # aiogram-хендлеры, проверка авторизации
  main.py            # точка входа: запускает relay + бота
  requirements.txt
client/
  agent_client.py    # подключение к серверу, выполнение команд
  actions.py          # screenshot / мышь / клавиатура / bash
  requirements.txt
tests/
  test_relay.py       # relay + фейковый клиент в одном процессе
  test_agent.py        # agent loop с мокнутым Anthropic-клиентом
.env.example
requirements-dev.txt   # server + client + pytest, для тестов и разработки
```

## Тесты

```bash
pip install -r requirements-dev.txt
pytest
```

Автотесты не требуют реальных `TELEGRAM_BOT_TOKEN`/`ANTHROPIC_API_KEY` —
Anthropic-клиент и Telegram замоканы. Для реального end-to-end теста нужны
настоящие токены и запущенный `client/agent_client.py` на реальном
компьютере.
