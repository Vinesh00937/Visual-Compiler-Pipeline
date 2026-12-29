"""API integration tests (FastAPI TestClient)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


def test_compile_endpoint():
    r = client.post("/api/compile", json={"source": "int a = 1 + 2;\nprint(a);"})
    assert r.status_code == 200
    assert r.json()["success"] is True


def test_grammar_endpoint():
    r = client.get("/api/grammar")
    assert r.status_code == 200
    assert "E" in r.json()["first"]


def test_history_roundtrip():
    client.post("/api/compile", json={"source": "int a = 1;\nprint(a);"})
    rows = client.get("/api/history?limit=5").json()
    assert rows
    one = client.get(f"/api/history/{rows[0]['id']}").json()
    assert one["source"].startswith("int a")
