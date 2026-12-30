import json, os, re
import httpx
from . import db

PROMPT = """Pick one tool for the request. Tools: lookup_order(order_id), refund_order(order_id, amount),
delete_user(user_id), send_email(to, body),
answer(text). Use answer for questions and chat, and put your full reply in text. Reply as JSON: {"tool": str, "args": object, "confidence": 0-1}.
Never claim an action was done when using answer.
You have no live data or web access. Never state recent scores, news or dates of events as fact; say you cannot check them."""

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
    return "answer", {"text": "Demo mode has no AI model, so I can only handle orders, users and emails. Add a Groq key to ask anything."}, 1.0

def parse(content):
    d = json.loads(content)
    c, a = d.get("confidence"), d.get("args")
    return str(d.get("tool")), a if isinstance(a, dict) else {}, c if isinstance(c, (int, float)) and 0 <= c <= 1 else 0

def messages(text):
    data = json.dumps(db.get("world"))
    return [{"role": "system", "content": PROMPT + " Sandbox data: " + data}, {"role": "user", "content": text}]

def ollama(text):
    r = httpx.post(os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat", timeout=120, json={
        "model": os.getenv("OLLAMA_MODEL", "llama3.2"), "stream": False, "format": "json", "messages": messages(text)})
    r.raise_for_status()
    return parse(r.json()["message"]["content"])

def groq(text):
    r = httpx.post("https://api.groq.com/openai/v1/chat/completions", timeout=60,
        headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"].strip()},
        json={"model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), "messages": messages(text),
              "response_format": {"type": "json_object"}})
    r.raise_for_status()
    return parse(r.json()["choices"][0]["message"]["content"])

MODE = os.getenv("PLANNER") or ("groq" if os.getenv("GROQ_API_KEY") else "demo")
plan = {"groq": groq, "ollama": ollama}.get(MODE, demo)
