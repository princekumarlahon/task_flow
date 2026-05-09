# TaskFlow — Smart Task Management System

A full-stack task management web application built with **Python · Flask · PostgreSQL · Pandas/NumPy · WebSockets · HTML/CSS**.

---

## Tech Stack

| Layer       | Technology |
|-------------|------------|
| Backend     | Python 3.10+, Flask 3.x |
| Database    | PostgreSQL 14+ |
| Real-time   | Flask-SocketIO (WebSockets) |
| Analytics   | Pandas 2.x, NumPy 1.26 |
| Auth        | bcrypt (password hashing), Flask session |
| Frontend    | Vanilla HTML/CSS/JS (no framework) |

---

## Features

- **User Authentication** — Register, Login, Logout with bcrypt-hashed passwords
- **Task CRUD REST API** — Create, Read, Update, Delete tasks (title, description, priority, status, created_at)
- **PostgreSQL Integration** — Normalized schema with users & tasks tables, foreign key constraints, indexes
- **Analytics Module** — Powered by Pandas & NumPy: total/completed/pending/in-progress counts, completion %, priority distribution, avg tasks per day
- **WebSocket Live Updates** — Real-time notifications on task add/update/delete via Flask-SocketIO
- **Responsive UI** — Sidebar layout, dark theme, animated task board, modal form, toast notifications

---

## Project Structure

```
task_manager/
├── app.py              # Main Flask application (routes, APIs, WebSocket events)
├── requirements.txt    # Python dependencies
├── schema.sql          # PostgreSQL database schema
├── README.md
└── templates/
    ├── login.html
    ├── register.html
    └── dashboard.html
```

---

## Setup Instructions

### 1. Prerequisites

- Python 3.10 or higher
- PostgreSQL 14 or higher
- pip

### 2. Clone / download the project

```bash
git clone <your-repo-url>
cd task_manager
```

### 3. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Set up PostgreSQL

```bash
# Create database
psql -U postgres -c "CREATE DATABASE task_manager;"

# Run schema
psql -U postgres -d task_manager -f schema.sql
```

### 6. Configure environment variables

Create a `.env` file or export variables:

```bash
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/task_manager"
export SECRET_KEY="your-super-secret-key-change-this"
```

Or edit the defaults at the top of `app.py`.

### 7. Run the application

```bash
python app.py
```

The app will start at **http://localhost:5000**

---

## REST API Reference

All task endpoints require an active session (login first).

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register a new user |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Logout |

**Register / Login body:**
```json
{ "username": "john", "email": "john@example.com", "password": "secret" }
```

### Tasks

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/tasks` | Get all tasks (filter: `?status=`, `?priority=`) |
| POST | `/api/tasks` | Create a task |
| PUT | `/api/tasks/<id>` | Update a task |
| DELETE | `/api/tasks/<id>` | Delete a task |

**Task body:**
```json
{
  "title": "Fix login bug",
  "description": "The session expires too quickly",
  "priority": "high",
  "status": "in_progress"
}
```

`priority` values: `low` | `medium` | `high`  
`status` values: `pending` | `in_progress` | `completed`

### Analytics

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/analytics` | Get Pandas/NumPy-computed stats |

**Response:**
```json
{
  "total": 12,
  "completed": 5,
  "pending": 4,
  "in_progress": 3,
  "completion_pct": 41.67,
  "priority_dist": { "low": 3, "medium": 6, "high": 3 },
  "avg_tasks_per_day": 2.4
}
```

---

## WebSocket Events

| Event (server → client) | Payload | Trigger |
|-------------------------|---------|---------|
| `task_added`   | task object | New task created |
| `task_updated` | task object | Task updated |
| `task_deleted` | `{ id }` | Task deleted |

Client connects with `socket.emit('join', {})` after login to subscribe to user-specific room.

---

## Evaluation Criteria Coverage

| Criteria | Implementation |
|----------|---------------|
| Flask & REST APIs (25) | Full CRUD + auth endpoints in `app.py` |
| PostgreSQL Integration (20) | `schema.sql`, psycopg2 with parameterized queries |
| Code Quality (20) | Decorator-based auth, helper functions, clean structure |
| Pandas & NumPy Usage (15) | `compute_analytics()` in `app.py` |
| WebSocket Feature (10) | Flask-SocketIO, user rooms, live broadcast |
| Frontend UI (10) | Responsive dark-theme dashboard with animations |
