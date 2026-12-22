"""SQLite memory: every job ever seen, and every change to its title, location or verdict."""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from .model import Job, Verdict

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    key TEXT PRIMARY KEY, source TEXT, board TEXT, title TEXT, location TEXT, url TEXT, posted TEXT,
    first_seen TEXT, last_seen TEXT, listed INTEGER, gone_on TEXT,
    verdict TEXT, mode TEXT, quote TEXT, field TEXT, remote_quote TEXT DEFAULT '', remote_field TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS changes (
    id INTEGER PRIMARY KEY, key TEXT, at TEXT, kind TEXT, old TEXT, new TEXT);
CREATE TABLE IF NOT EXISTS boards (
    source TEXT, board TEXT, last_ok TEXT, last_try TEXT, error TEXT, jobs INTEGER,
    PRIMARY KEY (source, board));
"""
# kind is one of: new, title, location, verdict, vanished, returned
UNSEEN_DAYS, REMOVED_BOARD_DAYS = 7, 30


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for column in ("remote_quote", "remote_field"):  # a history kept from before these existed
        if column not in {r["name"] for r in db.execute("PRAGMA table_info(jobs)")}:
            db.execute(f"ALTER TABLE jobs ADD COLUMN {column} TEXT DEFAULT ''")
    return db


def location_text(job: Job) -> str:
    return "; ".join(dict.fromkeys(p.text.strip() for p in job.places if p.text.strip()))


def log(db, key: str, today: str, kind: str, old: str, new: str) -> None:
    db.execute("INSERT INTO changes (key, at, kind, old, new) VALUES (?, ?, ?, ?, ?)", (key, today, kind, old, new))


def record_failure(db, source: str, board: str, error: str, today: str) -> None:
    """A failed fetch only notes the failure. It never touches the board's jobs."""
    db.execute("INSERT OR IGNORE INTO boards (source, board, jobs) VALUES (?, ?, 0)", (source, board))
    db.execute("UPDATE boards SET last_try = ?, error = ? WHERE source = ? AND board = ?", (today, error, source, board))
    db.commit()


def previous_job_count(db, source: str, board: str) -> int:
    row = db.execute("SELECT jobs FROM boards WHERE source = ? AND board = ?", (source, board)).fetchone()
    return row["jobs"] if row else 0


def record_board(db, source: str, board: str, judged: list[tuple[Job, Verdict]], listed: set[str], today: str) -> None:
    """Store a successful fetch: add new jobs, note edits, close vanished ones, reopen returned ones.
    `listed` holds the key of every posting on the board, engineering or not: a job that was only retitled
    has not vanished."""
    known_board = db.execute("SELECT 1 FROM boards WHERE source = ? AND board = ? AND last_ok IS NOT NULL",
                             (source, board)).fetchone()
    stored = {r["key"]: r for r in db.execute("SELECT * FROM jobs WHERE source = ? AND board = ?", (source, board))}
    for job, verdict in judged:
        row = stored.get(job.key)
        if row is None and known_board:
            log(db, job.key, today, "new", "", verdict.verdict)
        if row is not None:
            note_edits(db, row, job, verdict, today)
        save_job(db, job, verdict, today, row["first_seen"] if row else today)
    for key in stored.keys() - listed:
        if stored[key]["listed"]:
            close_vanished(db, stored[key], today)
    db.execute("INSERT OR IGNORE INTO boards (source, board) VALUES (?, ?)", (source, board))
    db.execute("UPDATE boards SET last_ok = ?, last_try = ?, error = NULL, jobs = ? WHERE source = ? AND board = ?",
               (today, today, len(judged), source, board))
    db.commit()


def save_job(db, job: Job, verdict: Verdict, today: str, first_seen: str) -> None:
    db.execute("INSERT OR REPLACE INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, NULL, ?, ?, ?, ?, ?, ?)",
               (job.key, job.source, job.board, job.title, location_text(job), job.url, job.posted, first_seen, today,
                verdict.verdict, verdict.mode, verdict.quote, verdict.field,
                verdict.remote_quote, verdict.remote_field))


def note_edits(db, row, job: Job, verdict: Verdict, today: str) -> None:
    if not row["listed"] or row["field"] == "history":  # it was gone, or unseen too long: back, not newly opened
        log(db, job.key, today, "returned", row["quote"], verdict.verdict)
    elif row["verdict"] != verdict.verdict:
        log(db, job.key, today, "verdict", row["verdict"], verdict.verdict)
    if row["title"] != job.title:
        log(db, job.key, today, "title", row["title"], job.title)
    if row["location"] != location_text(job):
        log(db, job.key, today, "location", row["location"], location_text(job))


def close_vanished(db, row, today: str) -> None:
    log(db, row["key"], today, "vanished", row["verdict"], "closed")
    db.execute("UPDATE jobs SET listed = 0, gone_on = ?, verdict = 'closed', mode = '', quote = ?, field = 'history' "
               "WHERE key = ?", (today, f"No longer listed on the {row['board']} board since {today}", row["key"]))


def expire_unseen(db, today: str, boards: list[tuple[str, str]]) -> None:
    """An open job not seen for a week is no longer known to be open. A board taken out of boards.txt is dropped,
    jobs and all, a month after they were last seen."""
    cutoff, removed = ((date.fromisoformat(today) - timedelta(days=d)).isoformat() for d in (UNSEEN_DAYS, REMOVED_BOARD_DAYS))
    for source, board, last_seen in db.execute("SELECT source, board, MAX(last_seen) FROM jobs GROUP BY source, board").fetchall():
        if (source, board) not in boards and last_seen < removed:
            db.execute("DELETE FROM changes WHERE key IN (SELECT key FROM jobs WHERE source = ? AND board = ?)", (source, board))
            for table in ("jobs", "boards"):
                db.execute(f"DELETE FROM {table} WHERE source = ? AND board = ?", (source, board))
    for row in db.execute("SELECT * FROM jobs WHERE listed = 1 AND last_seen < ? AND verdict = 'open'", (cutoff,)).fetchall():
        log(db, row["key"], today, "verdict", row["verdict"], "unclear")
        db.execute("UPDATE jobs SET verdict = 'unclear', mode = '', quote = ?, field = 'history' WHERE key = ?",
                   (f"Not seen on the {row['board']} board since {row['last_seen']}", row["key"]))
    db.commit()


def totals(db) -> dict[str, int]:
    """The counts shown on the page and printed by update: jobs still listed, open split into remote and office."""
    counts = {"remote": 0, "office": 0, "unclear": 0, "closed": 0}
    for row in db.execute("SELECT verdict, mode, COUNT(*) n FROM jobs WHERE listed = 1 GROUP BY verdict, mode"):
        counts[row["mode"] if row["verdict"] == "open" else row["verdict"]] += row["n"]
    return counts
