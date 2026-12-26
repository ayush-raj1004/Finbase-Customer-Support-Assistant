"""Hybrid retrieval (vectors + BM25, fused by rank) with a relevance gate."""
import re
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from app.services.embeddings import Embedder
from app.services.vector_store import VectorStore

STOPWORDS = set("a an the is are was were be been do does did i my me we our you your it its of on in to for from "
                "and or with at by as if can could will would should what which who when where why how much many "
                "there this that these those am any have has had get about after before finbase tell please".split())
# Small, readable synonym list so everyday wording can reach the policy wording.
SYNONYMS = {"close": "foreclosure", "closing": "foreclosure", "break": "premature", "fail": "failed",
            "fails": "failed", "documents": "document", "refund": "reversal", "scam": "fraud", "fd": "fixed deposit"}
CATEGORY_HINTS = {
    "personal_loans": r"\b(loan|emi|foreclos\w*|prepay\w*|cibil|borrow\w*)",
    "credit_cards": r"\b(credit card|neo|luxe|metal|lounge|cashback|forex|markup)",
    "payments_upi": r"\b(upi|reversal|chargeback|refund|merchant)",
    "savings_banking": r"\b(savings|atm|neft|imps|rtgs|debit card|minimum balance)",
    "fixed_deposits_wealth": r"\b(fd|fixed deposit|tds|sip|mutual|gold|crypto\w*|bitcoin|senior citizen)",
    "kyc_security": r"\b(kyc|fraud|dormant|aadhaar|pan card|verification|helpline|2fa)",
}
# "<something> loan" style products that must literally exist in the knowledge base.
PRODUCT_NOUNS = ("loan", "insurance", "mortgage", "account", "card")
GENERIC_MODIFIERS = STOPWORDS | set("personal credit debit savings new existing same another one first second take "
                                    "taking apply close closing open opening pay paying physical virtual bank "
                                    "dormant inactive lost stolen block freeze linked full minimum".split())


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower().replace(",", ""))
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in words if w not in STOPWORDS]


def expand(query: str) -> str:
    extra = [SYNONYMS[w] for w in re.findall(r"[a-z]+", query.lower()) if w in SYNONYMS]
    return f"{query} {' '.join(extra)}".strip()


def categories_in(query: str) -> list[str]:
    return [name for name, pattern in CATEGORY_HINTS.items() if re.search(pattern, query.lower())]


@dataclass
class Hit:
    chunk_id: str
    text: str
    metadata: dict
    similarity: float
    score: float


class Retriever:
    def __init__(self, store: VectorStore, embedder: Embedder, top_k: int = 5, min_similarity: float = 0.32,
                 use_vectors: bool = True, use_bm25: bool = True, use_boosts: bool = True):
        self.store, self.embedder, self.top_k, self.min_similarity = store, embedder, top_k, min_similarity
        self.use_vectors, self.use_bm25, self.use_boosts = use_vectors, use_bm25, use_boosts
        records = store.all()
        if not records:
            raise RuntimeError("Vector store is empty. Run: python -m scripts.ingest_documents")
        self.records = {r["id"]: r for r in records}
        self.ids = list(self.records)
        self.bm25 = BM25Okapi([tokenize(self.records[i]["text"]) for i in self.ids])
        self.corpus = " ".join(r["text"].lower() for r in records)

    def unknown_product(self, query: str) -> str | None:
        """Catch look-alike questions, e.g. 'home loan' when only personal loans exist."""
        lowered = query.lower()
        for noun in PRODUCT_NOUNS:
            for modifier in re.findall(rf"\b([a-z]+)[ -]{noun}s?\b", lowered):
                if modifier not in GENERIC_MODIFIERS and not re.search(rf"\b{modifier}[ -]{noun}", self.corpus):
                    return f"{modifier} {noun}"
        return None

    def search(self, query: str, top_k: int | None = None) -> list[Hit]:
        """Best chunks for the query, or an empty list when nothing is relevant enough."""
        top_k = top_k or self.top_k
        if self.unknown_product(query):
            return []
        expanded = expand(query)
        vector = self.embedder.embed([expanded])[0]
        similarities = dict(self.store.search(vector, len(self.ids)))
        if not similarities or max(similarities.values()) < self.min_similarity:
            return []

        rankings = []
        if self.use_vectors:
            rankings.append(sorted(similarities, key=similarities.get, reverse=True)[:30])
        if self.use_bm25:
            scores = self.bm25.get_scores(tokenize(expanded))
            order = sorted(range(len(self.ids)), key=lambda n: scores[n], reverse=True)[:30]
            rankings.append([self.ids[n] for n in order if scores[n] > 0])
        fused: dict[str, float] = {}
        for ranking in rankings:
            for rank, chunk_id in enumerate(ranking):
                fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (60 + rank)

        if self.use_boosts:
            wanted = categories_in(query)
            for chunk_id in fused:
                metadata = self.records[chunk_id]["metadata"]
                if metadata["category"] in wanted:            # a soft boost, never a hard filter
                    fused[chunk_id] *= 1.3
                if metadata["kind"] == "boilerplate":         # template text should rarely win
                    fused[chunk_id] *= 0.7
        best = sorted(fused, key=fused.get, reverse=True)[:top_k]
        return [Hit(i, self.records[i]["text"], self.records[i]["metadata"],
                    similarities.get(i, 0.0), fused[i]) for i in best]
