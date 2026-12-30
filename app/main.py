import uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from langgraph.types import Command
from pydantic import BaseModel
from . import db, planner, tools
from .graph import graph

app = FastAPI(title="Checkpoint")

class Task(BaseModel):
    text: str

class Decision(BaseModel):
    approve: bool
    args: dict | None = None
    note: str = ""

def drive(run, payload):
    cfg = {"configurable": {"thread_id": run["id"]}}
    try:
        graph.invoke(payload, cfg)
        snap = graph.get_state(cfg)
        run.update(snap.values)
        run["status"] = "pending" if snap.next else ("done" if run["decision"]["approve"] else "rejected")
        run.pop("error", None)
    except Exception as e:
        run.update(status="failed", error=str(e) if isinstance(e, ValueError) else "Something went wrong on the server")
    db.put("run:" + run["id"], run)
    return run

@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

@app.get("/api/state")
def state():
    return {"mode": planner.MODE, "runs": db.runs(), "world": db.get("world")}

@app.post("/api/runs")
def submit(task: Task):
    if not task.text.strip():
        raise HTTPException(400, "Describe a task first")
    run = {"id": uuid.uuid4().hex[:8], "text": task.text[:500], "status": "running"}
    return drive(run, {"text": run["text"]})

@app.delete("/api/runs/{rid}")
def remove(rid: str):
    """Hide a finished task. The record stays, so the audit trail is kept."""
    with db.lock:
        run = db.get("run:" + rid)
        if not run or run["status"] == "pending":
            raise HTTPException(409, "Approve or reject the task before deleting it")
        db.put("run:" + rid, {**run, "hidden": True})
    return {"ok": True}

@app.post("/api/runs/{rid}/decision")
def decide(rid: str, d: Decision):
    run = db.get("run:" + rid)
    if not run or run["status"] != "pending":
        raise HTTPException(409, "This run is not waiting for approval")
    if d.approve and d.args:
        try:
            tools.check(run["tool"], d.args)
        except ValueError as e:
            raise HTTPException(400, str(e))
    run = db.claim("run:" + rid)
    if not run:
        raise HTTPException(409, "This run is not waiting for approval")
    return drive(run, Command(resume=d.model_dump()))
