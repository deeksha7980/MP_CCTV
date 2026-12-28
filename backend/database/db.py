"""SQLite persistence for jobs and alerts (stdlib sqlite3, one connection per call)."""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from backend import config

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    status TEXT NOT NULL,              -- queued | running | completed | failed
    stage TEXT,
    progress REAL DEFAULT 0,
    video_name TEXT, video_path TEXT,
    audio_name TEXT, audio_path TEXT,
    model_versions TEXT,               -- JSON
    result TEXT,                       -- JSON
    alert_status TEXT,
    error TEXT,
    runtime_s REAL
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT,
    created_at TEXT NOT NULL,
    rule TEXT NOT NULL,
    dedup_key TEXT,
    status TEXT NOT NULL,              -- sent | not_configured | cooldown | duplicate | failed | test
    message TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS live_stats (  -- one row per monitored minute: average number of cows
    minute TEXT PRIMARY KEY,               -- UTC
    cows REAL, standing REAL, resting REAL, eating REAL, drinking REAL, ruminating REAL
);
CREATE INDEX IF NOT EXISTS idx_alerts_rule_time ON alerts(rule, created_at);
CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at);
"""

JSON_FIELDS = ("model_versions", "result")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    con = sqlite3.connect(config.DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.executescript(SCHEMA)
        # migrations for databases created before the CCTV extension
        cols = {r[1] for r in con.execute("PRAGMA table_info(jobs)")}
        if "source" not in cols:
            con.execute("ALTER TABLE jobs ADD COLUMN source TEXT NOT NULL DEFAULT 'upload'")  # upload | cctv
        if "captured_at" not in cols:
            con.execute("ALTER TABLE jobs ADD COLUMN captured_at TEXT")  # CCTV: start time of the recorded segment
        for c in ("audio2_name", "audio2_path"):  # right-side recording when left and right are uploaded
            if c not in cols:
                con.execute(f"ALTER TABLE jobs ADD COLUMN {c} TEXT")
        if "seen_at" not in {r[1] for r in con.execute("PRAGMA table_info(alerts)")}:
            con.execute("ALTER TABLE alerts ADD COLUMN seen_at TEXT")  # farmer pressed "I have checked"
        # jobs interrupted by a server restart can never finish
        con.execute("UPDATE jobs SET status='failed', error='interrupted by server restart', updated_at=? "
                    "WHERE status='running'", (now(),))


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for f in JSON_FIELDS:
        if d.get(f):
            d[f] = json.loads(d[f])
    return d


def create_job(job_id, video_name=None, video_path=None, audio_name=None, audio_path=None, source="upload",
               captured_at=None, audio2_name=None, audio2_path=None):
    with _lock, connect() as con:
        t = now()
        con.execute("INSERT INTO jobs (id, created_at, updated_at, status, stage, progress, video_name, video_path,"
                    " audio_name, audio_path, source, captured_at, audio2_name, audio2_path) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (job_id, t, t, "queued", "queued", 0.0, video_name, video_path, audio_name, audio_path, source,
                     captured_at, audio2_name, audio2_path))


def update_job(job_id, **fields):
    for f in JSON_FIELDS:
        if f in fields and not isinstance(fields[f], str) and fields[f] is not None:
            fields[f] = json.dumps(fields[f], default=str)
    fields["updated_at"] = now()
    cols = ", ".join(f"{k}=?" for k in fields)
    with _lock, connect() as con:
        con.execute(f"UPDATE jobs SET {cols} WHERE id=?", (*fields.values(), job_id))


def get_job(job_id):
    with connect() as con:
        return _row(con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone())


def list_jobs(limit=50, offset=0, with_result=False, source=None, status=None):
    cols = "*" if with_result else ("id, created_at, updated_at, status, stage, progress, video_name, audio_name, audio2_name, "
                                    "alert_status, error, runtime_s, source, captured_at")
    conds = [(c, v) for c, v in (("source=?", source), ("status=?", status)) if v]
    where, args = ("WHERE " + " AND ".join(c for c, _ in conds) if conds else ""), tuple(v for _, v in conds)
    with connect() as con:
        rows = con.execute(f"SELECT {cols} FROM jobs {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                           (*args, limit, offset)).fetchall()
        total = con.execute(f"SELECT COUNT(*) FROM jobs {where}", args).fetchone()[0]
    return [_row(r) for r in rows], total


def delete_job(job_id):
    with _lock, connect() as con:
        con.execute("DELETE FROM jobs WHERE id=?", (job_id,))


def pending_jobs(source):
    """Jobs of one source that are waiting or running: total, and how many of them include video."""
    with connect() as con:
        r = con.execute("SELECT COUNT(*), COUNT(video_path) FROM jobs WHERE source=? AND status IN ('queued','running')",
                        (source,)).fetchone()
    return dict(total=r[0], video=r[1])


def finished_jobs(source):
    """Finished jobs of one source, oldest first (for the retention policy)."""
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT id, created_at, alert_status FROM jobs WHERE source=? AND status "
                                             "IN ('completed','failed') ORDER BY created_at", (source,))]


def queued_jobs():
    with connect() as con:
        return [r["id"] for r in con.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY created_at")]


def add_alert(job_id, rule, dedup_key, status, message, error=None):
    with _lock, connect() as con:
        con.execute("INSERT INTO alerts (job_id, created_at, rule, dedup_key, status, message, error) "
                    "VALUES (?,?,?,?,?,?,?)", (job_id, now(), rule, dedup_key, status, message, error))


def last_sent_alert(rule):
    with connect() as con:
        return _row(con.execute("SELECT * FROM alerts WHERE rule=? AND status='sent' ORDER BY created_at DESC LIMIT 1",
                                (rule,)).fetchone())


def alert_sent_with_key(dedup_key, within_s=None):
    """True if an alert with this key was sent (within the last `within_s` seconds, if given)."""
    sql, args = "SELECT created_at FROM alerts WHERE dedup_key=? AND status='sent' ORDER BY created_at DESC LIMIT 1", (dedup_key,)
    with connect() as con:
        row = con.execute(sql, args).fetchone()
    if row is None:
        return False
    if within_s is None:
        return True
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(row["created_at"])).total_seconds()
    return age < within_s


def list_alerts(limit=100):
    with connect() as con:
        return [_row(r) for r in con.execute("SELECT * FROM alerts ORDER BY created_at DESC, id DESC LIMIT ?",
                                             (limit,)).fetchall()]


def farm_alerts(limit=50):
    """Alerts a farmer should see (rule fired, or the camera was away), newest first, with where they came from."""
    with connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT a.id, a.job_id, a.created_at, a.rule, a.status, a.seen_at, j.source, j.captured_at, "
            "j.video_name, j.audio_name FROM alerts a LEFT JOIN jobs j ON j.id = a.job_id WHERE a.rule != 'test' "
            "ORDER BY a.created_at DESC, a.id DESC LIMIT ?", (limit,))]


def mark_alert_seen(alert_id):
    with _lock, connect() as con:
        return con.execute("UPDATE alerts SET seen_at=? WHERE id=? AND seen_at IS NULL", (now(), alert_id)).rowcount


def add_live_stats(minute, v):
    with _lock, connect() as con:
        con.execute("INSERT OR REPLACE INTO live_stats VALUES (?,?,?,?,?,?,?)",
                    (minute, v["cows"], v["standing"], v["resting"], v["eating"], v["drinking"], v["ruminating"]))


def live_stats(start, end):
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM live_stats WHERE minute >= ? AND minute < ? ORDER BY minute",
                                             (start, end))]


def stats():
    with connect() as con:
        by_status = {r[0]: r[1] for r in con.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")}
        alerts = {r[0]: r[1] for r in con.execute("SELECT status, COUNT(*) FROM alerts GROUP BY status")}
    return dict(jobs_by_status=by_status, alerts_by_status=alerts)
