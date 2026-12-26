"""Question -> retrieval -> LLM (or verbatim passages) -> checks -> citations."""
import logging

from app.services import citation_service, llm_service
from app.services.conversation import ConversationStore
from app.services.retriever import Hit, Retriever, expand, tokenize

logger = logging.getLogger(__name__)

ABSTAIN = ("I couldn't find information about this in the FinBase knowledge base. "
           "Please contact FinBase customer support for clarification.")


class RagPipeline:
    def __init__(self, retriever: Retriever, llm=None):
        self.retriever = retriever
        self.llm = llm
        self.conversations = ConversationStore()

    def answer(self, question: str, conversation_id: str) -> dict:
        standalone = self.conversations.resolve(conversation_id, question)
        hits = self.retriever.search(standalone)
        if not hits:
            result = self._not_found()
        else:
            result = self._generate(standalone, hits)
        if result["status"] != "not_found":
            self.conversations.remember(conversation_id, question, standalone)
        confidence = None
        if result["sources"]:
            confidence = "high" if max(h.similarity for h in hits) >= 0.55 else "medium"
        return {**result, "confidence": confidence, "conversation_id": conversation_id,
                "standalone_question": standalone}

    def _not_found(self, mode: str = "none", warnings: list[str] | None = None) -> dict:
        return {"answer": ABSTAIN, "sources": [], "grounded": True, "status": "not_found",
                "mode": mode, "warnings": warnings or []}

    def _generate(self, question: str, hits: list[Hit]) -> dict:
        warnings: list[str] = []
        if self.llm:
            try:
                text = self.llm.generate(llm_service.SYSTEM_PROMPT, llm_service.build_prompt(question, hits))
            except Exception:  # network, quota, timeout: degrade instead of crashing
                logger.exception("LLM call failed")
                warnings.append("The AI model is unavailable, so matching policy text is shown instead.")
            else:
                if text.strip().strip(".") == llm_service.NOT_FOUND:
                    return self._not_found("llm")
                numbers = citation_service.cited_numbers(text, len(hits))
                unsupported = llm_service.unsupported_numbers(
                    text, question, [hits[n - 1].text for n in numbers])
                if numbers and not unsupported:
                    return {"answer": text, "status": "answered", "mode": "llm", "grounded": True,
                            "sources": [citation_service.build_source(n, hits[n - 1]) for n in numbers],
                            "warnings": []}
                logger.warning("Rejected LLM answer: citations=%s unsupported=%s", numbers, unsupported)
                warnings.append("The AI answer failed the source check, so matching policy text is shown instead.")
        return self._extract(question, hits, warnings)

    def _extract(self, question: str, hits: list[Hit], warnings: list[str]) -> dict:
        """No LLM: quote the best matching passages whole, so lists and conditions stay together."""
        passages = []
        for hit in hits:
            body = hit.text.split("\n")[1:]
            if hit.metadata["kind"] == "faq":
                body = [" ".join(body).split("Answer: ", 1)[-1]]
            passages.append("\n".join(body))
        embedder = self.retriever.embedder
        query = embedder.embed([expand(question)])[0]
        vectors = embedder.embed(passages)
        terms = set(tokenize(expand(question)))
        scores = [float(v @ query) + 0.25 * len(terms & set(tokenize(p))) / max(len(terms), 1) - 0.03 * n
                  for n, (v, p) in enumerate(zip(vectors, passages))]
        chosen = sorted(sorted(range(len(passages)), key=scores.__getitem__, reverse=True)[:3])
        answer = "Here is what the FinBase documents say:\n\n" + "\n\n".join(
            f"{passages[i]} [{i + 1}]" for i in chosen)
        return {"answer": answer, "status": "answered", "mode": "extractive", "grounded": True,
                "sources": [citation_service.build_source(i + 1, hits[i]) for i in chosen], "warnings": warnings}
