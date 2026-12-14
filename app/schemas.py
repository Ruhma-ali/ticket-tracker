"""Pydantic request and response schemas for the Mini Ticket Tracker."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Priority = Literal["low", "medium", "high"]
Status = Literal["open", "in_progress", "done"]

# Strip surrounding spaces first, then enforce length, so "   " is rejected like "".
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class TicketCreate(BaseModel):
    """Input payload for creating a ticket."""

    title: Title
    description: str = Field(default="", max_length=500)
    priority: Priority = "medium"


class TicketUpdate(BaseModel):
    """Input payload for updating a ticket's status and/or priority."""

    status: Status | None = None
    priority: Priority | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "TicketUpdate":
        """Reject an empty PATCH body: there would be nothing to update."""
        if self.status is None and self.priority is None:
            raise ValueError("Provide at least one of: status, priority")
        return self


class TicketOut(BaseModel):
    """Serialized ticket returned by the API."""

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    created_at: str
