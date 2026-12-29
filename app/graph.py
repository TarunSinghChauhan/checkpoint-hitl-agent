from datetime import datetime, timezone
from typing import TypedDict
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from . import db, planner, risk, tools

class State(TypedDict, total=False):
    text: str
    tool: str
    args: dict
    confidence: float
    level: str
    why: str
    decision: dict
    result: str
    log: list

def note(s, event):
    return s.get("log", []) + [{"ts": datetime.now(timezone.utc).isoformat(), "event": event}]

def plan(s):
    tool, args, conf = planner.plan(s["text"])
    tools.check(tool, args)
    level, why = risk.assess(tool, args, conf)
    return {"tool": tool, "args": args, "confidence": conf, "level": level, "why": why,
            "log": note(s, f"Planned {tool}. {why}")}

def gate(s):
    if s["level"] == "low":
        return {"decision": {"approve": True}, "log": note(s, "Approved automatically")}
    d = interrupt({"why": s["why"]})  # the graph stops here until a person decides
    args = d.get("args") or s["args"]
    verb = "Approved" if d["approve"] else "Rejected"
    edited = f" with edited arguments {args}" if args != s["args"] else ""
    return {"decision": d, "args": args, "log": note(s, f"{verb} by reviewer{edited}. {d.get('note', '')}")}

def execute(s):
    if not s["decision"]["approve"]:
        return {"result": "Nothing was run"}
    out = tools.run(s["tool"], s["args"])
    return {"result": out, "log": note(s, out)}

g = StateGraph(State)
for name, fn in [("plan", plan), ("gate", gate), ("execute", execute)]:
    g.add_node(name, fn)
g.add_edge(START, "plan"); g.add_edge("plan", "gate"); g.add_edge("gate", "execute"); g.add_edge("execute", END)
if db.URL:
    from langgraph.checkpoint.postgres import PostgresSaver
    saver = PostgresSaver(db.conn)
    saver.setup()
else:
    saver = SqliteSaver(db.conn)
graph = g.compile(checkpointer=saver)
