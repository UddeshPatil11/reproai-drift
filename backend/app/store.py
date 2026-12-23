"""Single local worker. Commit the trial identity before touching Docker."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from . import bugdna, causallab, driftscan, runner, replay
from .awake import active_sweep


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
                CREATE TABLE IF NOT EXISTS seals(
                    run_id TEXT PRIMARY KEY REFERENCES runs(id), checksum TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS provenance(
                    run_id TEXT PRIMARY KEY REFERENCES runs(id), metadata TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS replays(
                    child TEXT PRIMARY KEY REFERENCES runs(id), parent TEXT REFERENCES runs(id));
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

    def reserve(self, manifest, parent=None):
        uid = str(uuid4())
        with self.db() as db:
            db.execute("""INSERT INTO runs(id,started,state,snapshot,manifest)
                          VALUES(?,?,'RUNNING',?,?)""",
                       (uid, now(), driftscan.checkout().model_dump_json(), json.dumps(manifest)))
            link = None
            if parent:
                db.execute("INSERT INTO replays VALUES(?,?)", (uid, parent))
                link = {"id": parent, "sha256": replay.checksum(self.read(parent, db))}
            db.execute("INSERT INTO provenance VALUES(?,?)", (uid, json.dumps(bugdna.provenance(link))))
        return uid

    def parent(self, uid):
        with self.db() as db:
            row = db.execute("SELECT parent FROM replays WHERE child=?", (uid,)).fetchone()
            return row[0] if row else None

    def sealed(self, record):
        with self.db() as db:
            row = db.execute("SELECT checksum FROM seals WHERE run_id=?", (record["id"],)).fetchone()
        if row:
            return row[0] == replay.checksum(record)
        # Prior builds had no seal table. Accept only matching archived evidence.
        from .bugdna import ROOT
        for filename in ("checkout-091e16d5.json", "checkout-S005.json"):
            path = ROOT / "evidence" / filename
            if path.is_file() and replay.load(path)["investigation_sha256"] == replay.checksum(record):
                return True
        return False

    def history(self):
        with self.db() as db:
            return [dict(row) for row in db.execute("""
                SELECT r.id, r.started, r.ended, r.state, r.reason, p.parent AS parent_id,
                       count(t.id) AS completed, r.active_trial IS NOT NULL AND
                       r.ended IS NOT NULL AS blocked
                FROM runs r LEFT JOIN trials t ON t.run_id=r.id
                LEFT JOIN replays p ON p.child=r.id
                GROUP BY r.id ORDER BY r.started DESC""")]

    def read(self, uid, db=None):
        if db is None:
            with self.db() as connection:
                connection.execute("BEGIN")
                return self.read(uid, connection)
        if db is not None:
            record = db.execute("SELECT * FROM runs WHERE id=?", (uid,)).fetchone()
            if not record:
                return None
            item = dict(record)
            item.pop("active_trial")
            metadata = db.execute("SELECT metadata FROM provenance WHERE run_id=?", (uid,)).fetchone()
            if metadata:
                item["provenance"] = json.loads(metadata[0])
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
            with active_sweep():
                result = causallab.investigate(tracked)
            with self.db() as db:
                db.execute("UPDATE runs SET ended=?, state=?, reason=?, result=? WHERE id=?",
                           (now(), result.state, result.reason, result.model_dump_json(), uid))
                db.execute("INSERT INTO seals VALUES(?,?)", (uid, replay.checksum(self.read(uid, db))))
        except Exception:
            # Never expose exception text or claim success on worker failure.
            with self.db() as db:
                db.execute("""UPDATE runs SET ended=?, state='UNRESOLVED',
                              reason='WORKER_ERROR' WHERE id=?""", (now(), uid))
