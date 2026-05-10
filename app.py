from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from flask_socketio import SocketIO, emit
import psycopg2
from psycopg2.extras import RealDictCursor
import pandas as pd
import numpy as np
from functools import wraps
import hashlib
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
socketio = SocketIO(app, cors_allowed_origins="*")

def get_db():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        database=os.environ.get("DB_NAME", "taskdb"),
        user=os.environ.get("DB_USER", "postgres"),
        password=os.environ.get("DB_PASSWORD", "password"),
        port=int(os.environ.get("DB_PORT", 5432)),
        cursor_factory=RealDictCursor
    )


def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         SERIAL PRIMARY KEY,
            username   VARCHAR(80)  UNIQUE NOT NULL,
            email      VARCHAR(120) UNIQUE NOT NULL,
            password   VARCHAR(256) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          SERIAL PRIMARY KEY,
            user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title       VARCHAR(200) NOT NULL,
            description TEXT,
            priority    VARCHAR(20) NOT NULL DEFAULT 'medium'
                            CHECK (priority IN ('low','medium','high')),
            status      VARCHAR(20) NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending','in_progress','completed')),
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    cur.close()
    conn.close()


def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            if request.is_json:
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("login_page"))
        return f(*args, **kwargs)
    return decorated


def push_analytics(user_id):
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT status, priority FROM tasks WHERE user_id = %s", (user_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    if rows:
        df          = pd.DataFrame(rows, columns=["status", "priority"])
        total       = int(len(df))
        completed   = int((df["status"] == "completed").sum())
        pending     = int((df["status"] == "pending").sum())
        in_progress = int((df["status"] == "in_progress").sum())
        pct         = float(np.round(completed / total * 100, 2))
        by_priority = df["priority"].value_counts().to_dict()
    else:
        total = completed = pending = in_progress = 0
        pct         = 0.0
        by_priority = {"low": 0, "medium": 0, "high": 0}

    socketio.emit("analytics_update", {
        "total": total, "completed": completed,
        "pending": pending, "in_progress": in_progress,
        "completion_percentage": pct, "by_priority": by_priority
    })


@app.route("/")
def index():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login_page"))

@app.route("/register")
def register_page():
    return render_template("register.html")

@app.route("/login")
def login_page():
    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", username=session.get("username"))


@app.route("/api/auth/register", methods=["POST"])
def register():
    data     = request.get_json()
    username = data.get("username", "").strip()
    email    = data.get("email", "").strip()
    password = data.get("password", "")
    if not username or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (username, email, password) VALUES (%s,%s,%s) RETURNING id",
            (username, email, hash_password(password))
        )
        user_id = cur.fetchone()["id"]
        conn.commit()
        session["user_id"]  = user_id
        session["username"] = username
        return jsonify({"message": "Registered successfully", "user_id": user_id}), 201
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        return jsonify({"error": "Username or email already exists"}), 409
    finally:
        cur.close()
        conn.close()


@app.route("/api/auth/login", methods=["POST"])
def login():
    data     = request.get_json()
    username = data.get("username", "").strip()
    password = data.get("password", "")

    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cur.fetchone()
    cur.close()
    conn.close()

    if not user or user["password"] != hash_password(password):
        return jsonify({"error": "Invalid credentials"}), 401

    session["user_id"]  = user["id"]
    session["username"] = user["username"]
    return jsonify({"message": "Logged in", "username": user["username"]}), 200


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"}), 200


@app.route("/api/tasks", methods=["GET"])
@login_required
def get_tasks():
    status   = request.args.get("status")
    priority = request.args.get("priority")
    conn = get_db()
    cur  = conn.cursor()
    query  = "SELECT * FROM tasks WHERE user_id = %s"
    params = [session["user_id"]]
    if status:
        query += " AND status = %s"; params.append(status)
    if priority:
        query += " AND priority = %s"; params.append(priority)
    query += " ORDER BY created_at DESC"
    cur.execute(query, params)
    tasks = [dict(t) for t in cur.fetchall()]
    # convert datetimes to strings
    for t in tasks:
        for k in ("created_at", "updated_at"):
            if t.get(k):
                t[k] = t[k].isoformat()
    cur.close()
    conn.close()
    return jsonify(tasks), 200


