from flask import Flask, render_template, request, redirect
import sqlite3
import json
import random
import os

from flask import session

app = Flask(__name__)
app.secret_key = "super_secret_key"
# --- Функция подключения к БД ---
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

# --- Создание таблицы (если нет) ---
@app.before_request
def before_request():
    init_db()
def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # таблица пользователей
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT,
        employee_id TEXT UNIQUE,
        department TEXT
    )
    """)

    # таблица результатов (новая)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        full_name TEXT,
        employee_id TEXT,
        department TEXT,
        score INTEGER,
        total INTEGER,
        passed_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


# --- Главная страница ---
@app.route('/')
def home():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT full_name, department, score, total, passed_at
        FROM results
        ORDER BY passed_at DESC
    """)

    rows = cursor.fetchall()
    conn.close()

    return render_template("index.html", rows=rows)


# --- Обработка формы ---
@app.route('/start', methods=['POST'])
def start_quiz():
    full_name = request.form['full_name']
    employee_id = request.form['employee_id']
    if not (employee_id.isdigit() and len(employee_id) == 6):
        return "Табельный номер должен содержать ровно 6 цифр ❌"
    department = request.form['department']

    conn = get_db()
    cursor = conn.cursor()

    # Проверка: проходил ли уже
    cursor.execute("SELECT * FROM users WHERE employee_id = ?", (employee_id,))
    existing_user = cursor.fetchone()

    if existing_user:
        conn.close()
        return render_template("already_done.html")

    # Сохраняем пользователя
    cursor.execute(
        "INSERT INTO users (full_name, employee_id, department) VALUES (?, ?, ?)",
        (full_name, employee_id, department)
    )

    user_id = cursor.lastrowid
    session["user_id"] = user_id

    conn.commit()
    conn.close()

    return redirect("/quiz")


# --- Страница квиза (пока пустая) ---
@app.route('/quiz')
def quiz():
    with open("questions.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    # собрать все вопросы в один список
    all_questions = []

    for pool in data.values():
        all_questions.extend(pool)

    questions = random.sample(all_questions, 5)

    for i, q in enumerate(questions):
        q["id"] = i

    session['questions'] = questions

    return render_template("quiz.html", questions=questions)


@app.route('/result', methods=['POST'])
def result():
    questions = session.get('questions', [])

    score = 0

    for q in questions:
        user_answer = request.form.get(f"q{q['id']}")
        if user_answer == q['answer']:
            score += 1


    total = len(questions)

    user_id = session.get("user_id")

    conn = get_db()
    cursor = conn.cursor()

    # берём пользователя по ID (а не last)
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()

    # сохраняем ВСЕ попытки (не только perfect)
    if score == total:
        cursor.execute("""
        INSERT INTO results (user_id, full_name, employee_id, department, score, total)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (
            user["id"],
            user["full_name"],
            user["employee_id"],
            user["department"],
            score,
            total
        ))

        print("SCORE:", score, "TOTAL:", total)

    conn.commit()
    conn.close()

    return render_template("result.html", score=score, total=total)


@app.route('/results')
def results():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT full_name, employee_id, department, score, total, passed_at
        FROM results
        ORDER BY passed_at DESC
    """)

    rows = cursor.fetchall()
    conn.close()

    return render_template("results.html", rows=rows)

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))