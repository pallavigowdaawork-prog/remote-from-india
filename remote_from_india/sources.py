"""Fetch public job boards (Greenhouse, Ashby, Lever) and turn each posting into a Job."""
import html
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

from .model import Job, Place, html_to_text

USER_AGENT = "remote-from-india/0.1"
URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
}
CACHE_SECONDS = 3600
SECONDS_BETWEEN_REQUESTS = 1.0


def read_boards(path: Path) -> list[tuple[str, str]]:
    boards = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2 or parts[0] not in URLS:
            raise ValueError(f"{path}:{number}: expected '<greenhouse|ashby|lever> <token>', got {line!r}")
        boards.append((parts[0], parts[1]))
    return boards


class Fetcher:
    """One request a second at most; every answer is kept on disk for an hour."""

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.client = httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=90, follow_redirects=True)
        self.last_request = 0.0

    def get_json(self, source: str, board: str):
        cached = self.cache_dir / f"{source}__{board}.json"
        if cached.exists() and time.time() - cached.stat().st_mtime < CACHE_SECONDS:
            return json.loads(cached.read_text(encoding="utf-8"))
        wait = SECONDS_BETWEEN_REQUESTS - (time.monotonic() - self.last_request)
        if wait > 0:
            time.sleep(wait)
        response = self.client.get(URLS[source].format(board))
        self.last_request = time.monotonic()
        response.raise_for_status()
        data = response.json()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(response.content)
        return data


def fetch_jobs(fetcher: Fetcher, source: str, board: str, skipped: list[str]) -> list[Job]:
    return PARSERS[source](board, fetcher.get_json(source, board), skipped)


def expect(data, kind):
    if not isinstance(data, kind):
        raise ValueError(f"unexpected board response: wanted {kind.__name__}, got {type(data).__name__}")
    return data


def checked(job: Job) -> Job:
    """A wrongly typed or missing value is this posting's problem, found here and not later in the update or build."""
    texts = [job.title, job.url, job.description, job.posted, *(part for p in job.places for part in (p.field, p.text))]
    if not all(isinstance(text, str) for text in texts) or not job.title or job.job_id in ("", "None"):
        raise TypeError("a field is missing or is not text")
    if job.posted:
        date.fromisoformat(job.posted[:10])
    return job


def each_posting(source: str, board: str, items: list, make, skipped: list[str] | None) -> list[Job]:
    """Build a Job from every posting. A malformed one is skipped and reported; the rest of the board still counts."""
    jobs, skipped = [], [] if skipped is None else skipped
    for item in items:
        try:
            jobs.append(checked(make(item)))
        except (KeyError, TypeError, AttributeError, ValueError, OverflowError, OSError) as error:
            name = item.get("id", "?") if isinstance(item, dict) else "?"
            skipped.append(f"{source}/{board}/{name}: {type(error).__name__} {error}")
    if items and not jobs:
        raise ValueError(f"none of the {len(items)} postings could be read; first problem: {skipped[-1]}")
    return jobs


def parse_greenhouse(board: str, data, skipped=None) -> list[Job]:
    def make(item):
        places = [Place("location", item["location"]["name"])]
        places += [Place("offices", office["name"]) for office in item.get("offices") or []]
        return Job("greenhouse", board, str(item["id"]), item["title"], item["absolute_url"], places,
                   html_to_text(html.unescape(item.get("content") or "")), posted=item.get("first_published") or "")
    return each_posting("greenhouse", board, expect(expect(data, dict).get("jobs"), list), make, skipped)


def parse_ashby(board: str, data, skipped=None) -> list[Job]:
    def make(item):
        places = [Place("location", item.get("location") or "")]
        places += [Place("secondaryLocations", extra["location"]) for extra in item.get("secondaryLocations") or []]
        country = ((item.get("address") or {}).get("postalAddress") or {}).get("addressCountry")
        places += [Place("address.addressCountry", country)] if country else []
        return Job("ashby", board, item["id"], item["title"].strip(), item["jobUrl"], places,
                   item.get("descriptionPlain") or "", workplace=workplace(item.get("workplaceType")),
                   posted=item.get("publishedAt") or "")
    listed = [i for i in expect(expect(data, dict).get("jobs"), list) if not isinstance(i, dict) or i.get("isListed", True)]
    return each_posting("ashby", board, listed, make, skipped)


def parse_lever(board: str, data, skipped=None) -> list[Job]:
    def make(item):
        where = item.get("categories") or {}
        places = [Place("categories.location", where.get("location") or "")]
        places += [Place("categories.allLocations", name) for name in where.get("allLocations") or []]
        body = [item.get("descriptionPlain") or ""]
        body += [f"{part.get('text', '')}\n{html_to_text(part.get('content', ''))}" for part in item.get("lists") or []]
        body.append(item.get("additionalPlain") or "")
        posted = datetime.fromtimestamp(item["createdAt"] / 1000, timezone.utc).isoformat() if item.get("createdAt") else ""
        return Job("lever", board, item["id"], item["text"], item["hostedUrl"], places, "\n".join(body),
                   workplace=workplace(item.get("workplaceType")), posted=posted)
    return each_posting("lever", board, expect(data, list), make, skipped)


def workplace(value) -> str:
    value = (value or "").lower()
    return value if value in ("remote", "hybrid", "onsite") else ""


PARSERS = {"greenhouse": parse_greenhouse, "ashby": parse_ashby, "lever": parse_lever}
