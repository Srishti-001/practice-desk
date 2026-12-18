from __future__ import annotations

import re


def detect_conflict(evidence: list[dict]) -> dict | None:
    deadline_terms = re.compile(
        r"(?i)(deadline|claim|notice|hours|days|date|agreement|shall|48)"
    )
    matches = [
        item for item in evidence
        if deadline_terms.search(item["text"])
    ]
    if len(matches) < 2:
        return None
    first, second = matches[0], matches[1]
    if first["document_id"] == second["document_id"]:
        return None
    return {
        "kind": "possible_conflict",
        "message": (
            "The passages come from different documents and may state "
            "different deadline or notice terms; compare both citations."
        ),
        "citations": [
            {
                "chunk_id": first["chunk_id"],
                "document_id": first["document_id"],
                "page": first["page_start"],
                "passage": first["text"][:500],
            },
            {
                "chunk_id": second["chunk_id"],
                "document_id": second["document_id"],
                "page": second["page_start"],
                "passage": second["text"][:500],
            },
        ],
    }
