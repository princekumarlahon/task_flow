"""
Smart Task Management System
Flask + PostgreSQL + WebSockets + Pandas/NumPy
"""

import os
import json
from datetime import datetime, timezone
from functools import wraps

from flask import Flask, request, jsonify, session, render_template, redirect, url_for
from flask_socketio import SocketIO, emit, join_room, leave_room
import psycopg2
from psycopg2.extras import RealDictCursor
import bcrypt
import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# App & SocketIO setup
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-prod")

socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/task_manager"
)


def get_db():
    """Return a fresh psycopg2 connection."""
    conn = psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)
    conn.autocommit = False
    return conn


def serialize_task(task: dict) -> dict:
    """Convert datetime fields to ISO strings for JSON serialization."""
    result = dict(task)
    for key, val in result.items():
        if isinstance(val, datetime):
            result[key] = val.isoformat()
    return result


def init_db():
    """Create tables if they don't exist."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id          SERIAL PRIMARY KEY,
            username    VARCHAR(80)  UNIQUE NOT NULL,
            email       VARCHAR(120) UNIQUE NOT NULL,
            password    TEXT         NOT NULL,
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id          SERIAL PRIMARY KEY,
            user_id     INTEGER      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title       VARCHAR(200) NOT NULL,
            description TEXT,
            priority    VARCHAR(10)  NOT NULL DEFAULT 'medium'
                            CHECK (priority IN ('low','medium','high')),
            status      VARCHAR(20)  NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending','in_progress','completed')),
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        );
    """)
    conn.commit()
    cur.close()
    conn.close()


# ---------------------------------------------------------------------------
# Auth decorator
# ---------------------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            if request.is_json:
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("login_page"))
        return f(*args, **kwargs)
    return decorated


