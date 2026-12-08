"""Check policy evidence identity, bounded search, and AV bundle rules without cloud access."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from campus_reuse_desk.adapters.seed import Campus
from campus_reuse_desk.contracts.policy import Citation, SearchQuery
from campus_reuse_desk.domain.presentation import validate_bundle
from campus_reuse_desk.planning.itinerary import PlanScore
from campus_reuse_desk.retrieval.policy_index import Corpus, PolicyIndex
from campus_reuse_desk.workflow.models import Need, WorkflowError

CATALOG = Path("fixtures/campus/v1")
POLICIES = Path("policies/documents-v1.json")


def test_both_showcase_queries_have_distinct_policy_evidence() -> None:
    corpus = Corpus.load(POLICIES)
    expected = json.loads((CATALOG / "expectations.json").read_bytes())
    index = PolicyIndex(corpus)
    try:
        for scenario in ("new_loan", "recovery"):
            row = expected[scenario]
            first = index.search(SearchQuery(query=row["policy_queries"][0], limit=5))
            followup = index.search(SearchQuery(query=row["policy_queries"][1], limit=1))
            assert first[0].evidence_id == row["expected_first"]
            assert row["expected_followup"] not in [item.evidence_id for item in first]
            assert [item.evidence_id for item in followup] == [row["expected_followup"]]
            assert corpus.citations()[followup[0].evidence_id] == followup[0].citation()
        assert index.search(SearchQuery(query='") NEAR(x* OR @not_a_field:)', limit=2)) == []
    finally:
        index.close()
    with pytest.raises(ValidationError):
        SearchQuery(query="campus loan", limit=6)
    with pytest.raises(ValidationError):
        SearchQuery(query="long " * 65)


def test_corpus_rejects_duplicate_ids() -> None:
    corpus = Corpus.load(POLICIES)
    first = corpus.documents[0].model_dump()
    first["sections"] = tuple(first["sections"]) + (first["sections"][0],)
    with pytest.raises(ValidationError, match="unique"):
        Corpus.model_validate({"version": corpus.version, "documents": [first]})


def test_api_sample_citations_resolve_to_exact_catalog_sections() -> None:
    expected = Corpus.load(POLICIES).citations()

    def visit(value: object) -> int:
        if isinstance(value, list):
            return sum(visit(item) for item in value)
        if not isinstance(value, dict):
            return 0
        citation_keys = {"evidence_id", "document_id", "section", "version"}
        if citation_keys.issubset(value):
            citation = Citation.model_validate({key: value[key] for key in citation_keys})
            assert expected[citation.evidence_id] == citation
            return 1
        return sum(visit(item) for item in value.values())

    for path in Path("fixtures/contracts/v1").glob("*.json"):
        fixture = json.loads(path.read_bytes())
        assert fixture["contract_version"] == 1
        assert visit(fixture) > 0


@pytest.mark.parametrize(
    ("request_allows", "policy_allows"),
    [
        (True, True),
        (True, False),
        (False, True),
        (False, False),
    ],
)
def test_display_substitution_requires_both_permissions(
    request_allows: bool, policy_allows: bool
) -> None:
    campus = Campus.load(CATALOG / "campus.json", Corpus.load(POLICIES))
    rule = campus.policy.presentation
    assert rule is not None
    rule = rule.model_copy(update={"allow_substitution": policy_allows})
    asset = next(
        resource for resource in campus.resources if resource.category == "portable-display"
    )
    need = Need(
        need_id="kit",
        category="presentation_kit",
        quantity=1,
        source_connector="usb-c",
        alternatives=("portable-display",) if request_allows else (),
    )
    if request_allows and policy_allows:
        assert validate_bundle(need, rule, [(asset, 1)]) == (1, "ev-av-sub")
    else:
        with pytest.raises(WorkflowError) as error:
            validate_bundle(need, rule, [(asset, 1)])
        assert error.value.conflict.code == "SUBSTITUTION_NOT_ALLOWED"


def test_presentation_components_need_a_screen_and_compatible_signal_path() -> None:
    campus = Campus.load(CATALOG / "campus.json", Corpus.load(POLICIES))
    rule = campus.policy.presentation
    assert rule is not None
    assets = {resource.resource_id: resource for resource in campus.resources}
    need = Need(need_id="kit", category="presentation_kit", quantity=1, source_connector="usb-c")
    projector, screen = assets["projector-01"], assets["screen-01"]
    with pytest.raises(WorkflowError) as missing:
        validate_bundle(need, rule, [(projector, 1), (assets["usb-c-adapter-01"], 1)])
    assert missing.value.conflict.code == "INCOMPLETE_BUNDLE"
    with pytest.raises(WorkflowError) as incompatible:
        validate_bundle(need, rule, [(projector, 1), (screen, 1), (assets["hdmi-cable-01"], 1)])
    assert incompatible.value.conflict.code == "INCOMPATIBLE_BUNDLE"
    assert validate_bundle(
        need, rule, [(projector, 1), (screen, 1), (assets["usb-c-adapter-01"], 1)]
    ) == (
        1,
        "ev-av-bundle",
    )


def test_versioned_priority_prefers_completion_then_fewer_pickup_changes() -> None:
    campus = Campus.load(CATALOG / "campus.json", Corpus.load(POLICIES))
    order = campus.policy.priorities
    partial = PlanScore(complete_events=1, missing_quantity=1, changed_pickups=0)
    full = PlanScore(complete_events=2, missing_quantity=0, changed_pickups=2)
    more_changes = full.model_copy(update={"changed_pickups": 3})
    assert full.ordering_key(order) < more_changes.ordering_key(order) < partial.ordering_key(order)
