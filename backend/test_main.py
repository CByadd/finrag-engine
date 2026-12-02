from fastapi.testclient import TestClient

import main
from main import app

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

def test_ask_streams_text():
    r = client.post("/ask", json={"question": "test question"})
    assert r.status_code == 200
    assert len(r.text.strip()) > 0

def test_clear_rejected_while_pipeline_busy():
    assert main._pipeline_lock.acquire(blocking=False)
    try:
        r = client.post("/clear")
        assert r.status_code == 409
    finally:
        main._pipeline_lock.release()

if __name__ == "__main__":
    test_health()
    test_ask_streams_text()
    test_clear_rejected_while_pipeline_busy()
    print("Phase 0 backend self-check passed.")

