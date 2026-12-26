"""Section-aware chunking with exact-template de-duplication."""
import hashlib
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from app.services.document_loader import Element

SECTION = re.compile(r"^Section ([A-Z]+-EXT-\d+|\d+(?:\.\d+)?):\s*(.*)")
SUBSECTION = re.compile(r"^(\d\.\d)\s+([A-Z].*)")
FAQ = re.compile(r"^Q(\d{3}):\s*(.*)")
FAQ_REFERENCE = re.compile(r"\[Reference[^\]]*?Clause\s+([A-Z]+(?:-[A-Z]+)*-\d+)\]\.?")


@dataclass
class Chunk:
    text: str
    source: str
    page: int
    section: str
    section_title: str
    category: str
    kind: str                       # policy, table, faq, boilerplate
    document_title: str
    effective_date: str
    policy_code: str = ""
    also_in: list[str] = field(default_factory=list)   # repeats folded into this chunk
    chunk_id: str = ""

    def metadata(self) -> dict:
        data = asdict(self)
        data.pop("text")
        data["also_in"] = ", ".join(self.also_in[:30])
        return data


def _category(title: str) -> str:
    title = title.lower()
    for keyword, name in (("kyc", "kyc_security"), ("loan", "personal_loans"), ("credit card", "credit_cards"),
                          ("savings", "savings_banking"), ("payment", "payments_upi"), ("deposit", "fixed_deposits_wealth")):
        if keyword in title:
            return name
    return "general"


def _split(paragraphs: list[tuple[int, str]], limit: int) -> list[tuple[int, str]]:
    """Group whole paragraphs up to `limit` characters. Each piece keeps its first page."""
    pieces, current, page = [], [], 0
    for paragraph_page, paragraph in paragraphs:
        if current and sum(len(p) + 1 for p in current) + len(paragraph) > limit:
            pieces.append((page, "\n".join(current)))
            current = []
        if not current:
            page = paragraph_page
        current.append(paragraph)
    if current:
        pieces.append((page, "\n".join(current)))
    return pieces


def _table_lines(rows: list[list[str]]) -> list[str]:
    header = rows[0]
    return ["; ".join(f"{h}: {v}" for h, v in zip(header, row)) for row in rows[1:]]


def chunk_document(source: str, elements: list[Element], max_chars: int = 800) -> list[Chunk]:
    title = elements[0].text
    date_match = next((m for e in elements[:8] if (m := re.search(r"Effective Date:\s*(.+)", e.text))), None)
    base = dict(source=source, category=_category(title), document_title=title,
                effective_date=date_match.group(1).strip() if date_match else "")

    sections: list[dict] = []
    for element in elements:
        match = element.kind == "text" and SECTION.match(element.text)
        sub = element.kind == "text" and sections and SUBSECTION.match(element.text)
        if match:
            sections.append({"number": match.group(1), "title": match.group(2), "page": element.page, "body": []})
        elif sub and element.text.startswith(sections[-1]["number"].split(".")[0] + "."):
            sections.append({"number": sub.group(1), "title": sub.group(2), "page": element.page, "body": []})
        elif sections:            # text before Section 1 is the title page and contents list
            sections[-1]["body"].append(element)

    chunks: list[Chunk] = []
    templates: dict[str, list[Chunk]] = {}
    for section in sections:
        if any(e.kind == "text" and FAQ.match(e.text) for e in section["body"]):
            chunks.extend(_faq_chunks(section, base))
            continue
        new = _section_chunks(section, base, max_chars)
        if new and new[0].kind == "boilerplate":
            key = _fingerprint(section)
            if key in templates:
                for kept in templates[key]:
                    kept.also_in.append(section["number"])
                continue
            templates[key] = new
        chunks.extend(new)
    return _deduplicate(chunks)


