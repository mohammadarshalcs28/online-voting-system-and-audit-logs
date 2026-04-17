from flask import Flask, render_template, request, redirect, session, flash
import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

load_dotenv()

app = Flask(__name__)
app.secret_key = "supersecretkey"

# ---------- DATABASE ----------
def get_db():
    conn = psycopg2.connect(os.environ.get("DATABASE_URL"))
    return conn

def init_db():
    try:
        conn = get_db()
        cur = conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(255) UNIQUE,
            password VARCHAR(255),
            voted INTEGER DEFAULT 0
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS votes (
            id SERIAL PRIMARY KEY,
            username VARCHAR(255),
            candidate VARCHAR(255)
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id SERIAL PRIMARY KEY,
            username VARCHAR(255),
            action VARCHAR(255),
            timestamp VARCHAR(255)
        )
        """)

        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error initializing database: {e}")

init_db()

# ---------- LOG FUNCTION ----------
def log_action(user, action):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO logs (username, action, timestamp) VALUES (%s, %s, %s)",
        (user, action, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    cur.close()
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
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO users (username, password) VALUES (%s, %s)",
                (username, password)
            )
            conn.commit()
            cur.close()
            conn.close()

            flash("Registration successful!")
            return redirect("/login")

        except psycopg2.IntegrityError:
            flash("Username already exists!")
            if 'conn' in locals():
                conn.rollback()
                cur.close()
                conn.close()

    return render_template("register.html")

# ---------- LOGIN ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cur.fetchone()
        cur.close()
        conn.close()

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
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute("SELECT voted FROM users WHERE username=%s", (username,))
    user_record = cur.fetchone()
    voted = user_record["voted"] if user_record else 0

    if voted == 1:
        cur.close()
        conn.close()
        return "You have already voted!"

    if request.method == "POST":
        candidate = request.form["candidate"]

        cur.execute(
            "INSERT INTO votes (username, candidate) VALUES (%s, %s)",
            (username, candidate)
        )
        cur.execute(
            "UPDATE users SET voted=1 WHERE username=%s",
            (username,)
        )
        conn.commit()
        cur.close()
        conn.close()

        log_action(username, f"Voted for {candidate}")
        return redirect("/result")

    cur.close()
    conn.close()
    return render_template("vote.html")

# ---------- RESULT ----------
@app.route("/result")
def result():
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute("SELECT candidate, COUNT(*) as count FROM votes GROUP BY candidate")
    data = cur.fetchall()
    
    cur.close()
    conn.close()

    return render_template("result.html", data=data)

# ---------- ADMIN (AUDIT LOGS) ----------
@app.route("/admin")
def admin():
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute("SELECT * FROM logs ORDER BY id DESC")
    logs = cur.fetchall()
    
    cur.close()
    conn.close()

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