from flask import Blueprint, render_template, request, redirect, url_for, flash, session

# Create Blueprint
main = Blueprint("main", __name__)


# Home Page
@main.route("/")
def index():
    return render_template("index.html")


# Register Page
@main.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")

        if not username or not email or not password:
            flash("Please fill all fields!")
            return redirect(url_for("main.register"))

        # Demo registration
        session["username"] = username
        flash("Registration successful! Please login.")
        return redirect(url_for("main.login"))

    return render_template("register.html")


# Login Page
@main.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username and password:
            session["username"] = username
            return redirect(url_for("main.dashboard"))

        flash("Invalid username or password!")

    return render_template("login.html")


# Dashboard Page
@main.route("/dashboard")
def dashboard():
    if "username" not in session:
        return redirect(url_for("main.login"))

    return render_template(
        "dashboard.html",
        username=session["username"]
    )


# Menu Page
@main.route("/menu")
def menu():
    if "username" not in session:
        return redirect(url_for("main.login"))

    food_items = [
        {"name": "Pizza", "price": 250},
        {"name": "Burger", "price": 120},
        {"name": "Pasta", "price": 180},
        {"name": "Sandwich", "price": 100},
        {"name": "Fried Rice", "price": 150},
        {"name": "Biryani", "price": 200}
    ]

    return render_template("menu.html", food_items=food_items)


# Logout Page
@main.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("main.index"))