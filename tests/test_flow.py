import os
os.environ["DB_PATH"] = ":memory:"
from fastapi.testclient import TestClient
from app.main import app

c = TestClient(app)
new = lambda t: c.post("/api/runs", json={"text": t}).json()
decide = lambda r, **kw: c.post(f"/api/runs/{r['id']}/decision", json=kw)

def test_low_risk_runs_alone():
    assert new("Look up order 1042")["status"] == "done"

def test_big_refund_waits_then_runs_once():
    r = new("Refund order 1043")
    assert r["status"] == "pending"
    assert decide(r, approve=True, args={"order_id": "1043", "amount": 5000}).status_code == 400
    assert decide(r, approve=True, args={"order_id": "1043", "amount": 50}).json()["status"] == "done"
    assert decide(r, approve=True).status_code == 409

def test_reject_changes_nothing():
    r = new("Delete user 7")
    assert decide(r, approve=False).json()["status"] == "rejected"
    assert "7" in c.get("/api/state").json()["world"]["users"]

def test_demo_mode_explains_its_limit():
    assert "Demo mode" in new("make me a sandwich")["result"]

def test_delete_hides_but_keeps_record():
    from app import db
    r = new("Look up order 1042")
    assert c.delete(f"/api/runs/{r['id']}").status_code == 200
    assert r["id"] not in [x["id"] for x in c.get("/api/state").json()["runs"]]
    assert db.get("run:" + r["id"])["log"]
