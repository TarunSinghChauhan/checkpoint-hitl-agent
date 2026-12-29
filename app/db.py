import json, os, sqlite3, threading

URL = os.getenv("DATABASE_URL")  # set on Vercel; without it, a local SQLite file is used
lock = threading.RLock()
SEED = {"orders": {"1042": {"amount": 40, "status": "paid"}, "1043": {"amount": 900, "status": "paid"}},
        "users": {"7": {"name": "Asha", "active": False}, "8": {"name": "Ravi", "active": True}},
        "emails": {}}

if URL:
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool
    conn = ConnectionPool(URL, min_size=1, max_size=4, check=ConnectionPool.check_connection,
                          kwargs={"autocommit": True, "prepare_threshold": None, "row_factory": dict_row})
else:
    conn = sqlite3.connect(os.getenv("DB_PATH", "checkpoint.db"), check_same_thread=False)

def query(sql, args=()):
    """Run one statement. Returns (rows as tuples, changed row count)."""
    if URL:
        with conn.connection() as c:
            cur = c.execute(sql.replace("?", "%s"), args)
            rows = [tuple(r.values()) for r in cur.fetchall()] if cur.description else []
            return rows, cur.rowcount
    with lock, conn:
        cur = conn.execute(sql, args)
        return cur.fetchall(), cur.rowcount

query("CREATE TABLE IF NOT EXISTS runs_kv(k TEXT PRIMARY KEY, v TEXT, n BIGINT)")

def get(k, default=None):
    rows, _ = query("SELECT v FROM runs_kv WHERE k=?", (k,))
    return json.loads(rows[0][0]) if rows else default

def put(k, v):
    query("INSERT INTO runs_kv VALUES(?,?,(SELECT COALESCE(MAX(n),0)+1 FROM runs_kv)) "
          "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, json.dumps(v)))

def claim(k):
    """Take a pending run. Only one request can win, even across server instances."""
    old = get(k)
    if not old or old["status"] != "pending":
        return None
    _, changed = query("UPDATE runs_kv SET v=? WHERE k=? AND v=?",
                       (json.dumps({**old, "status": "running"}), k, json.dumps(old)))
    return old if changed == 1 else None

def runs():
    rows, _ = query("SELECT v FROM runs_kv WHERE k LIKE ? ORDER BY n DESC", ("run:%",))
    return [v for v in (json.loads(r[0]) for r in rows) if not v.get("hidden")]

if get("world") is None:
    put("world", SEED)
