"""Validate complete presentation bundles and policy-permitted substitutes."""

from collections import Counter
from collections.abc import Sequence

from campus_reuse_desk.contracts.policy import PresentationRule
from campus_reuse_desk.workflow.models import Need, Resource, WorkflowError


def is_component(rule: PresentationRule, resource: Resource) -> bool:
    """Recognize the policy's equipment categories for a presentation setup."""
    return resource.kind == "equipment" and resource.category in (
        rule.projector,
        rule.screen,
        rule.cable,
        rule.adapter,
        rule.substitute,
    )


def validate_bundle(
    need: Need,
    rule: PresentationRule,
    selections: Sequence[tuple[Resource, int]],
) -> tuple[int, str]:
    """Count usable setups and return their material evidence rule."""
    if need.source_connector is None:
        raise WorkflowError(
            409, "SIGNAL_SOURCE_REQUIRED", "A presentation need requires a device connector."
        )
    resources = tuple(resource.resource_id for resource, _ in selections)
    counts: Counter[str] = Counter()
    for resource, quantity in selections:
        counts[resource.category] += quantity
    displays = counts[rule.substitute]
    if displays:
        if not rule.allow_substitution or rule.substitute not in need.alternatives:
            raise WorkflowError(
                409,
                "SUBSTITUTION_NOT_ALLOWED",
                "The request and policy must both allow the display substitute.",
                resources,
            )
        if displays != sum(counts.values()) or any(
            need.source_connector not in resource.inputs
            or not set(need.capabilities).issubset(resource.capabilities)
            for resource, _ in selections
        ):
            raise WorkflowError(
                409,
                "INCOMPATIBLE_BUNDLE",
                "The portable display bundle does not match the device or venue requirements.",
                resources,
            )
        return displays, rule.substitute_evidence_id

    projectors = [
        (resource, quantity)
        for resource, quantity in selections
        if resource.category == rule.projector
    ]
    if not projectors or counts[rule.screen] < counts[rule.projector]:
        raise WorkflowError(
            409,
            "INCOMPLETE_BUNDLE",
            "Each projector must have a screen and a compatible signal path.",
            resources,
        )

    demand: Counter[str] = Counter()
    for resource, quantity in projectors:
        if len(resource.inputs) != 1 or not set(need.capabilities).issubset(resource.capabilities):
            raise WorkflowError(
                409,
                "INCOMPATIBLE_BUNDLE",
                "The projector does not meet the requested venue or input requirements.",
                resources,
            )
        demand[resource.inputs[0]] += quantity
    links: Counter[str] = Counter()
    for resource, quantity in selections:
        if resource.category in (rule.cable, rule.adapter) and resource.signal is not None:
            origin, destination = resource.signal
            if origin == need.source_connector:
                links[destination] += quantity
    if demand - links:
        raise WorkflowError(
            409,
            "INCOMPATIBLE_BUNDLE",
            "The selected leads cannot connect each projector to the source device.",
            resources,
        )
    return counts[rule.projector], rule.bundle_evidence_id
