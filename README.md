# Task Management API

![CI](https://github.com/aayushi-sing/task-manager-api/actions/workflows/ci.yml/badge.svg)

A REST API for collaborative task management, built with **FastAPI**, **SQLAlchemy**, and **MySQL**. Features JWT authentication, role-based access control, category management, advanced filtering, and a full pytest test suite.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI 0.115 |
| Database | MySQL 8.0+ |
| ORM | SQLAlchemy 2.0 |
| Validation | Pydantic v2 |
| Authentication | JWT (python-jose) |
| Password Hashing | bcrypt (passlib) |
| Testing | pytest + httpx |
| Server | Uvicorn |

---

## Features

- **JWT Authentication** — secure registration, login, and token-based access
- **Role-Based Access Control** — three roles (Admin, Manager, Employee) with enforced permission matrix
- **Task Management** — full CRUD with priority, status, due dates, and assignment
- **Assignment Hierarchy** — Admins assign to Managers/Employees, Managers assign to Employees only
- **Category System** — dynamic categories with deletion protection when tasks reference them
- **Advanced Filtering** — filter tasks by status, priority, category, assignee, creator, due date, and free-text search
- **Pagination & Sorting** — page/limit controls with sort by created date, due date, priority, or title
- **Dashboard API** — aggregated stats (total, completed, pending, overdue, high-priority) with category breakdown
- **59 Automated Tests** — 93% statement coverage across auth, role changes, CRUD, filtering, and dashboard

---

## Permission Matrix

| Operation | Admin | Manager | Employee |
|---|---|---|---|
| View all tasks | ✅ | ✅ | ❌ |
| View assigned tasks | ✅ | ✅ | ✅ |
| Create task | ✅ | ✅ | ❌ |
| Assign task | ✅ To Managers or Employees | ✅ To Employees, when creating a task or updating one they created | ❌ |
| Edit task fields | ✅ Any task | ✅ Only tasks they created | ✅ Only status and description on tasks assigned to them |
| Update task status | ✅ Any task | ✅ Only tasks they created | ✅ Only tasks assigned to them |
| Delete task | ✅ | ❌ | ❌ |
| Manage categories | ✅ | ✅ | ❌ |
| View categories | ✅ | ✅ | ✅ |

### Roles and registration

Public registration always creates an Employee account and ignores a submitted role.
Admins can promote or demote users with `PATCH /users/{user_id}/role` and a JSON
body such as `{"role": "manager"}`. The updated role takes effect on the user's
next request. The API returns `409 Conflict` if the last Admin tries to demote
themselves. Create the first Admin with `scripts/create_admin.py` during setup.

---

## Project Structure

```
task-manager-api/
├── .github/
│   └── workflows/
│       └── ci.yml            # GitHub Actions test workflow
├── app/
│   ├── auth/
│   │   ├── dependencies.py   # JWT verification, role enforcement
│   │   └── security.py       # Password hashing, token creation
│   ├── models/
│   │   ├── user.py           # User model with role enum
│   │   ├── task.py           # Task model with priority/status enums
│   │   └── category.py       # Category model
│   ├── routers/
│   │   ├── auth.py           # /auth/register, /auth/login, /auth/me
│   │   ├── users.py          # Admin-only role changes
│   │   ├── tasks.py          # /tasks CRUD + filtering
│   │   ├── categories.py     # /categories CRUD
│   │   └── dashboard.py      # /dashboard aggregation
│   ├── schemas/
│   │   ├── user.py           # User request/response schemas
│   │   ├── task.py           # Task schemas + TaskFilter
│   │   ├── category.py       # Category schemas
│   │   └── dashboard.py      # Dashboard response schema
│   ├── config.py             # Pydantic settings (loads .env)
│   ├── database.py           # SQLAlchemy engine, session, Base
│   └── main.py               # FastAPI app, router registration
├── tests/
│   ├── conftest.py           # Fixtures, test DB setup
│   ├── test_auth.py          # 12 auth tests
│   ├── test_tasks.py         # 23 task tests
│   ├── test_categories.py    # 11 category tests
│   ├── test_dashboard.py     # 6 dashboard tests
│   └── test_users.py         # 7 role change tests
├── scripts/
│   └── create_admin.py       # Create the first Admin account
├── requirements.txt
├── .env.example              # Configuration template
└── README.md
```

---

## Setup & Installation

### Prerequisites
- Python 3.10+
- MySQL 8.0+

### 1. Clone the repository
```bash
git clone https://github.com/aayushi-sing/task-manager-api.git
cd task-manager-api
```

### 2. Create and activate virtual environment
```bash
python -m venv venv

# Mac/Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Create databases
```sql
CREATE DATABASE taskdb CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE taskdb_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 5. Configure environment
Copy `.env.example` to `.env` (`cp .env.example .env`) and fill in your values.
```env
DATABASE_URL=mysql+pymysql://root:yourpassword@localhost:3306/taskdb
TEST_DATABASE_URL=mysql+pymysql://root:yourpassword@localhost:3306/taskdb_test

SECRET_KEY=your-random-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Generate a secure secret key:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### 6. Create the first Admin

Set `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and `ADMIN_NAME` in your local `.env` or
shell environment. From the repository root, run:

```bash
python -m scripts.create_admin
```

The command also accepts `--email`, `--password`, and `--name` arguments, which
take precedence over environment variables. Use environment variables or the
local `.env` to keep the password out of your command history. The script uses
the application's password hasher and exits if the email already exists.

### 7. Run the server
```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`.
Interactive docs at `http://localhost:8000/docs`.

---

## Running Tests

```bash
pytest tests/ -v
```

Expected output: **59 passed**.

The test suite covers **93%** of statements in `app`. To generate the coverage report locally, install `pytest-cov` and run:

```bash
python -m pip install pytest-cov
pytest tests/ -v --cov=app --cov-report=term-missing
```

Run a single file:
```bash
pytest tests/test_auth.py -v
pytest tests/test_tasks.py -v
```

---

## API Reference

### Authentication

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/auth/register` | None | Register a new user |
| POST | `/auth/login` | None | Login and receive JWT |
| GET | `/auth/me` | Required | Get current user profile |

### Users

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| PATCH | `/users/{user_id}/role` | Admin only | Set a user's role to `admin`, `manager`, or `employee` |

### Tasks

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/tasks` | Admin, Manager | Create a task |
| GET | `/tasks` | Required | List tasks (with filters) |
| GET | `/tasks/{id}` | Required | Get single task |
| PUT | `/tasks/{id}` | Required | Update a task |
| DELETE | `/tasks/{id}` | Admin only | Delete a task |

**Query Parameters for `GET /tasks`:**

| Parameter | Type | Example |
|---|---|---|
| `search` | string | `?search=login` |
| `status` | enum | `?status=todo` |
| `priority` | enum | `?priority=high` |
| `category_id` | int | `?category_id=1` |
| `assigned_to_id` | int | `?assigned_to_id=3` |
| `created_by_id` | int | `?created_by_id=2` |
| `due_before` | datetime | `?due_before=2030-01-01T00:00:00` |
| `sort_by` | enum | `?sort_by=due_date` |
| `order` | enum | `?order=asc` |
| `page` | int | `?page=2` |
| `limit` | int | `?limit=20` |

### Categories

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/categories` | Admin, Manager | Create a category |
| GET | `/categories` | Required | List all categories |
| GET | `/categories/{id}` | Required | Get single category |
| PUT | `/categories/{id}` | Admin, Manager | Update a category |
| DELETE | `/categories/{id}` | Admin, Manager | Delete (blocked if tasks reference it) |

### Dashboard

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/dashboard` | Required | Get aggregated task stats |

**Response:**
```json
{
  "total_tasks": 10,
  "completed": 3,
  "pending": 6,
  "overdue": 1,
  "high_priority": 4,
  "by_category": [
    { "category_id": 1, "category_name": "Development", "task_count": 5 },
    { "category_id": null, "category_name": null, "task_count": 2 }
  ]
}
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Yes | MySQL connection string |
| `SECRET_KEY` | Yes | JWT signing key (keep secret) |
| `ALGORITHM` | No | JWT algorithm (default: HS256) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Token TTL (default: 60) |
| `TEST_DATABASE_URL` | For tests | Separate MySQL DB for pytest |

---

## Design Decisions

- **JWT authentication:** stateless tokens keep the API simple to scale and easy to test. The user and their role are loaded from the database on every request, so role changes take effect immediately.
- **Role checks as reusable dependencies:** `require_role(...)` in `app/auth/dependencies.py` is a dependency factory that gates routes by role, so unauthorized requests never reach route logic. Finer rules, such as employees seeing only assigned tasks, are enforced in the task router.
- **Categories can't be deleted while tasks use them:** deleting would orphan task data or cascade-delete tasks, so the API returns `409 Conflict` and asks the caller to reassign the tasks first.
- **Separate test database:** tests run against their own MySQL database and clean up between tests, so they never touch development data.
