# Sample FastAPI Repo

Small users + items API (SQLite, SQLAlchemy 2.0). Intentionally has **no auth**,
so it works as a target for "add a login feature" experiments.

## Run
    pip install -r requirements.txt
    uvicorn app.main:app --reload
Docs: http://127.0.0.1:8000/docs

## Test
    pytest -q

## Layout
    app/main.py              app factory, router registration, /health
    app/core/config.py       settings from env vars
    app/core/database.py     engine, session, Base, get_db dependency
    app/core/auth.py         password hashing, JWT helpers, get_current_user
    app/models/              SQLAlchemy models, one module per table
                             (user, item, bank_account, transaction)
    app/schemas/             Pydantic request/response models, one module per resource
    app/routers/users.py     /users endpoints
    app/routers/items.py     /items endpoints
    tests/                   pytest suite
