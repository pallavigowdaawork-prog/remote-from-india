"""`update`: fetch every board in boards.txt, judge each engineering posting, record the result."""
from datetime import date
from pathlib import Path

import httpx

from . import history
from .rules import is_engineering_role, judge
from .sources import Fetcher, fetch_jobs, read_boards


def run_update(boards_file: Path, db_path: Path, cache_dir: Path, today: str | None = None) -> dict[str, int]:
    today = today or date.today().isoformat()
    db = history.connect(db_path)
    fetcher = Fetcher(cache_dir)
    boards = read_boards(boards_file)
    failed = 0
    for source, board in boards:
        skipped: list[str] = []
        try:
            everything = fetch_jobs(fetcher, source, board, skipped)
            if not everything and history.previous_job_count(db, source, board):
                raise ValueError("board returned no jobs although it had some before")
        except (httpx.HTTPError, ValueError, OSError) as error:  # a bug in the code is not a board outage: let it crash
            history.record_failure(db, source, board, f"{type(error).__name__}: {error}", today)
            failed += 1
            print(f"FAILED {source}/{board}: {error}")
            continue
        judged = [(job, judge(job)) for job in everything if is_engineering_role(job.title)]
        listed = {job.key for job in everything} | {problem.split(": ")[0] for problem in skipped}  # unreadable is not gone
        history.record_board(db, source, board, judged, listed, today)
        print(f"ok {source}/{board}: {len(judged)} engineering jobs of {len(everything)}")
        for problem in skipped:
            print(f"  SKIPPED malformed posting {problem}")
    history.expire_unseen(db, today, boards)
    return {**history.totals(db), "boards": len(boards), "failed_boards": failed}
