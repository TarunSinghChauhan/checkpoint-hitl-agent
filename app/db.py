import json, os, sqlite3, threading

conn = sqlite3.connect(os.getenv("DB_PATH", "checkpoint.db"), check_same_thread=False)
lock = threading.RLock()
SEED = {"orders": {"1042": {"amount": 40, "status": "paid"}, "1043": {"amount": 900, "status": "paid"}},
        "users": {"7": {"name": "Asha", "active": False}, "8": {"name": "Ravi", "active": True}},
        "emails": {}}

with lock, conn:
    conn.execute("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)")

def get(k, default=None):
    with lock:
        row = conn.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return json.loads(row[0]) if row else default

def put(k, v):
    with lock, conn:
        conn.execute("REPLACE INTO kv VALUES(?,?)", (k, json.dumps(v)))

def runs():
    with lock:
        rows = conn.execute("SELECT v FROM kv WHERE k LIKE 'run:%' ORDER BY rowid DESC").fetchall()
    return [v for v in (json.loads(r[0]) for r in rows) if not v.get("hidden")]

if get("world") is None:
    put("world", SEED)
