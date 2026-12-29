import json, os, re
import httpx
from . import db

PROMPT = """Pick one tool for the request. Tools: lookup_order(order_id), refund_order(order_id, amount),
delete_user(user_id), send_email(to, body). Reply as JSON: {"tool": str, "args": object, "confidence": 0-1}.
Use tool "none" if nothing fits."""

def demo(text):
    t = text.lower()
    num = re.search(r"(?:order|user)\s*#?(\d+)", t)
    n = num.group(1) if num else ""
    mail = re.search(r"[\w.+-]+@[\w-]+\.\w+", text)
    if mail:
        return "send_email", {"to": mail.group(), "body": text}, 0.9
    if "refund" in t and n:
        amt = re.search(r"\$\s*(\d+(?:\.\d+)?)", t)
        full = db.get("world")["orders"].get(n, {}).get("amount", 0)
        return "refund_order", {"order_id": n, "amount": float(amt.group(1)) if amt else full}, 0.9
    if ("delete" in t or "remove" in t) and n:
        return "delete_user", {"user_id": n}, 0.9
    if "order" in t and n:
        return "lookup_order", {"order_id": n}, 0.95
    return "none", {}, 0.0

def ollama(text):
    r = httpx.post(os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat", timeout=120, json={
        "model": os.getenv("OLLAMA_MODEL", "llama3.2"), "stream": False, "format": "json",
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}]})
    r.raise_for_status()
    d = json.loads(r.json()["message"]["content"])
    c, a = d.get("confidence"), d.get("args")
    return str(d.get("tool")), a if isinstance(a, dict) else {}, c if isinstance(c, (int, float)) and 0 <= c <= 1 else 0

MODE = os.getenv("PLANNER", "demo")
plan = ollama if MODE == "ollama" else demo
