"""Everything the desk remembers, in one SQLite file. No tokens or keys are ever written here."""
import json
import sqlite3
import threading
from datetime import datetime, timezone


class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.lock = threading.RLock()
        self.db.execute("CREATE TABLE IF NOT EXISTS kv (run TEXT, key TEXT, value TEXT, PRIMARY KEY (run, key))")
        self.db.execute("CREATE TABLE IF NOT EXISTS actions (run TEXT, key TEXT, state TEXT, args TEXT, result TEXT, at TEXT, PRIMARY KEY (run, key))")
        self.db.execute("CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, run TEXT, week INTEGER, kind TEXT, body TEXT, at TEXT)")

    def _q(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def get(self, run, key, default=None):
        rows = self._q("SELECT value FROM kv WHERE run=? AND key=?", (run, key))
        return json.loads(rows[0][0]) if rows else default

    def put(self, run, key, value):
        self._q("INSERT OR REPLACE INTO kv VALUES (?,?,?)", (run, key, json.dumps(value)))

    def first(self, run, key, value):
        """Store only if absent; returns the stored value (used for tick idempotency and filed outlooks)."""
        self._q("INSERT OR IGNORE INTO kv VALUES (?,?,?)", (run, key, json.dumps(value)))
        return self.get(run, key)

    def action(self, run, key):
        rows = self._q("SELECT state, result FROM actions WHERE run=? AND key=?", (run, key))
        return (rows[0][0], json.loads(rows[0][1] or "null")) if rows else None

    def begin_action(self, run, key, args):
        self._q("INSERT OR REPLACE INTO actions VALUES (?,?,?,?,?,?)", (run, key, "pending", json.dumps(args), None, _now()))

    def end_action(self, run, key, state, result):
        self._q("UPDATE actions SET state=?, result=?, at=? WHERE run=? AND key=?", (state, json.dumps(result, default=str), _now(), run, key))

    def count_actions(self, run, prefix):
        """Done or ambiguous (pending) both count: an officer may already have gone."""
        return self._q("SELECT COUNT(*) FROM actions WHERE run=? AND key LIKE ? AND state != 'failed'", (run, prefix + "%"))[0][0]

    def note(self, run, week, kind, body):
        self._q("INSERT INTO log (run, week, kind, body, at) VALUES (?,?,?,?,?)", (run, week, kind, json.dumps(body, default=str), _now()))

    def export(self, run) -> dict:
        return {
            "run_id": run,
            "memory": {k: json.loads(v) for k, v in self._q("SELECT key, value FROM kv WHERE run=?", (run,))},
            "actions": [{"key": k, "state": s, "args": json.loads(a), "result": json.loads(r or "null"), "at": t}
                        for k, s, a, r, t in self._q("SELECT key, state, args, result, at FROM actions WHERE run=?", (run,))],
            "log": [{"week": w, "kind": k, "body": json.loads(b), "at": t}
                    for w, k, b, t in self._q("SELECT week, kind, body, at FROM log WHERE run=? ORDER BY id", (run,))],
        }


def _now():
    return datetime.now(timezone.utc).isoformat()
