"""The built site and the RSS feed."""
import json
import re
from datetime import date
from xml.etree import ElementTree

import pytest

from conftest import greenhouse_job
from remote_from_india import history, site


def build(workspace, tmp_path, today="2026-12-10"):
    out = tmp_path / "site"
    site.build(history.connect(workspace.db_path), out, "https://example.org/jobs/", date.fromisoformat(today))
    return out


def embedded_data(out):
    page = (out / "index.html").read_text(encoding="utf-8")
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S).group(1))


def test_page_carries_every_job_with_its_quote_and_field(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, location="Remote - United States"))
    workspace.update("2026-12-09")
    jobs = {j["key"]: j for j in embedded_data(build(workspace, tmp_path))["jobs"]}
    assert jobs["greenhouse/acme/1"]["verdict"] == "open"
    assert (jobs["greenhouse/acme/2"]["quote"], jobs["greenhouse/acme/2"]["field"]) == ("Remote - United States", "location")


def test_posting_text_cannot_break_out_of_the_page(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1, title="Engineer </script><script>alert(1)</script>"))
    workspace.update("2026-12-09")
    page = (build(workspace, tmp_path) / "index.html").read_text(encoding="utf-8")
    assert "<script>alert(1)" not in page


def test_links_must_be_web_addresses(workspace, tmp_path):
    workspace.jobs_are({**greenhouse_job(1), "absolute_url": "javascript:alert(1)"})
    workspace.update("2026-12-09")
    assert embedded_data(build(workspace, tmp_path))["jobs"][0]["url"] == ""


def test_feed_lists_only_recent_open_jobs(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, location="Remote - United States"))
    workspace.update("2026-12-09")
    items = ElementTree.parse(build(workspace, tmp_path) / "feed.xml").findall("./channel/item")
    assert [i.findtext("guid") for i in items] == ["greenhouse/acme/1"]
    assert "Remote - India" in items[0].findtext("description")


def test_old_postings_are_not_in_the_feed_until_they_turn_open(workspace, tmp_path):
    old = {**greenhouse_job(1, location="Remote - Germany"), "first_published": "2026-01-01T00:00:00-05:00"}
    workspace.jobs_are(old)
    workspace.update("2026-12-01")
    workspace.jobs_are({**old, "location": {"name": "Remote - India"}})
    workspace.update("2026-12-08")
    items = ElementTree.parse(build(workspace, tmp_path) / "feed.xml").findall("./channel/item")
    assert [i.findtext("guid") for i in items] == ["greenhouse/acme/1"]


def test_recent_changes_and_failed_boards_are_on_the_page(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.jobs_are()
    workspace.update("2026-12-02")
    data = embedded_data(build(workspace, tmp_path))
    assert data["boards"][0]["error"]
    workspace.jobs_are(greenhouse_job(2), greenhouse_job(1, title="New title engineer"))
    workspace.update("2026-12-03")
    kinds = {c["kind"] for c in embedded_data(build(workspace, tmp_path))["changes"]}
    assert kinds == {"new", "title"}


def test_feed_carries_only_remote_roles_and_escapes_html(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2, location="Bengaluru"),
                       greenhouse_job(3, location="Remote - India<img src=x onerror=alert(1)>"))
    workspace.update("2026-12-09")
    xml = (build(workspace, tmp_path) / "feed.xml").read_text(encoding="utf-8")
    items = ElementTree.fromstring(xml).findall("./channel/item")
    assert {i.findtext("guid") for i in items} == {"greenhouse/acme/1", "greenhouse/acme/3"}
    assert "<img" not in xml and "&amp;lt;img" in xml


def test_page_lists_remote_roles_first_with_both_counts(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1, location="Bengaluru"), greenhouse_job(2))
    workspace.update("2026-12-09")
    out = build(workspace, tmp_path)
    assert [j["mode"] for j in embedded_data(out)["jobs"]] == ["remote", "office"]
    assert "1 open remote, 1 open in India offices" in (out / "index.html").read_text(encoding="utf-8")


def test_changes_carry_the_verdict_and_a_link(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2))
    workspace.update("2026-12-02")
    (change,) = embedded_data(build(workspace, tmp_path))["changes"]
    assert (change["verdict"], change["url"]) == ("open", "https://boards.example/acme/2")


def test_the_font_and_its_licence_ship_with_the_page(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1))
    workspace.update("2026-12-09")
    out = build(workspace, tmp_path)
    names = {p.name for p in (out / "fonts").iterdir()}
    assert "LICENSE.txt" in names and "hind-latin-400-normal.woff2" in names


def test_feed_titles_are_escaped_and_gone_jobs_leave_the_page(workspace, tmp_path):
    workspace.jobs_are(greenhouse_job(1, title="Engineer <img src=x>"), greenhouse_job(2))
    workspace.update("2026-12-09")
    assert "&amp;lt;img" in (build(workspace, tmp_path) / "feed.xml").read_text(encoding="utf-8")
    workspace.jobs_are(greenhouse_job(2))
    workspace.update("2026-12-10")
    data = embedded_data(build(workspace, tmp_path))
    assert [j["key"] for j in data["jobs"]] == ["greenhouse/acme/2"]
    assert [c["kind"] for c in data["changes"]] == ["vanished"]


def test_a_returning_job_is_not_announced_as_newly_opened(workspace, tmp_path):
    old = {**greenhouse_job(1), "first_published": "2026-01-01T00:00:00-05:00"}
    workspace.jobs_are(old, greenhouse_job(2))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(2))
    workspace.update("2026-12-02")
    workspace.jobs_are(old, greenhouse_job(2))
    workspace.update("2026-12-03")
    items = ElementTree.parse(build(workspace, tmp_path) / "feed.xml").findall("./channel/item")
    assert [i.findtext("guid") for i in items] == ["greenhouse/acme/2"]


@pytest.mark.parametrize("before, announced", [("Remote - Germany", True), ("Remote - India", False)])
def test_a_returning_job_is_new_only_if_it_left_closed(workspace, tmp_path, before, announced):
    old = {**greenhouse_job(1), "first_published": "2026-01-01T00:00:00-05:00"}
    workspace.jobs_are({**old, "location": {"name": before}}, greenhouse_job(2))
    workspace.update("2026-12-01")
    workspace.jobs_are(greenhouse_job(2))
    workspace.update("2026-12-02")
    workspace.jobs_are(old, greenhouse_job(2))
    workspace.update("2026-12-03")
    items = ElementTree.parse(build(workspace, tmp_path) / "feed.xml").findall("./channel/item")
    assert ("greenhouse/acme/1" in [i.findtext("guid") for i in items]) is announced
