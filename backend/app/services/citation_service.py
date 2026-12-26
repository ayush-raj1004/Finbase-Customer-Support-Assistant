"""Citations are built only from stored metadata, never from LLM text."""
import re

from app.services.retriever import Hit


def cited_numbers(answer: str, available: int) -> list[int]:
    numbers: list[int] = []
    for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", answer):
        for value in (int(v) for v in group.split(",")):
            if 1 <= value <= available and value not in numbers:
                numbers.append(value)
    return numbers


def build_source(number: int, hit: Hit) -> dict:
    meta = hit.metadata
    return {
        "number": number,
        "document": meta["source"],
        "document_title": meta["document_title"],
        "page": meta["page"],
        "section": meta["section"],
        "section_title": meta["section_title"],
        "category": meta["category"],
        "policy_reference": meta["policy_code"] or None,
        "effective_date": meta["effective_date"],
        "snippet": hit.text.split("\n", 1)[-1],
        "url": f"/api/documents/{meta['source']}#page={meta['page']}",
    }
