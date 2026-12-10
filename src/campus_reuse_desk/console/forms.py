"""Translate campus-local browser fields into the v1 loan contract."""

from datetime import UTC, datetime
from itertools import zip_longest
from typing import Any
from zoneinfo import ZoneInfo

from starlette.datastructures import FormData

from campus_reuse_desk.contracts.api import DisruptionRequest, LoanRequest

CAMPUS_TIME = ZoneInfo("America/Los_Angeles")
DATE_FIELDS = ("loan_start", "setup_deadline", "loan_end", "pickup_not_before")
ITEM_FIELDS = ("category", "quantity", "requirements")


def display_time(value: datetime) -> str:
    """Display an aware timestamp in the campus timezone."""
    return value.astimezone(CAMPUS_TIME).strftime("%b %d, %Y · %H:%M %Z")


def clock_time(value: datetime) -> str:
    """Display a campus-local clock time for a stop on a dated plan."""
    return value.astimezone(CAMPUS_TIME).strftime("%H:%M")


def fields_from_sample(sample: LoanRequest) -> dict[str, Any]:
    """Fill editable controls from the already validated allocation example."""
    values = sample.model_dump()
    for key in DATE_FIELDS:
        value = values[key]
        values[key] = (
            value.astimezone(CAMPUS_TIME).isoformat(timespec="minutes")[:16] if value else ""
        )
    for row in values["items"]:
        row["requirements"] = ", ".join(row["requirements"])
    return values


def fields_from_form(form: FormData) -> dict[str, Any]:
    """Keep raw user entries so validation can redisplay them intact."""
    entries = [form.getlist(key) for key in ITEM_FIELDS]
    items = [
        dict(zip(ITEM_FIELDS, map(str, row), strict=True))
        for row in zip_longest(*entries, fillvalue="")
    ]
    return {
        "title": str(form.get("title", "")),
        "venue_id": str(form.get("venue_id", "")),
        **{name: str(form.get(name, "")) for name in DATE_FIELDS},
        "items": items,
        "allow_partial": form.get("allow_partial") == "on",
        "allow_substitutions": form.get("allow_substitutions") == "on",
        "pickup_preferences": ["morning_pickup"] if form.get("morning_pickup") == "on" else [],
    }


def loan_command(values: dict[str, Any]) -> LoanRequest:
    """Validate the form against the same request model used by the JSON API."""
    return LoanRequest.model_validate(
        {
            **values,
            **{key: _aware(values[key]) for key in DATE_FIELDS if key != "pickup_not_before"},
            "pickup_not_before": _aware(values["pickup_not_before"])
            if values["pickup_not_before"]
            else None,
            "items": [
                {
                    "category": row["category"],
                    "quantity": _quantity(row["quantity"]),
                    "requirements": [
                        part.strip() for part in row["requirements"].split(",") if part.strip()
                    ],
                }
                for row in values["items"]
            ],
        }
    )


def disruption_command(values: dict[str, str]) -> DisruptionRequest:
    """Convert campus time and a typed target into a disruption request."""
    kind = values["kind"]
    return DisruptionRequest.model_validate(
        {
            "kind": kind,
            "site_id": values["target"] if kind == "site_closure" else None,
            "asset_id": values["target"] if kind == "asset_unavailable" else None,
            "effective_at": _aware(values["effective_at"]),
            "reason": values["reason"],
        }
    )


def disruption_example(sample: DisruptionRequest) -> dict[str, str]:
    """Populate the staff form from the recorded closure request."""
    return {
        "kind": sample.kind,
        "target": sample.site_id or sample.asset_id or "",
        "effective_at": sample.effective_at.astimezone(CAMPUS_TIME).isoformat(timespec="minutes")[
            :16
        ],
        "reason": sample.reason,
    }


def _quantity(raw: str) -> int | str:
    if len(raw) <= 5 and raw.isascii() and raw.isdecimal():
        return int(raw)
    return raw


def _aware(raw: str) -> str | datetime:
    try:
        # The input is campus wall time. Reject DST gaps and ambiguous repeated hours.
        local = datetime.strptime(raw, "%Y-%m-%dT%H:%M")
    except ValueError:
        return raw
    before = local.replace(tzinfo=CAMPUS_TIME)
    after = local.replace(tzinfo=CAMPUS_TIME, fold=1)
    if (
        before.utcoffset() != after.utcoffset()
        or before.astimezone(UTC).astimezone(CAMPUS_TIME).replace(tzinfo=None) != local
    ):
        return raw
    return before
