from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.secret_key = "supersecretkey"

# ---------- DATABASE ----------
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        voted INTEGER DEFAULT 0
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS votes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        candidate TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        action TEXT,
        timestamp TEXT
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ---------- LOG FUNCTION ----------
def log_action(user, action):
    conn = get_db()
    conn.execute(
        "INSERT INTO logs (username, action, timestamp) VALUES (?, ?, ?)",
        (user, action, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()

# ---------- REGISTER ----------
@app.route("/", methods=["GET", "POST"])
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])

        try:
            conn = get_db()
            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, password)
            )
            conn.commit()
            conn.close()

            flash("Registration successful!")
            return redirect("/login")

        except:
            flash("Username already exists!")

    return render_template("register.html")

# ---------- LOGIN ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username=?", (username,))
        user = cur.fetchone()

        if user and check_password_hash(user["password"], password):
            session["user"] = username
            log_action(username, "Login")
            return redirect("/vote")
        else:
            flash("Invalid username or password")

    return render_template("login.html")

# ---------- VOTE ----------
@app.route("/vote", methods=["GET", "POST"])
def vote():
    if "user" not in session:
        return redirect("/login")

    username = session["user"]

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT voted FROM users WHERE username=?", (username,))
    voted = cur.fetchone()["voted"]

    if voted == 1:
        return "You have already voted!"

    if request.method == "POST":
        candidate = request.form["candidate"]

        cur.execute(
            "INSERT INTO votes (username, candidate) VALUES (?, ?)",
            (username, candidate)
        )
        cur.execute(
            "UPDATE users SET voted=1 WHERE username=?",
            (username,)
        )
        conn.commit()

        log_action(username, f"Voted for {candidate}")
        return redirect("/result")

    return render_template("vote.html")

# ---------- RESULT ----------
@app.route("/result")
def result():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT candidate, COUNT(*) as count FROM votes GROUP BY candidate")
    data = cur.fetchall()

    return render_template("result.html", data=data)

# ---------- ADMIN (AUDIT LOGS) ----------
@app.route("/admin")
def admin():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM logs ORDER BY id DESC")
    logs = cur.fetchall()

    return render_template("admin.html", logs=logs)

# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    user = session.get("user")
    if user:
        log_action(user, "Logout")
    session.clear()
    return redirect("/login")

# ---------- RUN ----------
if __name__ == "__main__":
    app.run(debug=True, port=5001)