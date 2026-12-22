"""`build`: write site/index.html (search and filters) and site/feed.xml (newly open remote roles)."""
import html
import json
import re
import shutil
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from . import history, rules
from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES, FONTS = (Path(__file__).resolve().parent.parent / name for name in ("templates", "fonts"))
FEED_DAYS, RECENT_CHANGES = 14, 150


def web_link(url: str) -> str:
    """Posting links come from third parties: only plain web addresses become links."""
    return url if urlparse(url).scheme in ("http", "https") else ""


def job_rows(db) -> list[dict]:
    """Jobs still listed. Gone ones are on the page only as entries in the recent changes."""
    rows = db.execute("SELECT * FROM jobs WHERE listed = 1 ORDER BY mode = 'remote' DESC, posted DESC, title")
    return [{**dict(r), "url": web_link(r["url"])} for r in rows]


def recent_changes(db) -> list[dict]:
    rows = db.execute("SELECT c.*, j.title, j.board, j.url, j.verdict, j.mode, j.quote, j.field, j.remote_quote, j.remote_field, "
                      "j.location, j.posted, j.listed, j.first_seen, j.last_seen FROM changes c JOIN jobs j ON j.key = c.key "
                      "ORDER BY c.at DESC, c.id DESC LIMIT ?", (RECENT_CHANGES,))
    return [{**dict(r), "url": web_link(r["url"])} for r in rows]


def newly_open(db, rows: list[dict], today: date) -> list[dict]:
    """Open remote jobs posted, or turned open, within the last two weeks, newest first."""
    cutoff = (today - timedelta(days=FEED_DAYS)).isoformat()
    opened = dict(db.execute("SELECT key, MAX(at) FROM changes c WHERE new = 'open' AND (kind != 'returned' OR 'closed' = "
                             "(SELECT old FROM changes v WHERE v.key = c.key AND kind = 'vanished' AND v.id < c.id ORDER BY id DESC)) GROUP BY key"))
    items = []
    for job in rows:
        if job["verdict"] != "open" or job["mode"] != "remote":
            continue
        since = max(job["posted"][:10], opened.get(job["key"], ""))
        if since >= cutoff:
            items.append({**job, "since": since})
    return sorted(items, key=lambda j: j["since"], reverse=True)


def feed_xml(items: list[dict], base_url: str) -> str:
    entries = []
    for job in items:
        when = datetime.fromisoformat(job["since"]).replace(tzinfo=timezone.utc)
        text = html.escape(f"open, remote: {job['quote']} [{job['field']}]; remote because of "
                           f"{job['remote_field']} {job['remote_quote']}".rstrip())  # readers show descriptions as HTML
        entries.append(
            f"<item><title>{escape(html.escape(job['title']))} ({escape(job['board'])})</title><link>{escape(job['url'])}</link>"
            f"<guid isPermaLink=\"false\">{escape(job['key'])}</guid><pubDate>{format_datetime(when)}</pubDate>"
            f"<description>{escape(text)}</description></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
            "<title>Remote from India: newly open remote engineering roles</title>"
            f"<link>{escape(base_url or './')}</link>"
            "<description>Remote roles where the posting itself says someone in India can apply.</description>"
            + "".join(entries) + "</channel></rss>")


def build(db, out_dir: Path, base_url: str = "", today: date | None = None) -> str:
    today = today or date.today()
    rows = job_rows(db)
    boards = [dict(r) for r in db.execute("SELECT * FROM boards ORDER BY source, board")]
    items = newly_open(db, rows, today)
    counts = history.totals(db)
    words = f"{rules.INDIA_WORDS},{rules.WORLDWIDE_WORDS},remote"  # highlighted in the quotes
    marks = [re.escape(w.strip()).replace("\\ ", " ") for w in sorted(words.split(","), key=len, reverse=True) if w.strip()]
    data = json.dumps({"jobs": rows, "changes": recent_changes(db), "boards": boards, "marks": marks}, ensure_ascii=False)
    page = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape()).get_template("index.html").render(
        data=data.replace("<", "\\u003c"), counts=counts, built=f"{today.day} {today:%b %Y}")
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(FONTS, out_dir / "fonts", dirs_exist_ok=True)
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    (out_dir / "feed.xml").write_text(feed_xml(items, base_url), encoding="utf-8")
    return f"wrote {out_dir / 'index.html'} ({len(rows)} jobs: {counts}) and {out_dir / 'feed.xml'} ({len(items)} items)"
