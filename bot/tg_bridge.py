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
import html
import json as _json
import time
import subprocess
import threading
from pathlib import Path
from dotenv import load_dotenv
import telebot
from telebot.apihelper import ApiTelegramException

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
PROXY_URL = os.getenv("PROXY_URL", "")

if not TOKEN or ALLOWED_ID == 0:
    print("ERROR: TELEGRAM_BOT_TOKEN or ALLOWED_USER_ID missing in bot/.env", file=sys.stderr)
    sys.exit(1)

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

# Настройка прокси (SOCKS5/HTTP) для обхода блокировки api.telegram.org.
# При пустом PROXY_URL (например, при активном системном TUN/VPN) строка не вызывается,
# чтобы избежать ошибки "'str' object has no attribute 'get'" в telebot.
if PROXY_URL and PROXY_URL.strip():
    telebot.apihelper.proxy = PROXY_URL
    print(f"Прокси настроен: {PROXY_URL}")
else:
    print("Прокси не настроен (PROXY_URL пуст)")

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


class StreamState:
    """Состояние живого потока вывода fcc-claude для одного запуска."""
    def __init__(self):
        self.message_id = None      # ID статус-сообщения в чате
        self.last_edit = 0.0        # время последнего редактирования
        self.role = ""              # Исполнитель / Критик
        self.thinking = ""          # накопленные мысли модели
        self.tools = []             # последние вызванные инструменты


stream_state = StreamState()


def _parse_stream_line(line: str) -> dict:
    """Парсит одну строку stream-json вывода fcc-claude."""
    try:
        return _json.loads(line)
    except Exception:
        return {}


def _extract_thinking(obj: dict) -> str:
    """Извлекает блок мыслей (thinking) из объекта stream-json fcc-claude."""
    if not isinstance(obj, dict):
        return ""
    # Событие типа thinking на верхнем уровне
    if obj.get("type") == "thinking":
        return obj.get("thinking", "")
    # Ассистент с полем thinking
    if obj.get("type") == "assistant" and obj.get("thinking"):
        return obj.get("thinking", "")
    if "thinking" in obj and isinstance(obj.get("thinking"), str):
        return obj.get("thinking", "")
    # message.content с thinking блоком
    msg = obj.get("message")
    if isinstance(msg, dict):
        content = msg.get("content")
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "thinking":
                    return block.get("thinking", "")
        if isinstance(content, str) and msg.get("thinking"):
            return msg.get("thinking", "")
    return ""


def _extract_text(obj: dict) -> str:
    """Извлекает обычный текстовый контент (блоки type=text) из stream-json."""
    if not isinstance(obj, dict):
        return ""
    if obj.get("type") == "text":
        return obj.get("text", obj.get("content", ""))
    msg = obj.get("message")
    if isinstance(msg, dict):
        content = msg.get("content")
        if isinstance(content, list):
            parts = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(block.get("text", block.get("content", "")))
            if parts:
                return "\n".join(parts)
        if isinstance(content, str):
            return content
    return ""


def _extract_tool(obj: dict) -> str:
    """Извлекает имя инструмента из объекта stream-json fcc-claude."""
    if not isinstance(obj, dict):
        return ""
    if obj.get("type") == "tool_call":
        return obj.get("tool", obj.get("name", ""))
    if obj.get("type") == "assistant":
        tc = obj.get("tool_calls", [])
        if isinstance(tc, list) and tc:
            first = tc[0]
            if isinstance(first, dict):
                return first.get("name", first.get("tool", ""))
    # message.content с tool_use блоками
    msg = obj.get("message")
    if isinstance(msg, dict):
        content = msg.get("content")
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    return block.get("name", block.get("tool", ""))
    return ""


def _build_status_text(role: str, thinking: str, tools: list, status_line: str = None) -> str:
    """Формирует текст статус-сообщения (HTML, с экранированием)."""
    thinking_display = thinking[-600:] if thinking else "(пока нет мыслей)"
    tools_display = "\n".join(f"• {t}" for t in tools[-3:]) if tools else "(пока нет инструментов)"
    lines = []
    if status_line:
        lines.append(f"<b>{html.escape(status_line)}</b>")
    else:
        lines.append(f"<b>Роль:</b> {html.escape(role)}")
    lines.append(f"<b>Мысли (последние 600 симв.):</b>\n<pre>{html.escape(thinking_display)}</pre>")
    lines.append(f"<b>Последние инструменты:</b>\n{html.escape(tools_display)}")
    return "\n".join(lines)


