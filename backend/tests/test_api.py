from fastapi.testclient import TestClient

from app.main import create_app


def ask(client, question, **extra):
    return client.post("/api/chat", json={"question": question, **extra})


def test_health_and_status(client):
    assert client.get("/health").json() == {"status": "ok", "ready": True}
    status = client.get("/api/status").json()
    assert len(status["documents"]) == 6 and status["answer_mode"] == "extractive"


def test_chat_returns_answer_and_sources(client):
    body = ask(client, "What is the minimum fixed deposit amount?").json()
    assert body["status"] == "answered" and "₹1,000" in body["answer"] and body["sources"]
    assert body["conversation_id"]


def test_invalid_input_is_rejected(client):
    assert ask(client, "   ").status_code == 422
    assert ask(client, "x" * 501).status_code == 422
    assert client.post("/api/chat", json={}).status_code == 422
    assert client.post("/api/chat", content="not json").status_code == 422


def test_search_failure_returns_503_without_details(client, pipeline, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("secret database path")
    monkeypatch.setattr(pipeline.retriever, "search", broken)
    response = ask(client, "What is the UPI limit?")
    assert response.status_code == 503 and "secret" not in response.text


def test_missing_index_reports_degraded(settings, tmp_path):
    broken = type(settings)()
    broken.data_dir, broken.vector_dir = tmp_path, tmp_path / "v"
    with TestClient(create_app(broken)) as test_client:
        assert test_client.get("/health").json()["status"] == "degraded"
        assert ask(test_client, "hello there").status_code == 503


def test_only_listed_documents_are_served(client):
    assert client.get("/api/documents/sample_1.pdf").headers["content-type"] == "application/pdf"
    assert client.get("/api/documents/..%2F.env").status_code == 404
    assert client.get("/api/documents/other.pdf").status_code == 404


def test_reset_clears_history(client, pipeline):
    ask(client, "What is the interest rate for a fixed deposit?", conversation_id="r")
    assert client.delete("/api/conversations/r").status_code == 204
    assert "r" not in pipeline.conversations.sessions


def test_rate_limit(client):
    codes = [ask(client, "What is the UPI limit?").status_code for _ in range(31)]
    assert codes[-1] == 429 and codes[0] == 200
