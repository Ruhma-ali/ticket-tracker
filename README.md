# Mini Task/Ticket Tracker

A small full-stack ticket tracker built for Week 1, Day 2 (Class 5 project):

- **FastAPI** backend with **SQLite** storage (`app/`)
- **Pydantic** validation (`app/schemas.py`)
- **Streamlit** UI that talks to the API over HTTP (`ui/streamlit_app.py`)
- **pytest** test suite using a temporary database per test (`tests/`)

## Project structure

```
app/
  main.py       FastAPI routes (thin: validate -> call db -> return)
  db.py         All SQLite queries (parameterized `?` SQL only)
  schemas.py    Pydantic models: TicketCreate, TicketUpdate, TicketOut
ui/
  streamlit_app.py   Streamlit front end (calls the API, never touches SQLite)
tests/
  test_tickets.py    API tests (each test gets its own tmp_path database)
```

## Install

Requires Python 3.11+ (the code uses `datetime.UTC` and `X | None` type hints).

```bash
python -m venv .venv
source .venv/bin/activate      # Windows Git Bash: source .venv/Scripts/activate
                               # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env           # Windows PowerShell: copy .env.example .env
```

`.env` holds two settings (defaults shown in `.env.example`):

| Variable  | Default                 | Meaning                                  |
|-----------|-------------------------|------------------------------------------|
| `DB_PATH` | `tickets.db`            | SQLite file used by the API              |
| `API_URL` | `http://127.0.0.1:8000` | Where the Streamlit UI finds the API     |

`.env` and `*.db` are git-ignored; never commit them.

## Run the app (two terminals, activate `.venv` in both)

**Terminal 1: API**
```bash
uvicorn app.main:app --reload
```
- Interactive docs (Swagger): http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

**Terminal 2: UI**
```bash
streamlit run ui/streamlit_app.py
```
- Browser UI: http://localhost:8501 (the API must be running first)

The database file (`tickets.db`) is created automatically on first start, and
tickets persist across restarts.

## API reference

| Method | Path                  | Description                                   | Success | Errors |
|--------|-----------------------|-----------------------------------------------|---------|--------|
| GET    | `/health`             | Liveness check: `{"status": "ok"}`            | 200     |        |
| POST   | `/tickets`            | Create a ticket (status starts as `open`)     | 201     | 422    |
| GET    | `/tickets`            | List tickets, newest first. Optional `?status=` and `?priority=` filters | 200 | 422 (bad filter value) |
| PATCH  | `/tickets/{id}`       | Update `status` and/or `priority`             | 200     | 404 unknown id, 422 invalid/empty body |
| DELETE | `/tickets/{id}`       | Delete a ticket                               | 204     | 404 unknown id |

Allowed values: `priority` = `low` / `medium` / `high`; `status` = `open` / `in_progress` / `done`.
A title must contain 1 to 120 non-whitespace-padded characters (`"   "` is rejected).

Example:
```bash
curl -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{"title": "Write README", "priority": "high"}'

curl -X PATCH http://127.0.0.1:8000/tickets/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "in_progress"}'

curl "http://127.0.0.1:8000/tickets?status=in_progress&priority=high"
```

## Run the tests

```bash
pytest -v
```

Every test builds its own app on a temporary SQLite file (`tmp_path`), so your real
`tickets.db` is never touched. The suite covers: health, create/list, PATCH (status,
priority, both, persistence), validation failures (422), 404 on unknown IDs,
filters, DELETE, and data surviving an app restart.

> You may see one `StarletteDeprecationWarning` about `httpx` and the test client.
> It comes from the libraries, not this project, and does not affect results.

## Features beyond the base requirements (stretch goals)

- `GET /tickets` filters by `status` and/or `priority`, with matching dropdowns in the UI
- Human-readable `created_at` timestamps in the UI (e.g. `10 Dec 2026, 15:09 UTC`)
- `DELETE /tickets/{id}` (with tests) and a Delete button in the UI

## Design notes

- **Validation lives in the schemas.** The starter checked for whitespace-only titles
  by hand inside the POST route. I moved that into Pydantic (`strip_whitespace` +
  `min_length`) so every entry point is validated the same way and routes stay short.
  `TicketUpdate` also rejects an empty body, since a PATCH with nothing to change is
  almost certainly a client bug.
- **`update_ticket()` returns `None` for a missing ID** rather than raising. The route
  turns that into a 404, which keeps HTTP concerns out of the database layer.
- **SQL is always parameterized.** Filters add fixed column names to the query text
  and pass user values separately as `?` parameters, so there is no SQL injection risk.
- **The UI only talks to the API.** Business rules live in one place (the API), and
  the UI stays a thin client.
