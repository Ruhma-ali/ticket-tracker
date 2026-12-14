"""Streamlit UI for the Mini Ticket Tracker.

The UI never touches SQLite directly: every action goes through the FastAPI backend
over HTTP (POST / GET / PATCH / DELETE /tickets), so the API stays the single source of truth.
"""

import os
from datetime import datetime

from dotenv import load_dotenv
import httpx  # HTTP client library used to call FastAPI endpoints
import streamlit as st

# Load `.env` variables (like API_URL) before calling `os.getenv(...)`.
load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
TIMEOUT = 5.0  # seconds

PRIORITIES = ["low", "medium", "high"]
STATUSES = ["open", "in_progress", "done"]
ALL = "all"  # sentinel for "no filter" in the filter dropdowns


def format_timestamp(iso_string: str) -> str:
    """Turn the API's ISO-8601 UTC timestamp into something readable, e.g. '10 Dec 2026, 15:09 UTC'."""
    try:
        return datetime.fromisoformat(iso_string).strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return iso_string  # fall back to the raw value rather than crashing the page


def error_message(resp: httpx.Response) -> str:
    """Build a short, readable error string from a failed API response."""
    try:
        detail = resp.json().get("detail", resp.text)
    except ValueError:
        return f"{resp.status_code}: {resp.text}"
    if isinstance(detail, list):  # FastAPI 422s return a list of validation problems
        detail = "; ".join(f"{'.'.join(map(str, d['loc'][1:]))}: {d['msg']}" for d in detail)
    return f"{resp.status_code}: {detail}"


def update_ticket(ticket_id: int, status: str) -> None:
    """PATCH a ticket's status, then rerun the script so the page shows the new value."""
    try:
        resp = httpx.patch(f"{API_URL}/tickets/{ticket_id}", json={"status": status}, timeout=TIMEOUT)
    except httpx.HTTPError as exc:
        st.error(f"API request failed: {exc}")
        return
    if resp.status_code == 200:
        st.rerun()
    else:
        st.error(f"Could not update ticket #{ticket_id} ({error_message(resp)})")


def delete_ticket(ticket_id: int) -> None:
    """DELETE a ticket, then rerun so it disappears from the list."""
    try:
        resp = httpx.delete(f"{API_URL}/tickets/{ticket_id}", timeout=TIMEOUT)
    except httpx.HTTPError as exc:
        st.error(f"API request failed: {exc}")
        return
    if resp.status_code == 204:
        st.rerun()
    else:
        st.error(f"Could not delete ticket #{ticket_id} ({error_message(resp)})")


st.set_page_config(page_title="Mini Ticket Tracker", layout="centered")
st.title("Mini Ticket Tracker")

# 1. Form to create a new ticket via POST /tickets
with st.form("create_ticket", clear_on_submit=True):
    st.subheader("New Ticket")
    title = st.text_input("Title", placeholder="Add PATCH endpoint for ticket status")
    description = st.text_area("Description", placeholder="Optional context")
    priority = st.selectbox("Priority", options=PRIORITIES, index=1)
    submitted = st.form_submit_button("Create Ticket")

    if submitted:
        try:
            resp = httpx.post(
                f"{API_URL}/tickets",
                json={"title": title, "description": description, "priority": priority},
                timeout=TIMEOUT,
            )
            if resp.status_code == 201:
                st.success("Ticket created.")
            else:
                st.error(f"Could not create ticket ({error_message(resp)})")
        except httpx.HTTPError as exc:
            st.error(f"API request failed: {exc}")

# 2. Fetch and display tickets via GET /tickets (with optional filters)
st.subheader("All Tickets")
filter_status_col, filter_priority_col = st.columns(2)
status_filter = filter_status_col.selectbox("Filter by status", [ALL, *STATUSES])
priority_filter = filter_priority_col.selectbox("Filter by priority", [ALL, *PRIORITIES])

params = {}
if status_filter != ALL:
    params["status"] = status_filter
if priority_filter != ALL:
    params["priority"] = priority_filter

try:
    list_resp = httpx.get(f"{API_URL}/tickets", params=params, timeout=TIMEOUT)
    list_resp.raise_for_status()
    tickets = list_resp.json()
except httpx.HTTPError as exc:
    st.warning(f"Could not load tickets from {API_URL}: {exc}")
    tickets = []

if not tickets:
    st.info("No tickets match." if params else "No tickets yet.")
else:
    for ticket in tickets:
        with st.container(border=True):
            st.markdown(
                f"**#{ticket['id']} {ticket['title']}** | priority: `{ticket['priority']}` "
                f"| status: `{ticket['status']}`"
            )
            if ticket["description"]:
                st.caption(ticket["description"])
            st.caption(f"Created {format_timestamp(ticket['created_at'])}")

            # 3. Status control: pick a new status, then PATCH /tickets/{id}.
            # `key` must be unique per ticket so Streamlit keeps each widget's state separate.
            select_col, update_col, delete_col = st.columns([3, 2, 2], vertical_alignment="bottom")
            new_status = select_col.selectbox(
                "Status",
                options=STATUSES,
                index=STATUSES.index(ticket["status"]),
                key=f"status_{ticket['id']}",
            )
            if update_col.button(
                "Update status",
                key=f"update_{ticket['id']}",
                disabled=new_status == ticket["status"],  # nothing to do if unchanged
            ):
                update_ticket(ticket["id"], new_status)
            if delete_col.button("Delete", key=f"delete_{ticket['id']}"):
                delete_ticket(ticket["id"])
