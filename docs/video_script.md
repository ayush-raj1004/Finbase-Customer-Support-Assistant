# Five-minute video script

Record with OBS Studio. Practise once with a timer. Add your Gemini results only after you run them.

Prepare: app open in a fresh chat, README architecture diagram, `chunking.py`, evaluation report.

| Time | Screen | Say |
|---|---|---|
| 0:00-0:30 | App home | "I built a support assistant for a FinTech. Customers ask about deposits, UPI, cards, savings, loans and KYC. In finance a wrong number is harmful, so every answer comes from the documents with sources." |
| 0:30-1:15 | Diagram | "React calls FastAPI. PDFs are chunked and stored in ChromaDB. For each question I search by meaning and by keywords, then Gemini writes the answer from those chunks only. The backend adds the citations." |
| 1:15-2:00 | chunking.py | "The data was tricky. Six hundred FAQs were really sixty. The rupee symbol was broken because of the font. Some FAQs cite the wrong section. I chunk by section, keep table headers with values, and never guess a cut-off amount." |
| 2:00-2:40 | retriever.py | "I use MiniLM embeddings on ONNX, which is light enough for a free server. BM25 helps with codes like U69. If nothing is relevant, I refuse before calling the model." |
| 2:40-3:20 | Evaluation report | "On my development questions recall at 5 was 0.945, on held-out questions 0.862. These measure retrieval. I wrote the questions myself, and one NRI question is still not refused without the LLM. The app also rejects AI answers with uncited or unsupported numbers." |
| 3:20-4:30 | App | Ask the four questions below |
| 4:30-5:00 | README | "The main trade-off is simple rules over heavier models. Next I would add a reranker, a bigger independent test set and streaming. Thank you." |

## Demo questions
1. "What are the foreclosure charges for a personal loan?" Open a source and the PDF page. Point to 3% before 24 months and 1.5% after, plus GST.
2. "Is there any GST on it?" Shows the follow-up.
3. "A merchant UPI payment failed. From which day do I get delay compensation?" With Gemini it should report T+2 and T+5. **Try it before recording.**
4. "Does FinBase offer a 30-year home loan?" Shows the refusal.

## Interview questions to prepare
| Question | Short answer |
|---|---|
| Why not send all PDFs to the LLM? | Cost, speed, weaker citations and more noise |
| What is RRF? | It merges rankings by position, so scores on different scales need no tuning |
| Why 800 characters? | Fits the model's 256 tokens; tested against 500 and 1200 |
| How do you stop hallucination? | Relevance gate, strict prompt, citation and number checks, fallback |
| What can still go wrong? | A real number applied to the wrong condition |
