
import os
import sqlite3
from datetime import datetime
from flask import (
    Flask, request, redirect, session,
    jsonify, render_template_string
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY", "change-this-secret-key"
)

DB = os.environ.get("DATABASE_PATH", "educonnect.db")
TEACHER_CODE = os.environ.get("TEACHER_CODE", "EDU2026")


# DATABASE
def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def setup():
    db = connect()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS announcements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        teacher TEXT,
        title TEXT,
        message TEXT,
        date TEXT
    );

    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender TEXT,
        receiver TEXT,
        message TEXT,
        date TEXT
    );
    """)
    db.commit()
    db.close()


setup()


# WEBSITE DESIGN
HTML = """
<!DOCTYPE html>
<html>
<head>
<title>EduConnect</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body {
    margin: 0;
    font-family: Arial;
    background: #eef3f9;
    color: #222;
}
header {
    background: #173f82;
    color: white;
    padding: 22px;
    text-align: center;
}
nav {
    background: #102e60;
    padding: 15px;
    text-align: center;
}
nav a {
    color: white;
    margin: 8px;
    text-decoration: none;
}
.container {
    max-width: 750px;
    margin: 20px auto;
    padding: 15px;
}
.card {
    background: white;
    padding: 20px;
    margin-bottom: 15px;
    border-radius: 12px;
    box-shadow: 0 2px 8px #ccd2dc;
}
input, textarea, select {
    width: 100%;
    padding: 12px;
    margin: 8px 0;
    box-sizing: border-box;
    border: 1px solid #bbb;
    border-radius: 7px;
}
button {
    background: #1763c6;
    color: white;
    border: none;
    padding: 12px 20px;
    border-radius: 7px;
    cursor: pointer;
}
.message {
    background: #e4efff;
    padding: 12px;
    border-radius: 8px;
    margin: 8px 0;
}
.error { color: red; }
</style>
</head>
<body>
<header>
<h1>🎓 EduConnect</h1>
<p>Connecting Students and Teachers</p>
</header>

<nav>
{% if username %}
<a href="/">Home</a>
<a href="/chat">Live Chat</a>
<a href="/assistant">AI Assistant</a>
<a href="/logout">Logout</a>
{% else %}
<a href="/login">Login</a>
<a href="/register">Register</a>
{% endif %}
</nav>

