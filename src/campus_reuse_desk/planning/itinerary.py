"""Typed timing reports for proposed itineraries and deterministic comparisons."""

from datetime import datetime

from pydantic import AwareDatetime

from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.contracts.policy import Priority


class StopTiming(Record):
    """Application-computed handoff, dependencies and travel for one pickup."""

    site: Id
    address: str
    resource_ids: tuple[Id, ...]
    slot_id: Id | None
    window_start: AwareDatetime
    window_end: AwareDatetime
    handoff_minutes: int
    travel_from_previous_minutes: int
    depends_on: tuple[int, ...]


class Itinerary(Record):
    """Timing report computed from inventory, directed legs and the event setup deadline."""

    event_id: Id
    ready_at: AwareDatetime
    setup_deadline: AwareDatetime
    travel_to_venue_minutes: int
    setup_minutes: int
    stops: tuple[StopTiming, ...]


class PlanScore(Record):
    """Policy inputs for comparing only feasible proposals."""

    complete_events: int
    missing_quantity: int
    changed_pickups: int

    def ordering_key(self, order: tuple[Priority, ...]) -> tuple[int, ...]:
        """Return an ascending key where more complete events rank first."""
        values = {
            "complete_events": -self.complete_events,
            "missing_quantity": self.missing_quantity,
            "changed_pickups": self.changed_pickups,
        }
        return tuple(values[criterion] for criterion in order)


def late_facts(ready: datetime, deadline: datetime, event_id: str) -> dict[str, str]:
    """Return bounded, structured timing facts for a later planning turn."""
    return {
        "event_id": event_id,
        "ready_at": ready.isoformat(),
        "setup_deadline": deadline.isoformat(),
    }
