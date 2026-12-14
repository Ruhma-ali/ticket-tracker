"""Starter pytest suite for Class 5 Mini Ticket Tracker.

Uses pytest's built-in `tmp_path` fixture so every test runs against its own
brand-new temporary SQLite file and never touches your real `tickets.db`.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Add the `08_class5_starter_repo/` folder to `sys.path` so `from app.main import create_app` works.
STARTER_ROOT = Path(__file__).resolve().parents[1]
if str(STARTER_ROOT) not in sys.path:
    sys.path.insert(0, str(STARTER_ROOT))

from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    """Create a TestClient backed by a fresh temporary SQLite file."""
    app = create_app(db_path=tmp_path / "test_tickets.db")
    return TestClient(app)


def test_health(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_and_list_ticket(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    create_resp = client.post(
        "/tickets",
        json={"title": "Finish Class 5 starter", "description": "Implement PATCH", "priority": "high"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["title"] == "Finish Class 5 starter"
    assert created["status"] == "open"

    list_resp = client.get("/tickets")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == created["id"]


def test_update_ticket_status(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Update me"}).json()

    resp = client.patch(f"/tickets/{created['id']}", json={"status": "done"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "done"


def test_create_ticket_invalid_priority(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.post("/tickets", json={"title": "Bad priority", "priority": "critical"})
    assert resp.status_code == 422


def test_update_missing_ticket_returns_404(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.patch("/tickets/9999", json={"status": "done"})
    assert resp.status_code == 404


# --------------------------------------------------------------------------- #
# Validation (Pydantic -> HTTP 422)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("bad_title", ["", "   ", "x" * 121], ids=["empty", "whitespace", "too-long"])
def test_create_ticket_rejects_bad_title(tmp_path: Path, bad_title: str) -> None:
    client = _make_client(tmp_path)
    resp = client.post("/tickets", json={"title": bad_title})
    assert resp.status_code == 422
    assert client.get("/tickets").json() == []  # nothing was saved


def test_create_ticket_missing_title(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.post("/tickets", json={"priority": "low"}).status_code == 422


def test_title_is_trimmed(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "  Padded  "}).json()
    assert created["title"] == "Padded"


# --------------------------------------------------------------------------- #
# PATCH /tickets/{id}
# --------------------------------------------------------------------------- #


def test_update_priority_keeps_status(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Prio", "priority": "low"}).json()

    resp = client.patch(f"/tickets/{created['id']}", json={"priority": "high"})
    assert resp.status_code == 200
    assert resp.json()["priority"] == "high"
    assert resp.json()["status"] == "open"  # untouched field is preserved


def test_update_status_and_priority_together(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Both"}).json()

    resp = client.patch(f"/tickets/{created['id']}", json={"status": "in_progress", "priority": "low"})
    assert resp.status_code == 200
    assert (resp.json()["status"], resp.json()["priority"]) == ("in_progress", "low")


def test_update_persists_in_list(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Persist"}).json()
    client.patch(f"/tickets/{created['id']}", json={"status": "done"})
    assert client.get("/tickets").json()[0]["status"] == "done"


@pytest.mark.parametrize(
    "body",
    [{"status": "finished"}, {"priority": "urgent"}, {}],
    ids=["bad-status", "bad-priority", "empty-body"],
)
def test_update_rejects_invalid_body(tmp_path: Path, body: dict) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Strict"}).json()
    assert client.patch(f"/tickets/{created['id']}", json=body).status_code == 422


# --------------------------------------------------------------------------- #
# Stretch: filters and DELETE
# --------------------------------------------------------------------------- #


def test_filter_by_status_and_priority(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    a = client.post("/tickets", json={"title": "A", "priority": "high"}).json()
    client.post("/tickets", json={"title": "B", "priority": "low"})
    client.patch(f"/tickets/{a['id']}", json={"status": "done"})

    assert [t["title"] for t in client.get("/tickets", params={"priority": "high"}).json()] == ["A"]
    assert [t["title"] for t in client.get("/tickets", params={"status": "open"}).json()] == ["B"]
    both = client.get("/tickets", params={"status": "done", "priority": "high"}).json()
    assert [t["title"] for t in both] == ["A"]
    assert client.get("/tickets", params={"status": "done", "priority": "low"}).json() == []


def test_filter_rejects_invalid_value(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.get("/tickets", params={"status": "banana"}).status_code == 422


def test_delete_ticket(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Delete me"}).json()

    assert client.delete(f"/tickets/{created['id']}").status_code == 204
    assert client.get("/tickets").json() == []
    assert client.delete(f"/tickets/{created['id']}").status_code == 404  # already gone


# --------------------------------------------------------------------------- #
# Persistence
# --------------------------------------------------------------------------- #


def test_data_survives_app_restart(tmp_path: Path) -> None:
    """Simulate a server restart: a brand-new app on the same file still sees old data."""
    first = _make_client(tmp_path)
    first.post("/tickets", json={"title": "Still here"})

    second = _make_client(tmp_path)  # new app instance, same SQLite file
    assert [t["title"] for t in second.get("/tickets").json()] == ["Still here"]
