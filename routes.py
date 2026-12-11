from flask import Blueprint,render_template, request, redirect, url_for, flash,session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

routes = Blueprint("routes", __name__)


# Database connection
def connect():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="YOUR_PASSWORD",
        database="quiz_master"
    )


# Landing page
@routes.route("/")
def home():
    return render_template("index.html")


# Registration
@routes.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        role = request.form["role"]

        db = connect()
        cur = db.cursor()

        try:
            cur.execute(
                "INSERT INTO Users(name,email,role,password) VALUES(%s,%s,%s,%s)",
                (name, email, role, generate_password_hash(password))
            )

            db.commit()
            flash("Registration Successful!")
            return redirect("/login")

        except mysql.connector.IntegrityError:
            db.rollback()
            flash("Email already exists!")

        finally:
            cur.close()
            db.close()

    return render_template("register.html")


# Login
@routes.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]
        role = request.form["role"]

        db = connect()
        cur = db.cursor(dictionary=True)

        cur.execute(
            "SELECT * FROM Users WHERE email=%s AND role=%s",
            (email, role)
        )

        user = cur.fetchone()

        cur.close()
        db.close()

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            if role == "student":
                return redirect("/student")

            elif role == "teacher":
                return redirect("/teacher")

            elif role == "admin":
                return redirect("/admin")

        flash("Invalid Login!")

    return render_template("login.html")


# Student Dashboard
@routes.route("/student")
def student():

    if session.get("role") != "student":
        return redirect("/login")

    return render_template("home.html")


# Teacher Dashboard
@routes.route("/teacher")
def teacher():

    if session.get("role") != "teacher":
        return redirect("/login")

    return render_template("teacher-dashboard.html")


# Admin Dashboard
@routes.route("/admin")
def admin():

    if session.get("role") != "admin":
        return redirect("/login")

    return render_template("admin-dashboard.html")


# Create Quiz
@routes.route("/create-quiz", methods=["GET", "POST"])
def create_quiz():

    if session.get("role") != "teacher":
        return redirect("/login")

    db = connect()
    cur = db.cursor(dictionary=True)

    if request.method == "POST":

        title = request.form["title"]
        subject_id = request.form["subject_id"]
        difficulty = request.form["difficulty_level"]
        time = request.form["time_limit"]

        cur.execute("""
            INSERT INTO Quizzes
            (title, subject_id, teacher_id,
             difficulty_level, time_limit,
             total_marks, created_at, status)
            VALUES (%s,%s,%s,%s,%s,%s,NOW(),'Active')
        """, (
            title, subject_id, session["user_id"],
            difficulty, time, 0
        ))

        db.commit()
        cur.close()
        db.close()

        flash("Quiz Created Successfully!")
        return redirect("/teacher")

    cur.execute("SELECT * FROM Subjects")
    subjects = cur.fetchall()

    cur.close()
    db.close()

    return render_template("create-quiz.html", subjects=subjects)


# Quiz Page
@routes.route("/quiz/<int:id>")
def quiz(id):

    if session.get("role") != "student":
        return redirect("/login")

    db = connect()
    cur = db.cursor(dictionary=True)

    cur.execute(
        "SELECT * FROM Quizzes WHERE id=%s AND status='Active'",
        (id,)
    )

    quiz_data = cur.fetchone()

    if not quiz_data:
        cur.close()
        db.close()
        flash("Quiz not found!")
        return redirect("/student")

    cur.execute(
        "SELECT * FROM Questions WHERE quiz_id=%s",
        (id,)
    )

    questions = cur.fetchall()

    for q in questions:
        cur.execute(
            "SELECT * FROM Options WHERE question_id=%s",
            (q["id"],)
        )
        q["options"] = cur.fetchall()

    cur.close()
    db.close()

    return render_template(
        "quiz.html",
        quiz=quiz_data,
        questions=questions
    )


# Result Page
@routes.route("/result")
def result():

    if session.get("role") != "student":
        return redirect("/login")

    return render_template("result.html")


# Logout
@routes.route("/logout")
def logout():

    session.clear()
    return redirect("/")