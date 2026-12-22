"""History: first seen, last seen, every change, vanished and returned jobs, failed fetches."""
import sqlite3

import pytest

from conftest import greenhouse_job


def test_first_run_records_jobs_without_logging_a_flood_of_new_jobs(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    row = workspace.row(1)
    assert (row["first_seen"], row["last_seen"], row["verdict"], row["listed"]) == ("2026-12-01", "2026-12-01", "open", 1)
    assert workspace.changes() == []


def test_new_job_on_a_later_run_is_logged(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, location="Remote - United States"))
    workspace.update("2026-12-02")
    assert workspace.changes() == [("2026-12-02", "new", "", "closed")]
    assert workspace.row(1)["last_seen"] == "2026-12-02"
    assert workspace.row(1)["first_seen"] == "2026-12-01"


def test_edited_title_location_and_verdict_are_logged(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(1, title="Staff Backend Engineer", location="Remote - Germany"))
    workspace.update("2026-12-02")
    kinds = {(kind, old, new) for _, kind, old, new in workspace.changes()}
    assert kinds == {("title", "Backend Engineer", "Staff Backend Engineer"),
                     ("location", "Remote - India", "Remote - Germany"),
                     ("verdict", "open", "closed")}
    assert workspace.row(1)["verdict"] == "closed"


def test_vanished_job_is_closed_and_a_returning_job_is_reopened(workspace):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(2))
    workspace.update("2026-12-02")
    gone = workspace.row(1)
    assert (gone["verdict"], gone["listed"], gone["gone_on"], gone["field"]) == ("closed", 0, "2026-12-02", "history")
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2))
    workspace.update("2026-12-05")
    back = workspace.row(1)
    assert (back["verdict"], back["listed"], back["gone_on"], back["first_seen"]) == ("open", 1, None, "2026-12-01")
    assert [kind for _, kind, _, _ in workspace.changes()] == ["vanished", "returned"]


def test_failed_fetch_never_closes_jobs(workspace, capsys):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.board_says({"unexpected": "shape"})
    counts = workspace.update("2026-12-02")
    assert counts["failed_boards"] == 1
    assert "FAILED greenhouse/acme" in capsys.readouterr().out
    row = workspace.row(1)
    assert (row["verdict"], row["listed"], row["last_seen"]) == ("open", 1, "2026-12-01")
    assert workspace.changes() == []


def test_a_board_that_suddenly_has_no_jobs_counts_as_a_failure(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.jobs_are()
    assert workspace.update("2026-12-02")["failed_boards"] == 1
    assert workspace.row(1)["listed"] == 1


def test_a_board_that_recovers_clears_its_error(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.board_says([])
    workspace.update("2026-12-02")
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-03")
    from remote_from_india import history
    board = history.connect(workspace.db_path).execute("SELECT * FROM boards").fetchone()
    assert (board["error"], board["last_ok"]) == (None, "2026-12-03")


def test_non_engineering_roles_are_left_out(workspace):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, title="Account Executive"))
    workspace.update("2026-12-01")
    assert workspace.row(2) is None


def test_a_retitled_job_that_is_still_listed_has_not_vanished(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(1, title="Account Executive"))
    workspace.update("2026-12-02")
    row = workspace.row(1)
    assert (row["listed"], row["verdict"]) == (1, "open")
    assert workspace.changes() == []


def test_a_job_not_seen_for_a_week_becomes_unclear(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.only_another_board()
    workspace.update("2026-12-07")
    assert workspace.row(1)["verdict"] == "open"
    workspace.update("2026-12-09")
    row = workspace.row(1)
    assert (row["verdict"], row["field"], row["quote"]) == ("unclear", "history", "Not seen on the acme board since 2026-12-01")
    assert workspace.changes()[-1] == ("2026-12-09", "verdict", "open", "unclear")


def test_one_malformed_posting_is_skipped_and_reported(workspace, capsys):
    workspace.jobs_are(greenhouse_job(1), {"id": 2, "title": "No location"})
    workspace.update("2026-12-01")
    assert workspace.row(1)["verdict"] == "open"
    assert "SKIPPED malformed posting greenhouse/acme/2" in capsys.readouterr().out


def test_a_board_of_only_malformed_postings_is_a_failed_board(workspace):
    workspace.jobs_are({"id": 2, "title": "No location"})
    assert workspace.update("2026-12-01")["failed_boards"] == 1


def test_update_and_page_report_the_same_totals(workspace):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, location="Bengaluru"), greenhouse_job(3, location="Remote"),
                       greenhouse_job(4, location="Remote - Germany"))
    counts = workspace.update("2026-12-01")
    assert {k: counts[k] for k in ("remote", "office", "unclear", "closed")} == {"remote": 1, "office": 1, "unclear": 1, "closed": 1}


@pytest.mark.parametrize("broken", [{"location": {"name": None}}, {"location": None}, {"offices": [{"name": None}]},
                                    {"title": 5}, {"absolute_url": None}, {"content": 5}, {"first_published": "yesterday"}])
def test_a_bad_field_skips_its_posting_and_never_counts_as_gone(workspace, broken, capsys):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2))
    workspace.update("2026-12-01")
    workspace.jobs_are({**greenhouse_job(1), **broken}, greenhouse_job(2))
    assert workspace.update("2026-12-02")["failed_boards"] == 0
    assert "SKIPPED malformed posting greenhouse/acme/1" in capsys.readouterr().out
    assert workspace.row(1)["listed"] == 1 and workspace.changes() == []


def test_expiry_is_after_seven_full_days_and_only_for_open_jobs(workspace):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, location="Remote - Germany"))
    workspace.update("2026-12-01")
    workspace.board_says({})
    workspace.update("2026-12-08")
    assert workspace.row(1)["verdict"] == "open"
    workspace.update("2026-12-09")
    assert (workspace.row(1)["verdict"], workspace.row(2)["verdict"]) == ("unclear", "closed")
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, location="Remote - Germany"))
    workspace.update("2026-12-10")
    assert workspace.changes()[-1][1] == "returned"


def test_a_vanished_job_is_logged_once(workspace):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(2))
    workspace.update("2026-12-02")
    workspace.update("2026-12-03")
    assert [kind for _, kind, _, _ in workspace.changes()] == ["vanished"]


def test_a_removed_board_is_dropped_after_thirty_days(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.only_another_board()
    workspace.update("2026-12-31")
    assert workspace.row(1) is not None
    workspace.update("2027-01-01")
    assert workspace.row(1) is None


def test_a_history_from_before_the_remote_columns_is_upgraded(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    with sqlite3.connect(workspace.db_path) as db:
        for column in ("remote_quote", "remote_field"):
            db.execute(f"ALTER TABLE jobs DROP COLUMN {column}")
    workspace.update("2026-12-02")
    assert workspace.row(1)["remote_quote"] == "Remote - India"


def test_gone_jobs_are_not_counted(workspace):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(2))
    assert workspace.update("2026-12-02")["closed"] == 0


def test_a_board_still_listed_is_never_dropped_however_long_it_fails(workspace):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.board_says({})
    for day in ("2026-12-15", "2027-01-05", "2027-03-01"):
        assert workspace.update(day)["failed_boards"] == 1
    assert workspace.row(1)["listed"] == 1
