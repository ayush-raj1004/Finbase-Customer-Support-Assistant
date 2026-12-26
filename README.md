# FinBase AI Customer Support Assistant

A Retrieval-Augmented Generation (RAG) assistant that answers FinTech customer questions from six FinBase policy PDFs, shows the source pages, handles follow-ups and says so when it does not know.

## Problem statement
Customers need quick, correct answers about deposits, UPI, cards, savings, loans and KYC. In finance a confident wrong number is worse than no answer, so every answer must come from the documents and be traceable.

## Project overview
React chat UI, FastAPI backend, local embeddings, ChromaDB, BM25, and Gemini for wording the answer. Without a Gemini key the app still works and quotes the matching policy passages word for word.

## Features
- Answers with document, section and page, plus a link that opens the PDF at that page
- Refuses unsupported questions (for example a home loan)
- Follow-up questions ("What about senior citizens?")
- Hybrid retrieval (vectors + BM25)
- Rejects an AI answer that has no valid citation or contains a number not in the cited text
- Falls back to policy excerpts if the AI service fails
- Rate limit, input validation, tests, automated evaluation, Dockerfile

## Technology stack
| Part | Choice | Why | Limitation |
|---|---|---|---|
| Backend | FastAPI | Validation and `/docs` built in | Single process here |
| PDF | PyMuPDF | Fast, finds tables, gives font names | AGPL licence: check before commercial use |
| Embeddings | all-MiniLM-L6-v2 on ONNX Runtime | Free, local, no PyTorch, fits small servers | 256-token input, English focus |
| Vector DB | ChromaDB | Persistent, metadata, no server | Local to one instance |
| Keyword search | rank-bm25 | Matches codes such as U69 | Held in memory |
| LLM | Gemini (`google-genai`) | Accessible API | Network latency, quota, cost beyond free limits |
| Frontend | React + Vite | Small and quick | No server rendering |

## System architecture
See [docs/architecture.md](docs/architecture.md).

## RAG pipeline
PDF → text and tables with page numbers → cleaning → section chunks → embeddings → ChromaDB → hybrid retrieval → relevance gate → Gemini → citation and number check → answer with sources.

## Dataset
Six PDFs, 152 pages, 144 unique chunks. Details in [docs/dataset_inspection.md](docs/dataset_inspection.md).

## Document preprocessing
- The ₹ symbol is drawn with the ZapfDingbats font and extracts as `I` or `■`. It is replaced by font, so real letters are never changed.
- Two amounts are cut off in the source PDFs. They are flagged, never guessed.
- Markdown marks and repeated spaces are removed. Values are not edited.

## Chunking strategy
- One chunk group per section or subsection, up to 800 characters, with the document and section title on top.
- Tables become `Header: value` rows.
- One chunk per unique FAQ (600 printed, 60 distinct); repeats are recorded in `also_in`.
- Template sections that differ only in their numbering are kept once.
- No overlap: chunks end at paragraph or row boundaries and repeat their heading. Overlap was not tested.
- 500, 800 and 1200 characters were compared; 800 had slightly the best recall.

## Embedding model
`sentence-transformers/all-MiniLM-L6-v2`, ONNX export from `Xenova/all-MiniLM-L6-v2` (revision 751bff3), 384 dimensions, mean pooling, normalised. The same model embeds documents and questions.

## Vector database
ChromaDB, cosine distance, stored in `backend/vector_store`. A manifest skips re-indexing when nothing changed; re-running never duplicates.

## Retrieval strategy
Vector and BM25 rankings are merged with Reciprocal Rank Fusion, with a small boost for the matching product category and a penalty for template text. Top 5. The question is refused if the best similarity is under 0.32, or if it names a product (such as "car loan") that the documents never mention.

## LLM and prompt strategy
The prompt (in `app/services/llm_service.py`) allows only the numbered sources, requires citations, asks for both values when sources disagree, treats document and user text as data, and returns `NOT_FOUND` when unsupported. Citations are built by the backend from stored metadata.

## API documentation
Interactive docs: `http://127.0.0.1:8000/docs`

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Is the service ready |
| GET | `/api/status` | Documents, chunk count, answer mode |
| POST | `/api/chat` | Ask a question |
| DELETE | `/api/conversations/{id}` | Forget a chat |
| GET | `/api/documents/{name}` | Open a source PDF |

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/chat -ContentType "application/json" `
  -Body '{"question":"What is the minimum fixed deposit amount?","conversation_id":"demo"}'
```

The response has `answer`, `sources`, `status` (`answered` or `not_found`), `mode` (`llm`, `extractive`, `none`), `grounded`, `confidence`, `warnings`, `standalone_question` and `conversation_id`.

## Installation, environment variables and running
Step-by-step Windows guide: [SETUP_WINDOWS.md](SETUP_WINDOWS.md).

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | empty | Enables AI answers |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Model ID |
| `LLM_TIMEOUT_SECONDS` | 30 | LLM timeout |
| `TOP_K` | 5 | Chunks sent to the LLM |
| `MIN_SIMILARITY` | 0.32 | Refusal threshold |
| `MAX_CHUNK_CHARS` | 800 | Chunk size |
| `VECTOR_DB_PATH` | `vector_store` | Index folder |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | CORS |

Backend (from `backend`): `uvicorn app.main:app --reload`
Frontend (from `frontend`): `npm run dev`

## Evaluation methodology and results
Summary below, full report in [docs/evaluation_report.md](docs/evaluation_report.md). Retrieval does not use the LLM; answers were measured with and without it.

| Retrieval | Development (28) | Held-out (14) |
|---|---|---|
| Recall@5 | 0.945 | 0.862 |
| MRR | 0.936 | 0.833 |

| Answers | Without LLM, dev | Without LLM, held-out | Gemini, dev | Gemini, held-out |
|---|---|---|---|---|
| Answerable questions with all key facts and right document | 26/26 | 10/10 | 24/26 | 10/10 |
| Unsupported questions refused | 2/2 | 3/4 | 2/2 | 4/4 |

Gemini run: `gemini-3.5-flash-lite`, 26 December 2026. Two development questions fell back to excerpts, so that column is not purely LLM. The questions were written by the author of the code.

## Deployment URL
Live demo: https://finbase-customer-support-assistant-010q.onrender.com

Hosted on Render's free plan, which sleeps when idle, so the first request can take 50 seconds or more.

## Limitations
- Gemini answers were checked for key facts, cited document, refusals and numbers only; faithfulness was not graded.
- Gemini can drop one of two conflicting values (evaluation question Q09).
- When Gemini is busy or unreachable, the app shows policy excerpts instead.
- Without an LLM, answers are long excerpts and contradictions are not explained.
- The unknown-product check is a simple rule; "NRI fixed deposit" is not refused without an LLM.
- Chat history is in memory and is lost on restart.
- The number check cannot catch a correct number used in the wrong condition.
- The Docker image has been built and deployed on Render only.
- English only.

## Future improvements
Cross-encoder reranker, LLM query rewriting, streaming, larger independent test set, LLM-graded faithfulness, caching, shared session store.