@app.route("/api/tasks", methods=["POST"])
@login_required
def add_task():
    data        = request.get_json()
    title       = data.get("title", "").strip()
    description = data.get("description", "")
    priority    = data.get("priority", "medium")
    status      = data.get("status", "pending")

    if not title:
        return jsonify({"error": "Title is required"}), 400
    if priority not in ("low", "medium", "high"):
        return jsonify({"error": "Invalid priority"}), 400
    if status not in ("pending", "in_progress", "completed"):
        return jsonify({"error": "Invalid status"}), 400

    conn = get_db()
    cur  = conn.cursor()
    cur.execute(
        "INSERT INTO tasks (user_id,title,description,priority,status) VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (session["user_id"], title, description, priority, status)
    )
    task = dict(cur.fetchone())
    for k in ("created_at", "updated_at"):
        if task.get(k):
            task[k] = task[k].isoformat()
    conn.commit()
    cur.close()
    conn.close()

    socketio.emit("task_added", task)
    push_analytics(session["user_id"])
    return jsonify(task), 201


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
@login_required
def update_task(task_id):
    data = request.get_json()
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = %s AND user_id = %s", (task_id, session["user_id"]))
    task = cur.fetchone()
    if not task:
        cur.close(); conn.close()
        return jsonify({"error": "Task not found"}), 404

    title       = data.get("title",       task["title"])
    description = data.get("description", task["description"])
    priority    = data.get("priority",    task["priority"])
    status      = data.get("status",      task["status"])

    cur.execute(
        """UPDATE tasks SET title=%s, description=%s, priority=%s, status=%s,
           updated_at=CURRENT_TIMESTAMP WHERE id=%s AND user_id=%s RETURNING *""",
        (title, description, priority, status, task_id, session["user_id"])
    )
    updated = dict(cur.fetchone())
    for k in ("created_at", "updated_at"):
        if updated.get(k):
            updated[k] = updated[k].isoformat()
    conn.commit()
    cur.close()
    conn.close()

    socketio.emit("task_updated", updated)
    push_analytics(session["user_id"])
    return jsonify(updated), 200


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
@login_required
def delete_task(task_id):
    conn = get_db()
    cur  = conn.cursor()
    cur.execute(
        "DELETE FROM tasks WHERE id = %s AND user_id = %s RETURNING id",
        (task_id, session["user_id"])
    )
    deleted = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    if not deleted:
        return jsonify({"error": "Task not found"}), 404

    socketio.emit("task_deleted", {"id": task_id})
    push_analytics(session["user_id"])
    return jsonify({"message": "Task deleted", "id": task_id}), 200


@app.route("/api/analytics", methods=["GET"])
@login_required
def analytics():
    conn = get_db()
    cur  = conn.cursor()
    cur.execute(
        "SELECT status, priority, created_at FROM tasks WHERE user_id = %s",
        (session["user_id"],)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    if not rows:
        return jsonify({
            "total": 0, "completed": 0, "pending": 0, "in_progress": 0,
            "completion_percentage": 0.0, "by_priority": {}, "by_status": {}
        })

    df          = pd.DataFrame(rows, columns=["status", "priority", "created_at"])
    total       = int(len(df))
    completed   = int((df["status"] == "completed").sum())
    pending     = int((df["status"] == "pending").sum())
    in_progress = int((df["status"] == "in_progress").sum())
    pct         = float(np.round(completed / total * 100, 2))
    by_priority = df["priority"].value_counts().to_dict()
    by_status   = df["status"].value_counts().to_dict()

    return jsonify({
        "total": total, "completed": completed, "pending": pending,
        "in_progress": in_progress, "completion_percentage": pct,
        "by_priority": by_priority, "by_status": by_status
    }), 200


@socketio.on("connect")
def on_connect():
    emit("connected", {"message": "WebSocket connected"})

@socketio.on("request_analytics")
def on_request_analytics():
    if "user_id" in session:
        push_analytics(session["user_id"])


if __name__ == "__main__":
    init_db()
    socketio.run(app, debug=True, host="127.0.0.1", port=5000)