<div class="container">
{{ content|safe }}
</div>
</body>
</html>
"""


def page(content, **data):
    return render_template_string(
        HTML,
        content=render_template_string(content, **data),
        username=session.get("username")
    )


def login_required():
    return "username" in session


# HOME PAGE
@app.route("/")
def home():
    if not login_required():
        return redirect("/login")

    db = connect()
    announcements = db.execute(
        "SELECT * FROM announcements ORDER BY id DESC"
    ).fetchall()

    users = db.execute(
        "SELECT username, role FROM users WHERE username != ?",
        (session["username"],)
    ).fetchall()
    db.close()

    content = """
    <div class="card">
    <h2>Welcome, {{ username }}!</h2>
    <p>Your role: {{ role }}</p>
    </div>

    {% if role == "teacher" %}
    <div class="card">
    <h2>📢 Publish Announcement</h2>
    <form method="POST" action="/announce">
    <input name="title" placeholder="Announcement title" required>
    <textarea name="message" placeholder="Write announcement" required></textarea>
    <button>Publish</button>
    </form>
    </div>
    {% endif %}

    <div class="card">
    <h2>📚 Educational News and Announcements</h2>
    {% for a in announcements %}
    <div class="message">
    <h3>{{ a['title'] }}</h3>
    <p>{{ a['message'] }}</p>
    <small>By {{ a['teacher'] }} — {{ a['date'] }}</small>
    </div>
    {% else %}
    <p>No announcements yet.</p>
    {% endfor %}
    </div>

    <div class="card">
    <h2>👥 Members</h2>
    {% for u in users %}
    <p>{{ u['username'] }} — {{ u['role'] }}</p>
    {% endfor %}
    </div>
    """

    return page(
        content,
        username=session["username"],
        role=session["role"],
        announcements=announcements,
        users=users
    )


# REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        role = request.form["role"]
        code = request.form.get("teacher_code", "")

        if len(username) < 3 or len(password) < 6:
            return "Username must be 3 characters and password 6 characters minimum."

        if role not in ("student", "teacher"):
            return "Invalid account type."

        if role == "teacher" and code != TEACHER_CODE:
            return "Incorrect teacher code."

        db = connect()
        try:
            db.execute(
                "INSERT INTO users (username,password,role) VALUES (?,?,?)",
                (username, generate_password_hash(password), role)
            )
            db.commit()
        except sqlite3.IntegrityError:
            db.close()
            return "Username already exists."

        db.close()
        return redirect("/login")

    content = """
    <div class="card">
    <h2>Create EduConnect Account</h2>
    <form method="POST">
    <input name="username" placeholder="Username" required>
    <input name="password" type="password" placeholder="Password (6 characters minimum)" required>
    <select name="role" id="role" onchange="showCode()">
    <option value="student">Student</option>
    <option value="teacher">Teacher</option>
    </select>
    <div id="code" style="display:none">
    <input name="teacher_code" placeholder="Teacher registration code">
    </div>
    <button>Create Account</button>
    </form>
    </div>
    <script>
    function showCode() {
        document.getElementById("code").style.display =
        document.getElementById("role").value === "teacher"
        ? "block" : "none";
    }
    </script>
    """
    return page(content)


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        db = connect()
        user = db.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()
        db.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["username"] = user["username"]
            session["role"] = user["role"]
            return redirect("/")

        return "Incorrect username or password."

    content = """
    <div class="card">
    <h2>Login to EduConnect</h2>
    <form method="POST">
    <input name="username" placeholder="Username" required>
    <input name="password" type="password" placeholder="Password" required>
    <button>Login</button>
    </form>
    <p>New member? <a href="/register">Register here</a></p>
    </div>
    """
    return page(content)


# LOGOUT
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# TEACHER ANNOUNCEMENTS
@app.route("/announce", methods=["POST"])
def announce():
    if not login_required() or session["role"] != "teacher":
        return redirect("/login")

    title = request.form["title"].strip()
    message = request.form["message"].strip()

    if not title or not message:
        return redirect("/")

    db = connect()
    db.execute(
        "INSERT INTO announcements (teacher,title,message,date) VALUES (?,?,?,?)",
        (
            session["username"],
            title,
            message,
            datetime.now().strftime("%d %b %Y %H:%M")
        )
    )
    db.commit()
    db.close()

    return redirect("/")


# CHAT PAGE
@app.route("/chat")
def chat():
    if not login_required():
        return redirect("/login")

    db = connect()
    users = db.execute(
        "SELECT username FROM users WHERE username != ?",
        (session["username"],)
    ).fetchall()
    db.close()

    content = """
    <div class="card">
    <h2>💬 Live Chat</h2>
    <select id="receiver">
    <option value="">Select a member</option>
    {% for u in users %}
    <option value="{{ u['username'] }}">{{ u['username'] }}</option>
    {% endfor %}
    </select>

    <div id="messages" style="height:300px;overflow-y:auto"></div>

    <input id="message" placeholder="Write a message">
    <button onclick="sendMessage()">Send</button>
    </div>

    <script>
    async function loadMessages() {
        let receiver = document.getElementById("receiver").value;
        if (!receiver) return;

        let response = await fetch(
            "/get_messages/" + encodeURIComponent(receiver)
        );
        let data = await response.json();

        let box = document.getElementById("messages");
        box.innerHTML = "";

        data.forEach(m => {
            let div = document.createElement("div");
            div.className = "message";
            let sender = document.createElement("b");
            sender.textContent = m.sender + ": ";
            let msg = document.createElement("span");
            msg.textContent = m.message;
            div.appendChild(sender);
            div.appendChild(msg);
            box.appendChild(div);
        });
        box.scrollTop = box.scrollHeight;
    }

    async function sendMessage() {
        let receiver = document.getElementById("receiver").value;
        let input = document.getElementById("message");
        let message = input.value.trim();

        if (!receiver || !message) {
            alert("Choose a member and enter a message.");
            return;
        }

        let response = await fetch("/send_message", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({receiver, message})
        });

        if (response.ok) {
            input.value = "";
            loadMessages();
        } else {
            alert("Message could not be sent.");
        }
    }

    document.getElementById("receiver")
        .addEventListener("change", loadMessages);

    setInterval(loadMessages, 3000);
    </script>
    """
    return page(content, users=users)


# SEND MESSAGE
@app.route("/send_message", methods=["POST"])
def send_message():
    if not login_required():
        return jsonify({"error": "Login required"}), 401

    data = request.get_json(silent=True) or {}
    receiver = data.get("receiver", "").strip()
    message = data.get("message", "").strip()

    if not receiver or not message or len(message) > 2000:
        return jsonify({"error": "Invalid message"}), 400

    db = connect()
    exists = db.execute(
        "SELECT username FROM users WHERE username=?",
        (receiver,)
    ).fetchone()

    if not exists or receiver == session["username"]:
        db.close()
        return jsonify({"error": "Invalid receiver"}), 400

    db.execute(
        "INSERT INTO messages (sender,receiver,message,date) VALUES (?,?,?,?)",
        (
            session["username"],
            receiver,
            message,
            datetime.now().strftime("%H:%M")
        )
    )
    db.commit()
    db.close()

    return jsonify({"success": True})


# GET MESSAGES
@app.route("/get_messages/<receiver>")
def get_messages(receiver):
    if not login_required():
        return jsonify({"error": "Login required"}), 401

    db = connect()
    messages = db.execute("""
        SELECT sender,message,date FROM messages
        WHERE (sender=? AND receiver=?)
        OR (sender=? AND receiver=?)
        ORDER BY id
    """, (
        session["username"], receiver,
        receiver, session["username"]
    )).fetchall()
    db.close()

    return jsonify([
        dict(m) for m in messages
    ])


# STUDY ASSISTANT
@app.route("/assistant", methods=["GET", "POST"])
def assistant():
    if not login_required():
        return redirect("/login")

    answer = ""

    if request.method == "POST":
        question = request.form.get("question", "").strip()
        q = question.lower()

        if not question:
            answer = "Please enter a question."
        elif "math" in q:
            answer = "Mathematics is the study of numbers, shapes and patterns. Send me a specific maths problem."
        elif "science" in q:
            answer = "Science studies the natural world. Its main branches include biology, chemistry and physics."
        elif "history" in q:
            answer = "History is the study of past events, people and societies. Which topic interests you?"
        elif "english" in q:
            answer = "I can help you learn English grammar, spelling, vocabulary and writing."
        elif "computer" in q:
            answer = "Computer studies teaches programming, computer systems and digital technology."
        else:
            answer = "Welcome to EduConnect Study Assistant! Ask me about mathematics, science, English, history or computer studies."

    content = """
    <div class="card">
    <h2>🤖 AI Study Assistant</h2>
    <p>Ask an educational question below.</p>
    <form method="POST">
    <textarea name="question" rows="4" placeholder="Type your question..." required></textarea>
    <button>Ask Question</button>
    </form>
    {% if answer %}
    <div class="message">
    <h3>Study Assistant</h3>
    <p>{{ answer }}</p>
    </div>
    {% endif %}
    </div>
    """
    return page(content, answer=answer)


# SERVER
@app.route("/health")
def health():
    return jsonify({"status": "EduConnect is running"})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
)
