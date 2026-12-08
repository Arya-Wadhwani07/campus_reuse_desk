"""Read validated Firestore records and prepare transaction writes."""

import json
import logging
from collections.abc import Callable, Iterable
from contextvars import ContextVar
from datetime import datetime
from typing import Any, TypeVar, cast

from google.api_core.exceptions import Aborted, DeadlineExceeded, RetryError, ServiceUnavailable
from google.cloud.firestore import Client, Transaction, transactional
from google.cloud.firestore_v1 import DocumentSnapshot
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import TypeAdapter, ValidationError

from campus_reuse_desk.workflow.models import Id, Record, WorkflowError

T = TypeVar("T", bound=Record)
R = TypeVar("R")
_id_adapter: TypeAdapter[str] = TypeAdapter(Id)
logger = logging.getLogger(__name__)
_transaction_logs: ContextVar[list[dict[str, object]] | None] = ContextVar(
    "transaction_logs", default=None
)


def key(value: str) -> str:
    """Validate document IDs before interpolating them into a Firestore path."""
    try:
        return _id_adapter.validate_python(value)
    except ValidationError as error:
        raise WorkflowError(422, "INVALID_ID", "Invalid workflow identifier.") from error


class Store:
    """Use Firestore as the sole source of workflow state."""

    def __init__(self, client: Client) -> None:
        self.client = client

    def atomic(self, operation: Callable[[Transaction], R]) -> R:
        """Retry optimistic contention through the official Firestore client."""
        entries: list[dict[str, object]] = []

        def attempt(tx: Transaction) -> R:
            entries.clear()
            context = _transaction_logs.set(entries)
            try:
                return operation(tx)
            finally:
                _transaction_logs.reset(context)

        try:
            result = cast(R, transactional(attempt)(self.client.transaction(max_attempts=7)))
        except (Aborted, DeadlineExceeded, RetryError, ServiceUnavailable) as error:
            raise WorkflowError(
                503, "STORE_UNAVAILABLE", "Firestore is temporarily unavailable."
            ) from error
        except ValueError as error:
            if isinstance(error.__cause__, Aborted):
                raise WorkflowError(
                    503, "STORE_UNAVAILABLE", "The transaction could not complete in time."
                ) from error
            raise
        for entry in entries:
            logger.info("%s", json.dumps(entry))
        return result

    def log_after_commit(self, entry: dict[str, object]) -> None:
        """Stage metadata for the current successful transaction attempt."""
        entries = _transaction_logs.get()
        if entries is not None:
            entries.append(entry)

    @staticmethod
    def _parse(row: DocumentSnapshot[Any], model: type[T]) -> T | None:
        value = row.to_dict()
        return None if value is None else model.model_validate(value)

    def read(self, path: str, model: type[T], transaction: Transaction | None = None) -> T | None:
        """Return a typed document or None when it does not exist."""
        return self._parse(
            self.client.document(path).get(transaction=transaction, timeout=8), model
        )

    def require(self, path: str, model: type[T], transaction: Transaction | None = None) -> T:
        """Report a scoped not-found error for an absent document."""
        record = self.read(path, model, transaction)
        if record is None:
            raise WorkflowError(404, "NOT_FOUND", "Workflow record is unavailable.")
        return record

    def read_many(
        self, paths: Iterable[str], model: type[T], transaction: Transaction
    ) -> dict[str, T]:
        """Batch read a bounded set of references inside the current transaction."""
        references = [self.client.document(path) for path in sorted(set(paths))]
        if not references:
            return {}
        records: dict[str, T] = {}
        for row in self.client.get_all(references, transaction=transaction, timeout=8):
            item = self._parse(row, model)
            if item is not None and row.reference is not None:
                records[row.reference.path] = item
        return records

    def recent(
        self, path: str, field: str, after: datetime, model: type[T], transaction: Transaction
    ) -> list[T]:
        """Read all documents with a later end timestamp for a calendar or disruption."""
        rows = self.client.collection(path).where(filter=FieldFilter(field, ">", after))
        return [
            model.model_validate(row.to_dict())
            for row in rows.stream(transaction=transaction, timeout=8)
        ]

    def lookup(
        self,
        path: str,
        field: str,
        value: object,
        model: type[T],
        transaction: Transaction,
        *,
        operator: str = "==",
    ) -> list[T]:
        """Read a filtered collection using its single-field index."""
        rows = self.client.collection(path).where(filter=FieldFilter(field, operator, value))
        return [
            model.model_validate(row.to_dict())
            for row in rows.stream(transaction=transaction, timeout=8)
        ]

    def page_events(self, path: str, after: int, model: type[T], limit: int) -> list[T]:
        """Read the case's next page in committed sequence order."""
        rows = self.client.collection(path).where(filter=FieldFilter("seq", ">", after))
        return [
            model.model_validate(row.to_dict())
            for row in rows.order_by("seq").limit(limit).stream(timeout=8)
        ]

    def create(self, transaction: Transaction, path: str, record: Record) -> None:
        """Write an immutable record only if its identifier is unused."""
        transaction.create(self.client.document(path), record.model_dump())

    def set(self, transaction: Transaction, path: str, record: Record) -> None:
        """Write a validated case, calendar, or reservation record atomically."""
        transaction.set(self.client.document(path), record.model_dump())

    def delete(self, transaction: Transaction, path: str) -> None:
        """Remove only a replaced occupancy entry within the reservation transaction."""
        transaction.delete(self.client.document(path))
