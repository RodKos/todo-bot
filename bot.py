import telebot
import sqlite3
import threading
import schedule
import time
from datetime import datetime, timedelta
import sys
import os

# 🔹 Вставь свой токен
TOKEN = "8440352705:AAGNkDlW_Lxi3jdyGqYpmLCV4W1TiX-N9wg"
bot = telebot.TeleBot(TOKEN) 

if os.name == "nt":  # windows
    try:
        # самый простой современный способ
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        # fallback для старых версий/окружений
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# Безопасная обёртка для печати: не падать если консоль не умеет эмодзи
def safe_print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "utf-8"
        # Запишем байты в stdout.buffer с заменой неподдерживаемых символов
        try:
            sys.stdout.buffer.write((str(text) + "\n").encode(enc, errors="replace"))
            sys.stdout.buffer.flush()
        except Exception:
            # финальная защита — печатаем ascii-замену
            print(text.encode("ascii", errors="replace").decode("ascii"))



# --- База данных ---
def init_db():
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    text TEXT,
                    done INTEGER DEFAULT 0,
                    remind_time TEXT
                )''')
    conn.commit()
    conn.close()

init_db()

# --- Функции работы с БД ---
def add_task(user_id, text, remind_time=None):
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute("INSERT INTO tasks (user_id, text, remind_time) VALUES (?, ?, ?)", (user_id, text, remind_time))
    conn.commit()
    conn.close()

def get_tasks(user_id):
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute("SELECT id, text, done, remind_time FROM tasks WHERE user_id=?", (user_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def mark_done(task_id):
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute("UPDATE tasks SET done=1 WHERE id=?", (task_id,))
    conn.commit()
    conn.close()

def delete_task(task_id):
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    conn.commit()
    conn.close()

def clear_tasks(user_id):
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute("DELETE FROM tasks WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()

# --- Напоминания ---
def check_reminders():
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    c.execute("SELECT id, user_id, text FROM tasks WHERE remind_time=? AND done=0", (now,))
    tasks = c.fetchall()
    for task in tasks:
        task_id, user_id, text = task
        bot.send_message(user_id, f"🔔 Напоминание: {text}")
        mark_done(task_id)
    conn.close()

def reminder_loop():
    schedule.every(1).minutes.do(check_reminders)
    while True:
        schedule.run_pending()
        time.sleep(30)

# --- Команды бота ---
@bot.message_handler(commands=['start'])
def start(message):
    bot.reply_to(message, "Привет! Я твой To-Do бот 📝\n\nКоманды:\n"
                          "/add — добавить задачу\n"
                          "/list — список задач\n"
                          "/done — отметить выполненной\n"
                          "/delete — удалить задачу\n"
                          "/clear — очистить список\n"
                          "/remind — добавить задачу с напоминанием")

@bot.message_handler(commands=['add'])
def add(message):
    bot.reply_to(message, "Напиши задачу в формате:\n`текст задачи`", parse_mode="Markdown")
    bot.register_next_step_handler(message, process_add)

def process_add(message):
    add_task(message.from_user.id, message.text)
    bot.reply_to(message, "✅ Задача добавлена!")

@bot.message_handler(commands=['list'])
def list_tasks(message):
    tasks = get_tasks(message.from_user.id)
    if not tasks:
        bot.reply_to(message, "📭 Список пуст.")
        return
    text = "📋 Твои задачи:\n"
    for t in tasks:
        status = "✅" if t[2] else "⬜"
        remind = f"⏰ {t[3]}" if t[3] else ""
        text += f"{t[0]}. {status} {t[1]} {remind}\n"
    bot.reply_to(message, text)

@bot.message_handler(commands=['done'])
def done(message):
    bot.reply_to(message, "Напиши ID задачи, которую выполнил:")
    bot.register_next_step_handler(message, process_done)

def process_done(message):
    mark_done(message.text)
    bot.reply_to(message, "✅ Задача отмечена выполненной!")

@bot.message_handler(commands=['delete'])
def delete(message):
    bot.reply_to(message, "Напиши ID задачи, которую удалить:")
    bot.register_next_step_handler(message, process_delete)

def process_delete(message):
    delete_task(message.text)
    bot.reply_to(message, "❌ Задача удалена.")

@bot.message_handler(commands=['clear'])
def clear(message):
    clear_tasks(message.from_user.id)
    bot.reply_to(message, "🧹 Все задачи удалены!")

@bot.message_handler(commands=['remind'])
def remind(message):
    bot.reply_to(message, "Напиши задачу и время напоминания в формате:\n`Текст задачи | 2025-10-28 18:30`")
    bot.register_next_step_handler(message, process_remind)

def process_remind(message):
    try:
        text, time_str = message.text.split("|")
        remind_time = time_str.strip()
        # Проверим формат
        datetime.strptime(remind_time, "%Y-%m-%d %H:%M")
        add_task(message.from_user.id, text.strip(), remind_time)
        bot.reply_to(message, f"✅ Задача добавлена с напоминанием на {remind_time}")
    except Exception:
        bot.reply_to(message, "⚠️ Формат неверный. Пример: `Купить хлеб | 2025-10-28 18:30`", parse_mode="Markdown")

# --- Запуск ---
safe_print("✔ Бот запущен")

# --- Запуск фонового потока напоминаний ---
threading.Thread(target=reminder_loop, daemon=True).start()

# --- Запуск бота ---
bot.infinity_polling(skip_pending=True)

