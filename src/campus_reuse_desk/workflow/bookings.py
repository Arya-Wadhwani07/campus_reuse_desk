"""Write reservation changes and their shared capacity ledgers in one transaction."""

from collections import defaultdict

from google.cloud.firestore import Transaction

from campus_reuse_desk.workflow.models import Case, Hold, Reservation, Revision, Use
from campus_reuse_desk.workflow.store import Store
from campus_reuse_desk.workflow.validation import ValidatedProposal


def _group(uses: tuple[Use, ...]) -> dict[str, tuple[Use, ...]]:
    groups: dict[str, list[Use]] = defaultdict(list)
    for use in uses:
        groups[use.resource_id].append(use.model_copy(update={"blocked": False}))
    return {resource_id: tuple(entries) for resource_id, entries in groups.items()}


def write_bookings(
    store: Store,
    transaction: Transaction,
    case: Case,
    revision: Revision,
    validated: ValidatedProposal,
) -> tuple[str, ...]:
    """Apply only changed claims and serialize concurrent writes to each shared resource."""
    loan_ids = []
    changed: set[str] = set()
    for target in case.targets:
        event_id = target.event.event_id
        if event_id not in validated.uses:
            continue
        original = validated.originals.get(event_id)
        loan_id = original.reservation_id if original else f"loan-{case.case_id}"
        uses = validated.uses[event_id]
        booking = Reservation(
            reservation_id=loan_id,
            case_id=original.case_id if original else case.case_id,
            event=target.event,
            revision_id=revision.revision_id,
            version=original.version + 1 if original else 1,
            active_until=max(use.window.end for use in uses),
            uses=uses,
        )
        if original:
            store.set(transaction, f"reservations/{loan_id}", booking)
        else:
            store.create(transaction, f"reservations/{loan_id}", booking)
        loan_ids.append(loan_id)

        before = _group(original.uses) if original else {}
        after = _group(uses)
        for resource_id in sorted(before.keys() | after.keys()):
            entries = after.get(resource_id, ())
            if entries == before.get(resource_id, ()):
                continue
            changed.add(resource_id)
            path = f"resources/{resource_id}/holds/{loan_id}"
            if entries:
                store.set(
                    transaction,
                    path,
                    Hold(
                        reservation_id=loan_id,
                        end=max(entry.window.end for entry in entries),
                        uses=entries,
                    ),
                )
            else:
                store.delete(transaction, path)

    for resource_id in sorted(changed):
        resource = validated.resources[resource_id]
        store.set(
            transaction,
            f"resources/{resource_id}",
            resource.model_copy(
                update={"booking_epoch": resource.booking_epoch + 1},
            ),
        )
    return tuple(loan_ids)
