"""Fake boards: a board answer is written into the cache folder, where `update` finds it fresh."""
import json

import pytest

from remote_from_india import history
from remote_from_india.update import run_update


def greenhouse_job(job_id, title="Backend Engineer", location="Remote - India", content="<p>Hello</p>"):
    return {"id": job_id, "title": title, "location": {"name": location}, "offices": [],
            "absolute_url": f"https://boards.example/acme/{job_id}", "content": content,
            "first_published": "2026-12-01T00:00:00-05:00"}


class Workspace:
    def __init__(self, folder):
        self.boards, self.cache, self.db_path = folder / "boards.txt", folder / "cache", folder / "history.sqlite"
        self.cache.mkdir()
        self.boards.write_text("greenhouse acme\n", encoding="utf-8")

    def board_says(self, answer):
        (self.cache / "greenhouse__acme.json").write_text(json.dumps(answer), encoding="utf-8")

    def jobs_are(self, *jobs):
        self.board_says({"jobs": list(jobs)})

    def update(self, day):
        return run_update(self.boards, self.db_path, self.cache, today=day)

    def row(self, job_id):
        with history.connect(self.db_path) as db:
            return db.execute("SELECT * FROM jobs WHERE key = ?", (f"greenhouse/acme/{job_id}",)).fetchone()

    def changes(self):
        with history.connect(self.db_path) as db:
            return [(r["at"], r["kind"], r["old"], r["new"]) for r in db.execute("SELECT * FROM changes ORDER BY id")]


@pytest.fixture
def workspace(tmp_path):
    return Workspace(tmp_path)
