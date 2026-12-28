"""
Antral Telegram Bridge — autonomous project management via Telegram.

Roles:
  Executor  — implements tasks from TASKS.md, commits, pushes, writes REVIEW.md
  Critic    — reviews last commit, writes bugs to REVIEW.md or APPROVED

Commands (ALLOWED_USER_ID only):
  /start, /help  — list commands + agent status
  /task <text>   — add task to TASKS.md
  /tasks         — send TASKS.md + REVIEW.md
  /run <text>    — run single task via fcc-claude in background
  /loop [N]      — N rounds of Executor <-> Critic (default 5)
  /stop          — stop running agent process / loop
  /status        — last commit, GitHub Actions status, process load
"""

import os
import re
import sys
import time
import subprocess
import threading
from pathlib import Path
from dotenv import load_dotenv
import telebot

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BOT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BOT_DIR.parent
TASKS_FILE = PROJECT_ROOT / "TASKS.md"
REVIEW_FILE = PROJECT_ROOT / "REVIEW.md"

# ---------------------------------------------------------------------------
# Env
# ---------------------------------------------------------------------------
load_dotenv(BOT_DIR / ".env")
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ALLOWED_ID = int(os.getenv("ALLOWED_USER_ID", "0"))

if not TOKEN or ALLOWED_ID == 0:
    print("ERROR: TELEGRAM_BOT_TOKEN or ALLOWED_USER_ID missing in bot/.env", file=sys.stderr)
    sys.exit(1)

bot = telebot.TeleBot(TOKEN, parse_mode="Markdown")

# ---------------------------------------------------------------------------
# Agent state
# ---------------------------------------------------------------------------
class AgentState:
    def __init__(self):
        self.status = "свободен"      # свободен / работает
        self.iteration = 0            # current loop iteration
        self.max_iterations = 0
        self.current_process = None   # subprocess.Popen
        self.loop_thread = None       # threading.Thread for /loop
        self.stop_requested = False   # /stop flag
        self.lock = threading.Lock()

state = AgentState()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def is_allowed(user_id: int) -> bool:
    return user_id == ALLOWED_ID


def send_long(chat_id: int, text: str, **kwargs):
    """Send a message, splitting into chunks if it exceeds 4000 chars."""
    limit = 4000
    if len(text) <= limit:
        bot.send_message(chat_id, text, **kwargs)
        return
    parts = []
    while len(text) > limit:
        # try to split at newline
        split_at = text.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = limit
        parts.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    parts.append(text)
    for i, part in enumerate(parts, 1):
        bot.send_message(chat_id, f"({i}/{len(parts)})\n{part}", **kwargs)


def read_file(path: Path) -> str:
    if not path.exists():
        return "(файл не найден)"
    return path.read_text(encoding="utf-8")


def last_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "log", "-1", "--format=%h %s (%an, %ar)"],
            cwd=PROJECT_ROOT,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return out.strip()
    except Exception as e:
        return f"не удалось получить коммит: {e}"


