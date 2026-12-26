# Setup on Windows (PowerShell)

## 1. Install
- Python 3.11 (you have 3.11.5)
- Node.js 22 LTS (or at least 20.19): https://nodejs.org
- Git, VS Code
- Microsoft Visual C++ Redistributable (x64), needed by ONNX Runtime

Check: `python --version`, `node --version`, `git --version`

## 2. Backend
Unzip, open the folder `finbase-customer-support-assistant` in VS Code, open a terminal.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m scripts.download_model      # about 91 MB, one time
copy .env.example .env
python -m scripts.ingest_documents    # builds the index, under a minute
uvicorn app.main:app --reload
```
If activation is blocked: `Set-ExecutionPolicy -Scope Process RemoteSigned`, then activate again.

Check http://127.0.0.1:8000/health shows `"ready": true`.

## 3. Gemini key
1. Sign in at https://aistudio.google.com/apikey and create a key.
2. Open `backend\.env` and set `GEMINI_API_KEY=your-key`.
3. Stop the server (Ctrl+C) and start it again.
4. Check http://127.0.0.1:8000/api/status shows `"answer_mode": "llm"`.

Never commit `.env` or paste the key into chat.

## 4. Frontend (second terminal)
```powershell
cd frontend
npm ci
npm run dev
```
Open http://localhost:5173

## 5. Tests and evaluation
```powershell
# in backend, with .venv active
python -m pytest -q
python -m app.evaluation.evaluate
python -m app.evaluation.evaluate --llm    # uses Gemini quota, a few minutes
# in frontend
npm test
```

## 6. GitHub
Create an empty repository named `finbase-customer-support-assistant` on github.com, then in the project root:
```powershell
git init -b main
git add .
git status        # make sure .env, .venv, node_modules and models are NOT listed
git commit -m "FinBase RAG support assistant"
git remote add origin https://github.com/ayush-raj1004/finbase-customer-support-assistant.git
git push -u origin main
```
The repository includes the company's PDFs. If you are not sure you may publish them, make the repository private and give ARTH access.

## 7. Deploy on Render
1. Sign in at https://render.com with GitHub.
2. New > Blueprint > choose the repository (`render.yaml` is read automatically).
3. Enter `GEMINI_API_KEY` when asked and deploy.
4. Open the URL, then `/health`. Ask one question for each of the six categories in a private browser window.

The free service sleeps when idle, so the first request is slow; open it before showing it. It has 512 MB of memory and the app used about 395 MB in testing, so watch the logs for out-of-memory restarts. The Docker build has not been tested: if it fails, keep the full error log.

## Troubleshooting
| Problem | Fix |
|---|---|
| `Embedding model missing` | Run `python -m scripts.download_model` in `backend` |
| Checksum mismatch or download error | Retry; if it repeats, share the message (this download could not be tested from my workspace) |
| `DLL load failed` for onnxruntime | Install the Visual C++ Redistributable |
| Answer says the AI model is unavailable | Check the key, model name and quota; see the server terminal |
| Port 8000 busy | `uvicorn app.main:app --port 8001` and update `vite.config.js` |