def _section_chunks(section: dict, base: dict, max_chars: int) -> list[Chunk]:
    number, heading = section["number"], section["title"]
    label = f"{base['document_title']} | Section {number}: {heading}"
    paragraphs = [(e.page, e.text) for e in section["body"] if e.kind == "text"]
    # Annexure headings that follow the FAQ list look like "Section FDW-EXT-001".
    boilerplate = "EXT" in number or re.search(r"(Standards|Guidelines) \d+$", heading) is not None
    groups = [("policy", _split(paragraphs, max_chars))]
    for element in section["body"]:
        if element.kind == "table" and len(element.rows) > 1:
            rows = [(element.page, line) for line in _table_lines(element.rows)]
            groups.append(("table", _split(rows, max_chars)))
    return [
        Chunk(text=f"{label}\n{text}", page=page, section=number, section_title=heading,
              kind="boilerplate" if boilerplate else kind, **base)
        for kind, pieces in groups for page, text in pieces
    ]


def _faq_chunks(section: dict, base: dict) -> list[Chunk]:
    entries: list[dict] = []
    trailing: list[Element] = []
    for element in section["body"]:
        match = element.kind == "text" and FAQ.match(element.text)
        if match:
            entries.append({"id": f"Q{match.group(1)}", "page": element.page,
                            "question": re.sub(r"\s*\([^()]*\d+\)\s*$", "", match.group(2)), "answer": []})
        elif entries and element.kind == "text" and not element.text.startswith("•"):
            entries[-1]["answer"].append(element.text)   # bullet lines are internal footers
        else:
            trailing.append(element)
    chunks = []
    for entry in entries:
        answer = " ".join(entry["answer"])
        reference = FAQ_REFERENCE.search(answer)
        # The FAQ text sometimes names the wrong section, so we strip "Under Section X" and
        # cite the physical FAQ entry instead.
        answer = FAQ_REFERENCE.sub("", answer).strip()
        answer = re.sub(r"\b(?:Under|As per|According to)\s[^,]*?Section \d+(?:\.\d+)?[^,]*,\s*", "", answer)
        answer = re.sub(r",?\s*(?:as (?:outlined|detailed) in|is required under|under) Section \d+(?:\.\d+)?", "", answer)
        answer = re.sub(r"(^|^No\. )([a-z])", lambda m: m.group(1) + m.group(2).upper(), answer)
        chunks.append(Chunk(
            text=f"{base['document_title']} | FAQ\nQuestion: {entry['question']}\nAnswer: {answer}",
            page=entry["page"], section=f"FAQ {entry['id']}", section_title=entry["question"], kind="faq",
            policy_code=reference.group(1) if reference else "", **base))
    return chunks


def _fingerprint(section: dict) -> str:
    """Template sections match when they differ only in their own number and record codes."""
    parts = [section["title"]]
    for element in section["body"]:
        parts.append(element.text if element.kind == "text" else " | ".join(map(" ; ".join, element.rows)))
    text = "\n".join(parts)
    number = section["number"].split(".")[0]
    text = re.sub(r"[A-Z]+(?:-[A-Z]+)+-\d+", "CODE", text)              # FB-STD-KYC-0003
    text = re.sub(rf"\b(Standards|Guidelines) {re.escape(number)}\b", r"\1 N", text)
    text = re.sub(rf"\b(Rule|Protocol|Clause|Guideline|Standard) {re.escape(number)}\.", r"\1 N.", text)
    return re.sub(r"Extended Operational Protocol \d+|REG-\d+", "EXT", text)


def _deduplicate(chunks: list[Chunk]) -> list[Chunk]:
    """Exact repeats (mostly FAQs, each printed ten times) collapse into the first copy."""
    seen: dict[str, Chunk] = {}
    for chunk in chunks:
        if chunk.text in seen:
            seen[chunk.text].also_in.append(chunk.section)
            continue
        seen[chunk.text] = chunk
        key = f"{chunk.source}|{chunk.page}|{chunk.section}|{chunk.text}"
        chunk.chunk_id = f"{Path(chunk.source).stem}-{hashlib.sha1(key.encode()).hexdigest()[:12]}"
    return list(seen.values())
