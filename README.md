# ✦ TaskFlow – Smart Task Management System

A full-stack task management web app built with **Flask**, **PostgreSQL**, **WebSockets**, **Pandas/NumPy**, and a clean dark-themed frontend.

---

## Features

| Area | What's included |
|---|---|
| **Auth** | Register, Login, Logout (session-based) |
| **REST API** | Add / Update / Delete / Get Tasks with filters |
| **PostgreSQL** | Normalised `users` + `tasks` tables with FK constraints |
| **Analytics** | Pandas & NumPy – total, completed, pending, in-progress, completion % |
| **WebSockets** | Live analytics push + real-time task notifications via Socket.IO |
| **Frontend** | Responsive dark UI – task list, add form, analytics bar, edit modal |

---

## Project Structure

```
task_manager/
├── app.py                 # Flask application (routes, APIs, WebSocket events)
├── requirements.txt       # Python dependencies
├── schema.sql             # PostgreSQL schema
├── .env.example           # Environment variable template
├── templates/
│   ├── login.html
│   ├── register.html
│   └── dashboard.html
└── static/
    ├── css/
    │   ├── auth.css
    │   └── dashboard.css
    └── js/
        └── dashboard.js
```

---

## Setup Instructions

### 1. Prerequisites
- Python 3.10+
- PostgreSQL 14+

### 2. Clone & create virtual environment
```bash
git clone https://github.com/your-username/task-manager.git
cd task-manager

python -m venv venv
# macOS/Linux
source venv/bin/activate
# Windows
venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment
```bash
cp .env.example .env
# Edit .env with your PostgreSQL credentials and a random SECRET_KEY
```

### 5. Create the PostgreSQL database
```bash
psql -U postgres
```
```sql
CREATE DATABASE taskdb;
\q
```

Apply the schema:
```bash
psql -U postgres -d taskdb -f schema.sql
```

> Alternatively, the app auto-creates tables on first run via `init_db()`.

### 6. Run the application
```bash
python app.py
```

Open **http://localhost:5000** in your browser.

---

## API Reference

### Auth
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/login`    | Login |
| POST | `/api/auth/logout`   | Logout |

### Tasks
| Method | Endpoint | Description |
|---|---|---|
| GET    | `/api/tasks`           | Get all tasks (supports `?status=` & `?priority=` filters) |
| POST   | `/api/tasks`           | Create task |
| PUT    | `/api/tasks/<id>`      | Update task |
| DELETE | `/api/tasks/<id>`      | Delete task |

### Analytics
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/analytics` | Get stats (Pandas/NumPy computed) |

#### Task payload
```json
{
  "title":       "Fix login bug",
  "description": "Session cookie not persisting",
  "priority":    "high",
  "status":      "pending"
}
```
`priority` → `low | medium | high`  
`status`   → `pending | in_progress | completed`

---

## WebSocket Events

| Event (server → client) | Payload |
|---|---|
| `connected`        | `{ message }` |
| `task_added`       | task object |
| `task_updated`     | task object |
| `task_deleted`     | `{ id }` |
| `analytics_update` | stats object |

| Event (client → server) | Description |
|---|---|
| `request_analytics` | Trigger analytics push |

---

## Tech Stack

- **Backend**: Python 3, Flask, Flask-SocketIO, Eventlet
- **Database**: PostgreSQL, psycopg2
- **Analytics**: Pandas, NumPy
- **Frontend**: Vanilla HTML/CSS/JS, Socket.IO client
- **Real-time**: WebSockets via Flask-SocketIO
