"""Single local worker. Commit the trial identity before touching Docker."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from . import causallab, driftscan, runner


def now():
    return datetime.now(UTC).isoformat()


class Store:
    def __init__(self, path):
        self.path = path
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs(
                    id TEXT PRIMARY KEY, started TEXT NOT NULL, ended TEXT,
                    state TEXT NOT NULL, reason TEXT, snapshot TEXT NOT NULL,
                    manifest TEXT NOT NULL, result TEXT, active_trial TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS one_active ON runs((1))
                    WHERE ended IS NULL OR active_trial IS NOT NULL;
                CREATE TABLE IF NOT EXISTS trials(
                    id TEXT PRIMARY KEY, run_id TEXT REFERENCES runs(id),
                    mask INTEGER NOT NULL, attempt INTEGER NOT NULL,
                    started TEXT NOT NULL, ended TEXT NOT NULL, data TEXT NOT NULL,
                    UNIQUE(run_id,mask,attempt));
            """)
            db.execute("""UPDATE runs SET ended=?, state='UNRESOLVED',
                          reason='INTERRUPTED' WHERE ended IS NULL""", (now(),))
            marker = db.execute("SELECT active_trial FROM runs WHERE active_trial IS NOT NULL").fetchone()
        if marker and runner.confirmed_absent(marker[0]):
            with self.db() as db:
                db.execute("UPDATE runs SET active_trial=NULL WHERE active_trial=?", (marker[0],))

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def reserve(self, manifest):
        uid = str(uuid4())
        with self.db() as db:
            db.execute("""INSERT INTO runs(id,started,state,snapshot,manifest)
                          VALUES(?,?,'RUNNING',?,?)""",
                       (uid, now(), driftscan.checkout().model_dump_json(), json.dumps(manifest)))
        return uid

    def history(self):
        with self.db() as db:
            return [dict(row) for row in db.execute("""
                SELECT r.id, r.started, r.ended, r.state, r.reason,
                       count(t.id) AS completed, r.active_trial IS NOT NULL AND
                       r.ended IS NOT NULL AS blocked
                FROM runs r LEFT JOIN trials t ON t.run_id=r.id
                GROUP BY r.id ORDER BY r.started DESC""")]

    def read(self, uid):
        with self.db() as db:
            db.execute("BEGIN")
            record = db.execute("SELECT * FROM runs WHERE id=?", (uid,)).fetchone()
            if not record:
                return None
            item = dict(record)
            item.pop("active_trial")
            for key in ("manifest", "snapshot", "result"):
                if item[key]:
                    item[key] = json.loads(item[key])
            item["trials"] = [
                dict(mask=t["mask"], attempt=t["attempt"], started=t["started"],
                     ended=t["ended"], **json.loads(t["data"]))
                for t in db.execute("SELECT * FROM trials WHERE run_id=? ORDER BY rowid", (uid,))
            ]
            return item

    def execute(self, uid, run):
        snapshot = driftscan.checkout()
        keys = driftscan.compare(snapshot)
        attempts = {}

        def tracked(config):
            mask = sum(1 << i for i, k in enumerate(keys) if config[k] == snapshot.working[k])
            attempts[mask] = attempts.get(mask, 0) + 1
            tid = uuid4()
            start = now()
            with self.db() as db:
                db.execute("UPDATE runs SET active_trial=? WHERE id=?", (tid.hex, uid))
            trial = run(config, trial_id=tid)
            if trial.id != tid:
                raise ValueError("trial identity mismatch")
            with self.db() as db:
                db.execute("INSERT INTO trials VALUES(?,?,?,?,?,?,?)",
                           (str(tid), uid, mask, attempts[mask], start, now(), trial.model_dump_json()))
                if getattr(trial.outcome, "reason", None) != "CLEANUP_FAILED":
                    db.execute("UPDATE runs SET active_trial=NULL WHERE id=?", (uid,))
            return trial

        try:
            result = causallab.investigate(tracked)
            with self.db() as db:
                db.execute("UPDATE runs SET ended=?, state=?, reason=?, result=? WHERE id=?",
                           (now(), result.state, result.reason, result.model_dump_json(), uid))
        except Exception:
            # Never expose exception text or claim success on worker failure.
            with self.db() as db:
                db.execute("""UPDATE runs SET ended=?, state='UNRESOLVED',
                              reason='WORKER_ERROR' WHERE id=?""", (now(), uid))
