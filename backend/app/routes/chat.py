import logging
import time
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.schemas.chat_schema import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)
router = APIRouter()

RATE_LIMIT, WINDOW_S = 30, 60                       # protects the free LLM quota on a public URL
_recent: dict[str, deque] = defaultdict(deque)


def _check_rate(client: str) -> None:
    now, calls = time.monotonic(), _recent[client]
    while calls and now - calls[0] > WINDOW_S:
        calls.popleft()
    if len(calls) >= RATE_LIMIT:
        raise HTTPException(429, "Too many questions. Please wait a minute.")
    calls.append(now)


def _pipeline(request: Request):
    pipeline = request.app.state.pipeline
    if pipeline is None:
        raise HTTPException(503, "The knowledge base is not ready. Check the server logs.")
    return pipeline


@router.get("/health")
def health(request: Request) -> dict:
    ready = request.app.state.pipeline is not None
    return {"status": "ok" if ready else "degraded", "ready": ready}


@router.get("/api/status")
def status(request: Request) -> dict:
    pipeline = _pipeline(request)
    records = pipeline.retriever.records.values()
    return {"chunks": len(pipeline.retriever.records),
            "documents": sorted({r["metadata"]["source"] for r in records}),
            "answer_mode": "llm" if pipeline.llm else "extractive"}


@router.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request) -> dict:
    pipeline = _pipeline(request)
    _check_rate(request.client.host if request.client else "unknown")
    started = time.perf_counter()
    try:
        result = pipeline.answer(body.question, body.conversation_id)
    except Exception:
        logger.exception("Chat request failed")
        raise HTTPException(503, "Search is temporarily unavailable. Please try again.")
    logger.info("chat status=%s mode=%s ms=%.0f", result["status"], result["mode"],
                (time.perf_counter() - started) * 1000)
    return result


@router.delete("/api/conversations/{conversation_id}", status_code=204)
def reset_conversation(conversation_id: str, request: Request) -> None:
    _pipeline(request).conversations.reset(conversation_id)


@router.get("/api/documents/{name}")
def document(name: str, request: Request) -> FileResponse:
    allowed = {p.name: p for p in request.app.state.settings.data_dir.glob("*.pdf")}
    if name not in allowed:                         # only exact file names, so no path tricks
        raise HTTPException(404, "Document not found")
    return FileResponse(allowed[name], media_type="application/pdf", content_disposition_type="inline")
