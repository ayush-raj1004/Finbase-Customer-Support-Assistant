# Architecture

```mermaid
flowchart TD
  subgraph Indexing["Indexing (once, at build or first start)"]
    P[6 PDFs] --> L[document_loader: text, tables, pages]
    L --> C[preprocessing + chunking]
    C --> E[embeddings: MiniLM ONNX]
    E --> V[(ChromaDB)]
  end
  subgraph Query["Each question"]
    U[React UI] -->|POST /api/chat| A[FastAPI]
    A --> M[conversation: resolve follow-up]
    M --> R[retriever: vectors + BM25 + gate]
    V --> R
    R -->|nothing relevant| N[Not found]
    R --> G{Gemini key?}
    G -->|yes| LLM[Gemini]
    LLM --> K[check citations and numbers]
    K -->|fails| X[policy excerpts]
    G -->|no| X
    K -->|passes| S[citation_service]
    X --> S
    S --> U
  end
```

## Decisions to defend in an interview
| Decision | Reason |
|---|---|
| Custom chunker instead of LangChain | The documents have clear headings, FAQs and tables; about 200 lines is easy to explain |
| ONNX instead of PyTorch | Same model, much smaller; the server used about 395 MB after a few requests here |
| Hybrid search | Error codes and exact terms need keywords; paraphrases need vectors |
| Backend builds citations | An LLM can invent a page number; stored metadata cannot |
| Refuse before calling the LLM | Cheaper and safer for off-topic questions |
| One Docker service | One public URL, no CORS setup |
| FAQ wrong section numbers removed | Loan FAQs cite 4.2 for foreclosure; the real section is 6.2 |

## Differences between the reference guide and the assignment
The assignment document is followed where they differ. It asks for a small evaluation set and a simple interface; 20-30 questions and React come from the guide and were adopted. The guide's `google-generativeai` package is deprecated, so `google-genai` is used.