# ---------------------------------------------------------------------------
# Analytics helper  (Pandas + NumPy)
# ---------------------------------------------------------------------------
def compute_analytics(user_id: int) -> dict:
    """Return task statistics using Pandas & NumPy."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT status, priority, created_at FROM tasks WHERE user_id = %s",
        (user_id,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    if not rows:
        return {
            "total": 0,
            "completed": 0,
            "pending": 0,
            "in_progress": 0,
            "completion_pct": 0.0,
            "priority_dist": {"low": 0, "medium": 0, "high": 0},
            "avg_tasks_per_day": 0.0,
        }

    df = pd.DataFrame(rows)
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True)

    total       = int(len(df))
    completed   = int((df["status"] == "completed").sum())
    pending     = int((df["status"] == "pending").sum())
    in_progress = int((df["status"] == "in_progress").sum())

    # NumPy: completion percentage rounded to 2 decimals
    completion_pct = float(np.round((completed / total) * 100, 2)) if total else 0.0

    # Priority distribution
    priority_dist = df["priority"].value_counts().reindex(
        ["low", "medium", "high"], fill_value=0
    ).to_dict()
    priority_dist = {k: int(v) for k, v in priority_dist.items()}

    # Average tasks created per calendar day
    day_counts = df.groupby(df["created_at"].dt.date).size()
    avg_tasks_per_day = float(np.round(day_counts.mean(), 2)) if len(day_counts) else 0.0

    return {
        "total": total,
        "completed": completed,
        "pending": pending,
        "in_progress": in_progress,
        "completion_pct": completion_pct,
        "priority_dist": priority_dist,
        "avg_tasks_per_day": avg_tasks_per_day,
    }


# ---------------------------------------------------------------------------
# Page routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login_page"))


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


# ---------------------------------------------------------------------------
# Auth API
# ---------------------------------------------------------------------------
@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email    = (data.get("email")    or "").strip().lower()
    password = (data.get("password") or "")

    if not (username and email and password):
        return jsonify({"error": "All fields are required"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s) RETURNING id",
            (username, email, hashed)
        )
        user_id = cur.fetchone()["id"]
        conn.commit()
        cur.close()
        conn.close()
    except psycopg2.errors.UniqueViolation:
        return jsonify({"error": "Username or email already exists"}), 409

    session["user_id"]  = user_id
    session["username"] = username
    return jsonify({"message": "Registered successfully", "user_id": user_id}), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data     = request.get_json(silent=True) or {}
    email    = (data.get("email")    or "").strip().lower()
    password = (data.get("password") or "")

    if not (email and password):
        return jsonify({"error": "Email and password required"}), 400

    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT id, username, password FROM users WHERE email = %s", (email,))
    user = cur.fetchone()
    cur.close()
    conn.close()

    if not user or not bcrypt.checkpw(password.encode(), user["password"].encode()):
        return jsonify({"error": "Invalid credentials"}), 401

    session["user_id"]  = user["id"]
    session["username"] = user["username"]
    return jsonify({"message": "Logged in", "username": user["username"]}), 200


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"}), 200


# ---------------------------------------------------------------------------
# Task CRUD API
# ---------------------------------------------------------------------------
@app.route("/api/tasks", methods=["GET"])
@login_required
def get_tasks():
    user_id = session["user_id"]
    status   = request.args.get("status")
    priority = request.args.get("priority")

    query  = "SELECT * FROM tasks WHERE user_id = %s"
    params = [user_id]

    if status:
        query  += " AND status = %s"
        params.append(status)
    if priority:
        query  += " AND priority = %s"
        params.append(priority)

    query += " ORDER BY created_at DESC"

    conn = get_db()
    cur  = conn.cursor()
    cur.execute(query, params)
    tasks = cur.fetchall()
    cur.close()
    conn.close()

    return jsonify([dict(t) for t in tasks]), 200


@app.route("/api/tasks", methods=["POST"])
@login_required
def add_task():
    data     = request.get_json(silent=True) or {}
    title    = (data.get("title")       or "").strip()
    desc     = (data.get("description") or "").strip()
    priority = (data.get("priority")    or "medium").strip().lower()
    status   = (data.get("status")      or "pending").strip().lower()

    if not title:
        return jsonify({"error": "Title is required"}), 400
    if priority not in ("low", "medium", "high"):
        return jsonify({"error": "Invalid priority"}), 400
    if status not in ("pending", "in_progress", "completed"):
        return jsonify({"error": "Invalid status"}), 400

    conn = get_db()
    cur  = conn.cursor()
    cur.execute(
        """INSERT INTO tasks (user_id, title, description, priority, status)
           VALUES (%s, %s, %s, %s, %s) RETURNING *""",
        (session["user_id"], title, desc, priority, status)
    )
    task = dict(cur.fetchone())
    conn.commit()
    cur.close()
    conn.close()

    # Broadcast via WebSocket
    socketio.emit("task_added", serialize_task(task), room=f"user_{session['user_id']}")
    return jsonify(task), 201


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
@login_required
def update_task(task_id):
    data     = request.get_json(silent=True) or {}
    user_id  = session["user_id"]

    # Fetch existing
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = %s AND user_id = %s", (task_id, user_id))
    existing = cur.fetchone()
    if not existing:
        cur.close(); conn.close()
        return jsonify({"error": "Task not found"}), 404

    title    = (data.get("title",       existing["title"])      or "").strip() or existing["title"]
    desc     = data.get("description",  existing["description"])
    priority = (data.get("priority",    existing["priority"])   or "medium").lower()
    status   = (data.get("status",      existing["status"])     or "pending").lower()

    if priority not in ("low", "medium", "high"):
        return jsonify({"error": "Invalid priority"}), 400
    if status not in ("pending", "in_progress", "completed"):
        return jsonify({"error": "Invalid status"}), 400

    cur.execute(
        """UPDATE tasks
           SET title=%s, description=%s, priority=%s, status=%s, updated_at=NOW()
           WHERE id=%s AND user_id=%s RETURNING *""",
        (title, desc, priority, status, task_id, user_id)
    )
    task = dict(cur.fetchone())
    conn.commit()
    cur.close()
    conn.close()

    socketio.emit("task_updated", serialize_task(task), room=f"user_{user_id}")
    return jsonify(task), 200


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
@login_required
def delete_task(task_id):
    user_id = session["user_id"]
    conn = get_db()
    cur  = conn.cursor()
    cur.execute(
        "DELETE FROM tasks WHERE id=%s AND user_id=%s RETURNING id",
        (task_id, user_id)
    )
    deleted = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    if not deleted:
        return jsonify({"error": "Task not found"}), 404

    socketio.emit("task_deleted", {"id": task_id}, room=f"user_{user_id}")
    return jsonify({"message": "Task deleted"}), 200


# ---------------------------------------------------------------------------
# Analytics API
# ---------------------------------------------------------------------------
@app.route("/api/analytics", methods=["GET"])
@login_required
def analytics():
    data = compute_analytics(session["user_id"])
    return jsonify(data), 200


# ---------------------------------------------------------------------------
# WebSocket events
# ---------------------------------------------------------------------------
@socketio.on("join")
def on_join(data):
    if "user_id" in session:
        room = f"user_{session['user_id']}"
        join_room(room)
        emit("status", {"message": f"Joined room {room}"})


@socketio.on("leave")
def on_leave(data):
    if "user_id" in session:
        room = f"user_{session['user_id']}"
        leave_room(room)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    init_db()
    socketio.run(app, debug=True, host="0.0.0.0", port=5000)