def actions_status() -> str:
    try:
        out = subprocess.check_output(
            ["gh", "run", "list", "-L", "1", "--json", "status,conclusion,displayTitle",
             "--jq", r'.[] | "\(.displayTitle): \(.status) \(.conclusion // "—")"'],
            cwd=PROJECT_ROOT,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return out.strip() or "запусков не найдено"
    except Exception as e:
        return f"не удалось получить Actions: {e}"


def review_status() -> str:
    text = read_file(REVIEW_FILE)
    first = text.split("\n", 1)[0] if text else ""
    if "APPROVED" in first:
        return "APPROVED"
    if "замечания" in text.lower() or "баг" in text.lower():
        return "есть замечания"
    return "пусто / без статуса"


def tasks_status() -> str:
    text = read_file(TASKS_FILE)
    open_count = len(re.findall(r"-\s*\[ \]", text))
    done_count = len(re.findall(r"-\s*\[x\]", text))
    return f"открыто: {open_count}, выполнено: {done_count}"


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

@bot.message_handler(commands=["start", "help"])
def cmd_start(message):
    if not is_allowed(message.from_user.id):
        return
    with state.lock:
        st = state.status
        it = f"круг {state.iteration}/{state.max_iterations}" if state.max_iterations else "—"
    text = (
        "*Antral Telegram Bridge*\n\n"
        "*Команды:*\n"
        "`/start` или `/help` — эта справка и статус агента\n"
        "`/task <текст>` — добавить задачу в TASKS.md\n"
        "`/tasks` — прислать содержимое TASKS.md и REVIEW.md\n"
        "`/run <текст>` — запустить задачу через fcc-claude в фоне\n"
        "`/loop [N]` — автономный цикл Исполнитель ↔ Критик (N кругов, по умолчанию 5)\n"
        "`/stop` — остановить текущий процесс / цикл\n"
        "`/status` — последний коммит, GitHub Actions, загрузка процесса\n\n"
        f"*Статус агента:* {st}\n"
        f"*Итерация:* {it}\n"
        f"*Задач:* {tasks_status()}\n"
        f"*REVIEW:* {review_status()}"
    )
    send_long(message.chat.id, text)


@bot.message_handler(commands=["task"])
def cmd_task(message):
    if not is_allowed(message.from_user.id):
        return
    text = message.text.split(" ", 1)
    if len(text) < 2 or not text[1].strip():
        bot.send_message(message.chat.id, "Использование: `/task <текст задачи>`")
        return
    task_text = text[1].strip()
    with TASKS_FILE.open("a", encoding="utf-8") as f:
        f.write(f"\n- [ ] {task_text}")
    bot.send_message(message.chat.id, f"Задача добавлена в TASKS.md:\n{task_text}")


@bot.message_handler(commands=["tasks"])
def cmd_tasks(message):
    if not is_allowed(message.from_user.id):
        return
    tasks_content = read_file(TASKS_FILE)
    review_content = read_file(REVIEW_FILE)
    text = (
        "*TASKS.md*\n```\n" + tasks_content + "\n```\n\n"
        "*REVIEW.md*\n```\n" + review_content + "\n```"
    )
    send_long(message.chat.id, text)


@bot.message_handler(commands=["run"])
def cmd_run(message):
    if not is_allowed(message.from_user.id):
        return
    text = message.text.split(" ", 1)
    if len(text) < 2 or not text[1].strip():
        bot.send_message(message.chat.id, "Использование: `/run <текст задачи>`")
        return
    prompt = text[1].strip()
    with state.lock:
        if state.status == "работает":
            bot.send_message(message.chat.id, "Агент уже занят. Дождитесь завершения или используйте `/stop`.")
            return
        state.status = "работает"
        state.stop_requested = False

    bot.send_message(message.chat.id, f"Запускаю задачу через fcc-claude:\n{prompt}")

    def _run_single():
        try:
            proc = subprocess.Popen(
                ["fcc-claude", "-p", prompt, "--dangerously-skip-permissions"],
                cwd=PROJECT_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            with state.lock:
                state.current_process = proc
            output, _ = proc.communicate()
            with state.lock:
                state.current_process = None
                state.status = "свободен"
            if proc.returncode == 0:
                bot.send_message(message.chat.id, "Задача завершена успешно.")
                if output.strip():
                    send_long(message.chat.id, "*Результат:*\n```\n" + output[-3500:] + "\n```")
            else:
                bot.send_message(message.chat.id, f"Задача завершена с кодом {proc.returncode}.")
                if output.strip():
                    send_long(message.chat.id, "*Вывод:*\n```\n" + output[-3500:] + "\n```")
        except Exception as e:
            with state.lock:
                state.current_process = None
                state.status = "свободен"
            bot.send_message(message.chat.id, f"Ошибка запуска: {e}")

    t = threading.Thread(target=_run_single, daemon=True)
    t.start()


@bot.message_handler(commands=["loop"])
def cmd_loop(message):
    if not is_allowed(message.from_user.id):
        return
    parts = message.text.split(" ", 1)
    n = 5
    if len(parts) > 1 and parts[1].strip().isdigit():
        n = int(parts[1].strip())
    with state.lock:
        if state.status == "работает":
            bot.send_message(message.chat.id, "Агент уже занят. Дождитесь завершения или используйте `/stop`.")
            return
        state.status = "работает"
        state.iteration = 0
        state.max_iterations = n
        state.stop_requested = False

    bot.send_message(message.chat.id, f"Запускаю автономный цикл Исполнитель ↔ Критик ({n} кругов).")

    def _loop():
        for i in range(1, n + 1):
            with state.lock:
                if state.stop_requested:
                    break
                state.iteration = i
            # --- Шаг А: Исполнитель ---
            exec_prompt = (
                "Прочитай REVIEW.md и TASKS.md. Если в REVIEW.md есть замечания (нет APPROVED) — "
                "исправь их. Иначе возьми одну задачу [ ] из TASKS.md, реализуй, сделай commit и push, "
                "запиши отчёт в REVIEW.md (удалив APPROVED)."
            )
            bot.send_message(message.chat.id, f"*Круг {i}/{n} — Шаг А: Исполнитель*")
            _run_claude_and_report(exec_prompt, message.chat.id)

            with state.lock:
                if state.stop_requested:
                    break

            time.sleep(20)  # защита от 429 NVIDIA NIM

            # --- Шаг Б: Критик ---
            critic_prompt = (
                "Ты беспощадный QA-критик. Код менять ЗАПРЕЩЕНО. Проверь последний коммит, логику, "
                "мобильную вёрстку и соответствие TASKS.md. Запиши баги в REVIEW.md, либо напиши "
                "APPROVED в первой строке, если всё идеально."
            )
            bot.send_message(message.chat.id, f"*Круг {i}/{n} — Шаг Б: Критик*")
            _run_claude_and_report(critic_prompt, message.chat.id)

            with state.lock:
                if state.stop_requested:
                    break

            # --- Сводка круга ---
            commit = last_commit()
            rev = review_status()
            summary = (
                f"*Круг {i}/{n} завершён*\n"
                f"Последний коммит: {commit}\n"
                f"Статус REVIEW: {rev}"
            )
            # проверка досрочной остановки
            tasks_text = read_file(TASKS_FILE)
            open_tasks = len(re.findall(r"-\s*\[ \]", tasks_text))
            if open_tasks == 0 and "APPROVED" in rev:
                summary += "\n\nВсе задачи выполнены и REVIEW = APPROVED. Цикл остановлен досрочно."
                bot.send_message(message.chat.id, summary)
                with state.lock:
                    state.status = "свободен"
                    state.iteration = 0
                    state.max_iterations = 0
                return

            time.sleep(20)  # защита от 429 NVIDIA NIM

            bot.send_message(message.chat.id, summary)

        with state.lock:
            state.status = "свободен"
            state.iteration = 0
            state.max_iterations = 0
        bot.send_message(message.chat.id, "Автономный цикл завершён.")

    state.loop_thread = threading.Thread(target=_loop, daemon=True)
    state.loop_thread.start()


def _run_claude_and_report(prompt: str, chat_id: int):
    """Run fcc-claude once and report result to Telegram."""
    try:
        proc = subprocess.Popen(
            ["fcc-claude", "-p", prompt, "--dangerously-skip-permissions"],
            cwd=PROJECT_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        with state.lock:
            state.current_process = proc
        output, _ = proc.communicate()
        with state.lock:
            state.current_process = None
        if proc.returncode == 0:
            bot.send_message(chat_id, "Исполнитель: выполнено.")
            if output.strip():
                send_long(chat_id, "*Вывод:*\n```\n" + output[-3000:] + "\n```")
        else:
            bot.send_message(chat_id, f"Исполнитель: код выхода {proc.returncode}.")
            if output.strip():
                send_long(chat_id, "*Вывод:*\n```\n" + output[-3000:] + "\n```")
    except Exception as e:
        with state.lock:
            state.current_process = None
        bot.send_message(chat_id, f"Ошибка fcc-claude: {e}")


@bot.message_handler(commands=["stop"])
def cmd_stop(message):
    if not is_allowed(message.from_user.id):
        return
    with state.lock:
        state.stop_requested = True
        proc = state.current_process
    if proc:
        try:
            proc.terminate()
            bot.send_message(message.chat.id, "Процесс агента остановлен.")
        except Exception as e:
            bot.send_message(message.chat.id, f"Не удалось остановить процесс: {e}")
    else:
        bot.send_message(message.chat.id, "Нет активного процесса для остановки.")


@bot.message_handler(commands=["status"])
def cmd_status(message):
    if not is_allowed(message.from_user.id):
        return
    with state.lock:
        st = state.status
        it = f"круг {state.iteration}/{state.max_iterations}" if state.max_iterations else "—"
        proc_active = state.current_process is not None
    text = (
        f"*Статус агента:* {st}\n"
        f"*Итерация:* {it}\n"
        f"*Активный процесс:* {'да' if proc_active else 'нет'}\n\n"
        f"*Последний коммит:*\n{last_commit()}\n\n"
        f"*GitHub Actions (последний запуск):*\n{actions_status()}\n\n"
        f"*TASKS:* {tasks_status()}\n"
        f"*REVIEW:* {review_status()}"
    )
    send_long(message.chat.id, text)


# ---------------------------------------------------------------------------
# Catch-all: ignore non-command messages from unauthorized users
# ---------------------------------------------------------------------------
@bot.message_handler(func=lambda m: True)
def cmd_ignore(message):
    if not is_allowed(message.from_user.id):
        return
    bot.send_message(message.chat.id, "Неизвестная команда. Используйте /help для справки.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("Antral Telegram Bridge запущен. Ожидание сообщений...")
    try:
        bot.infinity_polling(timeout=30, long_polling_timeout=30)
    except KeyboardInterrupt:
        print("Остановка по запросу пользователя.")
    finally:
        with state.lock:
            if state.current_process:
                try:
                    state.current_process.terminate()
                except Exception:
                    pass
