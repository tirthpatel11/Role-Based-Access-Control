# Role-Based Access Control (RBAC) System

A complete RBAC system built with **Django**, **Django REST Framework**, and a **Streamlit** frontend dashboard.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Setup Instructions](#setup-instructions)
3. [Running the Application](#running-the-application)
4. [API Endpoints](#api-endpoints)
5. [Example Workflow](#example-workflow)
6. [Running Tests](#running-tests)
7. [Project Structure](#project-structure)
8. [Assumptions](#assumptions)

---

## Architecture Overview

### Database Schema

```
┌────────────┐       M2M        ┌────────────┐       M2M        ┌────────────────┐
│ Permission │◄────────────────►│    Role     │◄────────────────►│     User       │
├────────────┤                  ├────────────┤                  ├────────────────┤
│ id (PK)    │                  │ id (PK)    │                  │ id (PK)        │
│ name       │                  │ name       │                  │ username       │
│ created_at │                  │ created_at │                  │ email          │
└────────────┘                  └────────────┘                  │ password       │
                                                                │ roles (M2M)    │
                                                                └────────────────┘
```

- **Permission** — The smallest unit of access (e.g. `read_article`, `delete_user`). Each permission has a unique `name`.
- **Role** — A named group of permissions (e.g. `Editor` has `read_article` + `write_article`). Linked to permissions via a many-to-many relationship.
- **User** — Extends Django's `AbstractUser`. Linked to roles via a many-to-many relationship.

### How Permission Checks Work

A user's effective permissions are the **union of all permissions across all their assigned roles**. The check is performed in a single database query:

```python
Permission.objects.filter(name=name, roles__users=self).exists()
```

This traverses `User → Roles → Permissions` efficiently without loading objects into memory.

### Tech Stack

| Layer    | Technology                  |
|----------|-----------------------------|
| Backend  | Django 4.2 + DRF 3.16       |
| Database | SQLite (default)            |
| Frontend | Streamlit 1.50              |

### Component Diagram

```
┌──────────────────┐         HTTP/JSON        ┌──────────────────────┐
│  Streamlit UI    │  ◄──────────────────────► │  Django REST API     │
│  (port 8501)     │                           │  (port 8000)         │
└──────────────────┘                           ├──────────────────────┤
                                               │  PermissionViewSet   │
                                               │  RoleViewSet         │
                                               │  UserViewSet         │
                                               │  check_permission()  │
                                               ├──────────────────────┤
                                               │  SQLite Database     │
                                               └──────────────────────┘
```

---

## Setup Instructions

### Prerequisites

- Python 3.9+

### Installation

```bash
# 1. Clone or navigate to the project directory
cd "Software Egnineer Intern"

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate        # macOS/Linux
# venv\Scripts\activate          # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Apply database migrations
python manage.py migrate
```

---

## Running the Application

You need **two terminals** — one for the backend, one for the frontend.

**Terminal 1 — Django API Server:**

```bash
source venv/bin/activate
python manage.py runserver
```

The API is available at `http://127.0.0.1:8000/api/`.

**Terminal 2 — Streamlit Dashboard:**

```bash
source venv/bin/activate
streamlit run frontend.py --server.headless true
```

The dashboard is available at `http://localhost:8501`.

---

## API Endpoints

### Permissions (CRUD)

| Method              | Endpoint                  | Description                    |
|---------------------|---------------------------|--------------------------------|
| GET                 | `/api/permissions/`       | List all permissions           |
| POST                | `/api/permissions/`       | Create a new permission        |
| GET                 | `/api/permissions/{id}/`  | Retrieve a permission          |
| PUT / PATCH         | `/api/permissions/{id}/`  | Update a permission            |
| DELETE              | `/api/permissions/{id}/`  | Delete a permission            |

### Roles (CRUD)

| Method              | Endpoint                  | Description                    |
|---------------------|---------------------------|--------------------------------|
| GET                 | `/api/roles/`             | List all roles                 |
| POST                | `/api/roles/`             | Create a role (with `permission_ids`) |
| GET                 | `/api/roles/{id}/`        | Retrieve a role                |
| PUT / PATCH         | `/api/roles/{id}/`        | Update a role                  |
| DELETE              | `/api/roles/{id}/`        | Delete a role                  |

### Users (CRUD + Actions)

| Method              | Endpoint                           | Description                         |
|---------------------|------------------------------------|-------------------------------------|
| GET                 | `/api/users/`                      | List all users                      |
| POST                | `/api/users/`                      | Create a user (with `role_ids`)     |
| GET                 | `/api/users/{id}/`                 | Retrieve a user                     |
| PUT / PATCH         | `/api/users/{id}/`                 | Update a user                       |
| DELETE              | `/api/users/{id}/`                 | Delete a user                       |
| POST                | `/api/users/{id}/assign-roles/`    | Assign roles to a user              |
| GET                 | `/api/users/{id}/permissions/`     | List all effective permissions      |

### Permission Check

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/check-permission/?user_id=1&permission_name=edit_article` | Returns `true`/`false` |

**Response format:**

```json
{
    "user_id": 1,
    "permission": "edit_article",
    "has_permission": true
}
```

---

## Example Workflow

```bash
# 1. Create permissions
curl -X POST http://localhost:8000/api/permissions/ \
  -H "Content-Type: application/json" \
  -d '{"name": "read_article"}'

curl -X POST http://localhost:8000/api/permissions/ \
  -H "Content-Type: application/json" \
  -d '{"name": "write_article"}'

# 2. Create a role with those permissions
curl -X POST http://localhost:8000/api/roles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Editor", "permission_ids": [1, 2]}'

# 3. Create a user with that role
curl -X POST http://localhost:8000/api/users/ \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "securepass1", "role_ids": [1]}'

# 4. Check if the user has a permission
curl "http://localhost:8000/api/check-permission/?user_id=1&permission_name=write_article"
# → {"user_id": 1, "permission": "write_article", "has_permission": true}
```

---

## Running Tests

```bash
source venv/bin/activate
python manage.py test rbac -v 2
```

There are **19 tests** covering:

- Model-level permission logic (`has_rbac_permission`, `get_all_permissions_flat`)
- Full CRUD for permissions, roles, and users
- Role assignment to users
- The `check-permission` endpoint (valid, invalid, missing params)

---

## Project Structure

```
├── manage.py                   # Django management script
├── requirements.txt            # Python dependencies
├── frontend.py                 # Streamlit dashboard
├── db.sqlite3                  # SQLite database (auto-generated)
├── rbac_project/
│   ├── settings.py             # Django settings (REST_FRAMEWORK, AUTH_USER_MODEL)
│   ├── urls.py                 # Root URL config (api/ and admin/)
│   └── wsgi.py
├── rbac/
│   ├── models.py               # Permission, Role, User models
│   ├── serializers.py          # DRF serializers
│   ├── views.py                # ViewSets + check_permission endpoint
│   ├── urls.py                 # Router-based URL wiring
│   ├── admin.py                # Django admin configuration
│   ├── tests.py                # 19 unit tests
│   └── migrations/
└── venv/                       # Virtual environment (not committed)
```

---

## Assumptions

1. **Custom User model** — The project uses a custom `User` model (extending `AbstractUser`) set via `AUTH_USER_MODEL = "rbac.User"`. This is a deliberate design choice so that the `roles` M2M lives directly on the User model rather than in a separate profile table.

2. **SQLite for simplicity** — SQLite is used as the database. For production, this can be swapped to PostgreSQL or MySQL by changing `DATABASES` in `settings.py`. No code changes are needed.

3. **No authentication on API endpoints** — The API endpoints are open (no login required) to keep the focus on the RBAC logic itself. In a real system, you would add DRF's authentication and permission classes.

4. **Permissions are flat, not hierarchical** — Permissions do not inherit from one another. A user's effective permissions are simply the union of all permissions across all their assigned roles.

5. **Role assignment replaces, not appends** — The `assign-roles` endpoint sets the user's roles to exactly the list provided (replacing any existing roles). This is a deliberate design choice for clarity — to add a role without removing others, include the existing role IDs in the request.

6. **Passwords are hashed** — User creation uses Django's `set_password()` to properly hash passwords rather than storing them in plaintext.

7. **Pagination is enabled** — DRF's `PageNumberPagination` is configured with a page size of 20.