def _update_status_message(chat_id: int, role: str, thinking: str, tools: list, force: bool = False, status_line: str = None):
    """Создаёт или редактирует статус-сообщение (не чаще раза в 4 секунды)."""
    now = time.time()
    if not force and (now - stream_state.last_edit) < 4.0:
        return

    text = _build_status_text(role, thinking, tools, status_line=status_line)

    try:
        if stream_state.message_id is None:
            msg = bot.send_message(chat_id, text, parse_mode="HTML")
            stream_state.message_id = msg.message_id
        else:
            bot.edit_message_text(
                chat_id=chat_id,
                message_id=stream_state.message_id,
                text=text,
                parse_mode="HTML",
            )
        stream_state.last_edit = now
    except ApiTelegramException as e:
        # Игнорируем "message is not modified" (400) и флуд-контроль (429)
        if e.error_code in (400, 429):
            pass
        else:
            raise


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
        "<b>Antral Telegram Bridge</b>\n\n"
        "<b>Команды:</b>\n"
        "`/start` или `/help` — эта справка и статус агента\n"
        "`/task &lt;текст&gt;` — добавить задачу в TASKS.md\n"
        "`/tasks` — прислать содержимое TASKS.md и REVIEW.md\n"
        "`/run &lt;текст&gt;` — запустить задачу через fcc-claude в фоне\n"
        "`/loop [N]` — автономный цикл Исполнитель ↔ Критик (N кругов, по умолчанию 5)\n"
        "`/stop` — остановить текущий процесс / цикл\n"
        "`/status` — последний коммит, GitHub Actions, загрузка процесса\n\n"
        f"<b>Статус агента:</b> {html.escape(st)}\n"
        f"<b>Итерация:</b> {html.escape(it)}\n"
        f"<b>Задач:</b> {html.escape(tasks_status())}\n"
        f"<b>REVIEW:</b> {html.escape(review_status())}"
    )
    send_long(message.chat.id, text)


@bot.message_handler(commands=["task"])
def cmd_task(message):
    if not is_allowed(message.from_user.id):
        return
    text = message.text.split(" ", 1)
    if len(text) < 2 or not text[1].strip():
        bot.send_message(message.chat.id, "Использование: `/task &lt;текст задачи&gt;`")
        return
    task_text = text[1].strip()
    with TASKS_FILE.open("a", encoding="utf-8") as f:
        f.write(f"\n- [ ] {task_text}")
    bot.send_message(message.chat.id, f"Задача добавлена в TASKS.md:\n{html.escape(task_text)}")


@bot.message_handler(commands=["tasks"])
def cmd_tasks(message):
    if not is_allowed(message.from_user.id):
        return
    tasks_content = read_file(TASKS_FILE)
    review_content = read_file(REVIEW_FILE)
    text = (
        "<b>TASKS.md</b>\n<pre>\n" + html.escape(tasks_content) + "\n</pre>\n\n"
        "<b>REVIEW.md</b>\n<pre>\n" + html.escape(review_content) + "\n</pre>"
    )
    send_long(message.chat.id, text)


