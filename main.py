import os
import sqlite3
from functools import wraps
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, g
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY", "change-this-development-secret"
)

DATABASE = "quiz_master.db"

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-me")


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ==========================================
# CREATE DATABASE TABLES
# ==========================================

def init_db():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'student'
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            question TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_answer TEXT NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            total_questions INTEGER NOT NULL,
            score INTEGER NOT NULL,
            percentage REAL NOT NULL,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    db.commit()


# Initialize database automatically
with app.app_context():
    init_db()


# ==========================================
# LOGIN REQUIRED DECORATOR
# ==========================================

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.")
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.")
            return redirect(url_for("admin_login"))
        return func(*args, **kwargs)
    return wrapper


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def index():
    return render_template("index.html")


# ==========================================
# STUDENT REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        db = get_db()

        try:
            db.execute("""
                INSERT INTO users (username, email, password)
                VALUES (?, ?, ?)
            """, (
                username,
                email,
                generate_password_hash(password)
            ))

            db.commit()

            flash("Registration successful! Please login.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("Username or email already exists.")
            return redirect(url_for("register"))

    return render_template("register.html")


# ==========================================
# STUDENT LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()

        user = db.execute("""
            SELECT * FROM users WHERE username = ?
        """, (username,)).fetchone()

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            return redirect(url_for("dashboard"))

        flash("Invalid username or password.")

    return render_template("login.html")


# ==========================================
# STUDENT DASHBOARD
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    db = get_db()

    results = db.execute("""
        SELECT * FROM results
        WHERE user_id = ?
        ORDER BY date DESC
    """, (session["user_id"],)).fetchall()

    total_quizzes = len(results)

    average_score = (
        sum(result["percentage"] for result in results)
        / total_quizzes
        if total_quizzes else 0
    )

    return render_template(
        "dashboard.html",
        username=session["username"],
        results=results,
        total_quizzes=total_quizzes,
        average_score=round(average_score, 2)
    )


# ==========================================
# QUIZ CATEGORY PAGE
# ==========================================

@app.route("/quizzes")
@login_required
def quizzes():

    db = get_db()

    categories = db.execute("""
        SELECT category, COUNT(*) AS question_count
        FROM questions
        GROUP BY category
        ORDER BY category
    """).fetchall()

    return render_template(
        "quizzes.html",
        categories=categories
    )


# ==========================================
# START QUIZ
# ==========================================

@app.route("/quiz/<category>")
@login_required
def start_quiz(category):

    db = get_db()

    questions = db.execute("""
        SELECT id, category, question,
               option_a, option_b, option_c, option_d
        FROM questions
        WHERE category = ?
        ORDER BY RANDOM()
        LIMIT 10
    """, (category,)).fetchall()

    if not questions:
        flash("No questions available in this category.")
        return redirect(url_for("quizzes"))

    session["active_quiz"] = {
        "category": category,
        "question_ids": [q["id"] for q in questions]
    }

    return render_template(
        "quiz.html",
        questions=questions,
        category=category
    )


# ==========================================
# SUBMIT QUIZ AND CALCULATE SCORE
# ==========================================

@app.route("/submit-quiz", methods=["POST"])
@login_required
def submit_quiz():

    active_quiz = session.get("active_quiz")

    if not active_quiz:
        flash("Please start a quiz first.")
        return redirect(url_for("quizzes"))

    question_ids = active_quiz["question_ids"]
    category = active_quiz["category"]

    db = get_db()

    placeholders = ",".join("?" for _ in question_ids)

    questions = db.execute(f"""
        SELECT * FROM questions
        WHERE id IN ({placeholders})
    """, question_ids).fetchall()

    score = 0

    for question in questions:
        selected = request.form.get(
            f"question_{question['id']}", ""
        ).upper()

        if selected in ["A", "B", "C", "D"]:
            if selected == question["correct_answer"]:
                score += 1

    total_questions = len(questions)

    percentage = (
        (score / total_questions) * 100
        if total_questions else 0
    )

    cursor = db.execute("""
        INSERT INTO results (
            user_id, category, total_questions,
            score, percentage
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        session["user_id"],
        category,
        total_questions,
        score,
        percentage
    ))

    db.commit()

    result_id = cursor.lastrowid

    session.pop("active_quiz", None)

    return redirect(url_for(
        "result",
        result_id=result_id
    ))


# ==========================================
# QUIZ RESULT PAGE
# ==========================================

@app.route("/result/<int:result_id>")
@login_required
def result(result_id):

    db = get_db()

    result_data = db.execute("""
        SELECT * FROM results
        WHERE id = ? AND user_id = ?
    """, (
        result_id,
        session["user_id"]
    )).fetchone()

    if not result_data:
        flash("Result not found.")
        return redirect(url_for("dashboard"))

    return render_template(
        "result.html",
        result=result_data
    )


# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if (
            username == ADMIN_USERNAME
            and password == ADMIN_PASSWORD
        ):
            session.clear()
            session["role"] = "admin"
            session["username"] = username

            return redirect(url_for("admin_dashboard"))

        flash("Invalid admin credentials.")

    return render_template("admin_login.html")


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():

    db = get_db()

    total_users = db.execute("""
        SELECT COUNT(*) FROM users
    """).fetchone()[0]

    total_questions = db.execute("""
        SELECT COUNT(*) FROM questions
    """).fetchone()[0]

    total_results = db.execute("""
        SELECT COUNT(*) FROM results
    """).fetchone()[0]

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_questions=total_questions,
        total_results=total_results
    )


# ==========================================
# ADMIN ADD QUESTION
# ==========================================

@app.route("/admin/add-question", methods=["GET", "POST"])
@admin_required
def add_question():

    if request.method == "POST":

        category = request.form.get("category", "").strip()
        question = request.form.get("question", "").strip()

        option_a = request.form.get("option_a", "").strip()
        option_b = request.form.get("option_b", "").strip()
        option_c = request.form.get("option_c", "").strip()
        option_d = request.form.get("option_d", "").strip()

        correct_answer = request.form.get(
            "correct_answer", ""
        ).upper()

        if not all([
            category, question,
            option_a, option_b,
            option_c, option_d
        ]):
            flash("Please fill in all question fields.")
            return redirect(url_for("add_question"))

        if correct_answer not in ["A", "B", "C", "D"]:
            flash("Please select a valid correct answer.")
            return redirect(url_for("add_question"))

        db = get_db()

        db.execute("""
            INSERT INTO questions (
                category, question,
                option_a, option_b,
                option_c, option_d,
                correct_answer
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            category, question,
            option_a, option_b,
            option_c, option_d,
            correct_answer
        ))

        db.commit()

        flash("Question added successfully!")
        return redirect(url_for("admin_dashboard"))

    return render_template("add_question.html")


# ==========================================
# ADMIN VIEW QUESTIONS
# ==========================================

@app.route("/admin/questions")
@admin_required
def admin_questions():

    db = get_db()

    questions = db.execute("""
        SELECT * FROM questions
        ORDER BY category, id DESC
    """).fetchall()

    return render_template(
        "admin_questions.html",
        questions=questions
    )


# ==========================================
# ADMIN DELETE QUESTION
# ==========================================

@app.route("/admin/delete-question/<int:question_id>", methods=["POST"])
@admin_required
def delete_question(question_id):

    db = get_db()

    db.execute("""
        DELETE FROM questions WHERE id = ?
    """, (question_id,))

    db.commit()

    flash("Question deleted successfully.")

    return redirect(url_for("admin_questions"))


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    flash("You have been logged out.")

    return redirect(url_for("index"))


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)