"""Load versioned policy documents and retrieve exact sections with SQLite FTS5."""

import re
import sqlite3
from pathlib import Path
from threading import Lock
from typing import Self

from pydantic import Field, model_validator

from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.contracts.policy import Citation, Evidence, PolicyText, SearchQuery, Title

_TERMS = re.compile(r"[^\W_]+")
_STOP_WORDS = frozenset(
    {"a", "an", "and", "at", "before", "for", "in", "of", "on", "or", "the", "to"}
)


class Section(Record):
    """A searchable section with a stable evidence ID within the corpus."""

    evidence_id: Id
    section: Title
    text: PolicyText


class Document(Record):
    """A versioned policy document and its individual sections."""

    doc_id: Id
    version: Id
    title: Title
    sections: tuple[Section, ...] = Field(min_length=1, max_length=50)


class Corpus(Record):
    """Published policy corpus imported from a validated JSON file."""

    version: Id
    documents: tuple[Document, ...] = Field(min_length=1, max_length=100)

    @classmethod
    def load(cls, path: Path) -> Self:
        """Parse and verify the corpus before building the search index."""
        return cls.model_validate_json(path.read_bytes())

    @model_validator(mode="after")
    def unique_references(self) -> Self:
        """Give each document, section name and evidence identifier one exact binding."""
        if len({doc.doc_id for doc in self.documents}) != len(self.documents):
            raise ValueError("Policy document IDs must be unique.")
        evidence_ids: set[str] = set()
        for doc in self.documents:
            if len({section.section for section in doc.sections}) != len(doc.sections):
                raise ValueError("Section headings must be unique within each document.")
            for section in doc.sections:
                if section.evidence_id in evidence_ids:
                    raise ValueError("Policy evidence IDs must be unique.")
                evidence_ids.add(section.evidence_id)
        return self

    def evidence(self) -> dict[str, Evidence]:
        """Resolve the exact text and citation identity for every indexed section."""
        return {
            section.evidence_id: Evidence(
                **section.model_dump(),
                document_id=doc.doc_id,
                version=doc.version,
                title=doc.title,
            )
            for doc in self.documents
            for section in doc.sections
        }

    def citations(self) -> dict[str, Citation]:
        """Build the reference manifest that gets stored with the active policy."""
        return {key: item.citation() for key, item in self.evidence().items()}


class PolicyIndex:
    """A per-process FTS5 index with bounded input and stable result ordering."""

    def __init__(self, corpus: Corpus) -> None:
        self._documents = corpus.evidence()
        self._lock = Lock()
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute(
            "CREATE VIRTUAL TABLE policy_sections USING "
            "fts5(evidence_id UNINDEXED, title, heading, body)"
        )
        self._db.executemany(
            "INSERT INTO policy_sections VALUES (?, ?, ?, ?)",
            [
                (item.evidence_id, item.title, item.section, item.text)
                for item in self._documents.values()
            ],
        )
        self._db.commit()

    def search(self, request: SearchQuery) -> list[Evidence]:
        """Rank literal terms in titles, headings and full section text."""
        terms = [
            term.lower()
            for term in _TERMS.findall(request.query)
            if term.lower() not in _STOP_WORDS
        ]
        if not terms:
            return []
        match = " OR ".join(f'"{term}"' for term in tuple(dict.fromkeys(terms))[:20])
        with self._lock:
            rows = self._db.execute(
                "SELECT evidence_id FROM policy_sections WHERE policy_sections MATCH ? "
                "ORDER BY bm25(policy_sections, 0, 2, 4, 1), evidence_id LIMIT ?",
                (match, request.limit),
            ).fetchall()
        return [self._documents[key] for (key,) in rows]

    def exact(self, identifiers: tuple[str, ...], limit: int) -> list[Evidence]:
        """Resolve an agent-selected set of exact sections from the published index."""
        return [
            self._documents[identifier]
            for identifier in dict.fromkeys(identifiers)
            if identifier in self._documents
        ][:limit]

    def close(self) -> None:
        """Release the local FTS connection."""
        with self._lock:
            self._db.close()