def _run_streaming_claude(prompt: str, chat_id: int, role_label: str = "Исполнитель"):
    """Запускает fcc-claude с живым стримингом мыслей и инструментов в Telegram."""
    try:
        proc = subprocess.Popen(
            ["fcc-claude", "-p", prompt, "--dangerously-skip-permissions",
             "--output-format", "stream-json", "--verbose"],
            cwd=PROJECT_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
        with state.lock:
            state.current_process = proc

        # Сброс состояния потока для нового шага
        stream_state.message_id = None
        stream_state.last_edit = 0.0
        stream_state.role = ""
        stream_state.thinking = ""
        stream_state.tools = []

        # Живое статус-сообщение сразу при старте шага
        _update_status_message(
            chat_id, role_label,
            stream_state.thinking, stream_state.tools,
            force=True,
            status_line="⏳ Запускаю процесс…",
        )

        full_output = []

        raw_lines_logged = 0
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue

            # Логируем первые 3 сырые строки stdout в bot_new.log
            if raw_lines_logged < 3:
                try:
                    with open(BOT_DIR / "bot_new.log", "a", encoding="utf-8") as f:
                        f.write(f"[RAW STDOUT #{raw_lines_logged + 1}] {line[:1000]}\n")
                except Exception:
                    pass
                raw_lines_logged += 1

            full_output.append(line)
            obj = _parse_stream_line(line)

            thinking = _extract_thinking(obj)
            if thinking:
                stream_state.thinking += thinking + "\n"

            tool = _extract_tool(obj)
            if tool:
                stream_state.tools.append(tool)
                if len(stream_state.tools) > 3:
                    stream_state.tools = stream_state.tools[-3:]

            _update_status_message(
                chat_id, role_label,
                stream_state.thinking, stream_state.tools,
            )

        proc.wait()
        with state.lock:
            state.current_process = None
            state.status = "свободен"

        _update_status_message(
            chat_id, role_label,
            stream_state.thinking, stream_state.tools,
            force=True,
        )

        if proc.returncode == 0:
            bot.send_message(chat_id, f"<b>{role_label}: выполнено.</b>")
        else:
            bot.send_message(chat_id, f"<b>{role_label}: код выхода {proc.returncode}.</b>")
        output_text = "\n".join(full_output)
        if output_text.strip():
            send_long(chat_id, "<b>Итоговый вывод:</b>\n<pre>\n" + html.escape(output_text[-3000:]) + "\n</pre>")

    except Exception as e:
        with state.lock:
            state.current_process = None
            state.status = "свободен"
        bot.send_message(chat_id, f"Ошибка запуска: {e}")


@bot.message_handler(commands=["run"])
def cmd_run(message):
    if not is_allowed(message.from_user.id):
        return
    text = message.text.split(" ", 1)
    if len(text) < 2 or not text[1].strip():
        bot.send_message(message.chat.id, "Использование: `/run <текст>`")
        return
    prompt = text[1].strip()
    with state.lock:
        if state.status == "работает":
            bot.send_message(message.chat.id, "Агент уже занят. Дождитесь завершения или используйте `/stop`.")
            return
        state.status = "работает"
        state.stop_requested = False

    bot.send_message(message.chat.id, f"Запускаю задачу через fcc-claude:\n{html.escape(prompt)}")
    t = threading.Thread(target=_run_streaming_claude, args=(prompt, message.chat.id, "Исполнитель"), daemon=True)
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
            bot.send_message(message.chat.id, f"<b>Круг {i}/{n} — Шаг А: Исполнитель</b>")
            _run_claude_and_report(exec_prompt, message.chat.id)

            with state.lock:
                if state.stop_requested:
                    break

            time.sleep(20)  # защита от 429 NVIDIA NIM

            # --- Шаг Б: Критик ---
            critic_prompt = (
                "Ты беспощадный QA-критик. Код менять ЗАПРЕЩЕНО. Проверь последний коммит, логику, "
                "мобильную вёрстку и соответствие TASKS.md. Запрещено создавать замечания из-за "
                "несовпадения хеша HEAD или номера коммита в метаданных REVIEW.md / TASKS.md. "
                "Запиши баги в REVIEW.md, либо напиши APPROVED в первой строке, если всё идеально."
            )
            bot.send_message(message.chat.id, f"<b>Круг {i}/{n} — Шаг Б: Критик</b>")
            _run_claude_and_report(critic_prompt, message.chat.id)

            with state.lock:
                if state.stop_requested:
                    break

            # --- Сводка круга ---
            commit = last_commit()
            rev = review_status()
            summary = (
                f"<b>Круг {i}/{n} завершён</b>\n"
                f"Последний коммит: {html.escape(commit)}\n"
                f"Статус REVIEW: {html.escape(rev)}"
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
            bot.send_message(chat_id, "<b>Исполнитель: выполнено.</b>")
            if output.strip():
                send_long(chat_id, "<b>Вывод:</b>\n<pre>\n" + html.escape(output[-3000:]) + "\n</pre>")
        else:
            bot.send_message(chat_id, f"<b>Исполнитель: код выхода {proc.returncode}.</b>")
            if output.strip():
                send_long(chat_id, "<b>Вывод:</b>\n<pre>\n" + html.escape(output[-3000:]) + "\n</pre>")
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
        f"<b>Статус агента:</b> {html.escape(st)}\n"
        f"<b>Итерация:</b> {html.escape(it)}\n"
        f"<b>Активный процесс:</b> {'да' if proc_active else 'нет'}\n\n"
        f"<b>Последний коммит:</b>\n<pre>\n{html.escape(last_commit())}\n</pre>\n\n"
        f"<b>GitHub Actions (последний запуск):</b>\n<pre>\n{html.escape(actions_status())}\n</pre>\n\n"
        f"<b>TASKS:</b> {html.escape(tasks_status())}\n"
        f"<b>REVIEW:</b> {html.escape(review_status())}"
    )
    send_long(message.chat.id, text)


# ---------------------------------------------------------------------------
# Catch-all: текстовые сообщения без слеша — консультация по проекту
# ---------------------------------------------------------------------------
@bot.message_handler(func=lambda m: True)
def cmd_text(message):
    if not is_allowed(message.from_user.id):
        return
    text = message.text.strip()
    if text.startswith("/"):
        # команды обрабатываются другими хендлерами
        return
    with state.lock:
        if state.status == "работает":
            bot.send_message(message.chat.id, "Агент уже занят. Дождитесь завершения или используйте `/stop`.")
            return
        state.status = "работает"
        state.stop_requested = False

    consultation_prompt = (
        "Ответь на вопрос пользователя по проекту, НЕ изменяй файлы и НЕ делай git commit, "
        "если об этом прямо не попросили.\n\n"
        f"Вопрос пользователя: {text}"
    )
    bot.send_message(message.chat.id, f"Консультация по проекту:\n{html.escape(text)}")
    t = threading.Thread(
        target=_run_streaming_claude,
        args=(consultation_prompt, message.chat.id, "Консультация"),
        daemon=True,
    )
    t.start()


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
