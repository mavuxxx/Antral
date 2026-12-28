# CLAUDE.md — информация о пользователе

## Общее
- Язык общения: русский
- Рабочая директория: `D:\Projects\my-app` (пустая песочница, git не инициализирован)
- Платформа: Windows 11 Home 10.0.26300 (win32), оболочка: PowerShell
- Модель в этой сессии: Claude Opus 5.6 (`claude-opus-5-6`)
- Дата: 27 декабря 2026 года

## Предпочтения
(пока не указаны — дополни по мере необходимости)

## Проекты
- Antral — таймер фокуса (PWA + Android APK). Текущая версия: 0.1.2.3.2-beta.

## Telegram Bridge (автономное управление)
Папка: `D:\Projects\my-app\bot/`
- `bot/tg_bridge.py` — Telegram-бот на pyTelegramBotAPI + python-dotenv
- `bot/.env` — TELEGRAM_BOT_TOKEN и ALLOWED_USER_ID (в .gitignore, не коммитить)
- `bot/.venv/` — виртуальное окружение Python (в .gitignore)
- `D:\Projects\Start-Telegram-Bot.bat` — запуск бота в один клик
- Команды: `/start`, `/task`, `/tasks`, `/run`, `/loop [N]`, `/stop`, `/status`

## Запреты (защита прокси-сервера fcc-server)
- ЗАПРЕЩЕНО выполнять `Stop-Process -Name python` или `taskkill /IM python.exe` без фильтрации по CommandLine.
- Прокси-сервер fcc-server (socks5://127.0.0.1:10808) работает как процесс python. Безусловное уничтожение всех процессов python убьёт прокси и прервёт соединение бота `bot/tg_bridge.py` с Telegram API.
- Прежде чем убивать процесс python, проверьте CommandLine (`Get-Process | Where-Object { $_.CommandLine -match '<имя скрипта>' }` в PowerShell или `tasklist /v` + `taskkill /PID <PID>` по точному PID). Убивайте только целевой процесс, никогда — все процессы python подряд.

## Роли: Исполнитель и Критик
- **Исполнитель** (`/loop` Шаг А): читает REVIEW.md и TASKS.md. Если в REVIEW.md есть замечания (нет APPROVED) — исправляет их. Иначе берёт одну задачу `[ ]` из TASKS.md, реализует, делает `commit` + `push`, пишет отчёт в REVIEW.md (удаляя APPROVED).
- **Критик** (`/loop` Шаг Б): беспощадный QA-критик. Код менять ЗАПРЕЩЕНО. Проверяет последний коммит, логику, мобильную вёрстку и соответствие TASKS.md. **Запрещено создавать замечания из-за несовпадения хеша HEAD или номера коммита в метаданных REVIEW.md / TASKS.md.** Пишет баги в REVIEW.md, либо пишет `APPROVED` в первой строке, если всё идеально.
- Пауза между шагами: `sleep 20` (защита от лимита 429 NVIDIA NIM / free-claude-code 40 запросов/мин).
- При ошибке API 429 — делать `sleep 20` и повторять попытку.

## TASKS.md / REVIEW.md
- `TASKS.md` — очередь задач со статусами `[ ]` и `[x]`.
- `REVIEW.md` — буфер обмена между Исполнителем и Критиком.

---

*Заметка: этот файл ведётся в песочнице пользователя. Если что-то из вышесказанного неверно или появилась новая информация — напиши, я обновлю файл.*