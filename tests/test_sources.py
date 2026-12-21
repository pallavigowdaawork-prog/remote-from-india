"""Turning each board's real response shape into jobs. No network."""
import pytest

from remote_from_india.sources import parse_ashby, parse_greenhouse, parse_lever, read_boards


def test_greenhouse_unescapes_the_html_content_and_lists_offices():
    data = {"jobs": [{"id": 7, "title": "Engineer", "location": {"name": "Hybrid"}, "offices": [{"name": "Remote India"}],
                      "absolute_url": "https://x/7", "content": "&lt;p&gt;Must be in &amp;amp; near India&lt;/p&gt;"}]}
    (job,) = parse_greenhouse("acme", data)
    assert job.key == "greenhouse/acme/7"
    assert [(p.field, p.text) for p in job.places] == [("location", "Hybrid"), ("offices", "Remote India")]
    assert job.description == "Must be in & near India"


def test_ashby_skips_unlisted_jobs_and_reads_secondary_locations_and_address():
    listed = {"id": "a", "title": " Engineer ", "location": "Remote", "secondaryLocations": [{"location": "India"}],
              "jobUrl": "https://x/a", "descriptionPlain": "text", "workplaceType": "Remote",
              "address": {"postalAddress": {"addressCountry": "US | EU"}}}
    (job,) = parse_ashby("acme", {"jobs": [listed, {**listed, "id": "b", "isListed": False}]})
    assert job.title == "Engineer" and job.workplace == "remote"
    assert [(p.field, p.text) for p in job.places] == [
        ("location", "Remote"), ("secondaryLocations", "India"), ("address.addressCountry", "US | EU")]


def test_lever_joins_the_description_parts():
    item = {"id": "l", "text": "Engineer", "hostedUrl": "https://x/l", "categories": {"location": "Pune", "allLocations": ["Pune"]},
            "descriptionPlain": "intro", "lists": [{"text": "Requirements", "content": "<li>Python</li>"}],
            "additionalPlain": "perks", "workplaceType": "hybrid", "createdAt": 1790000000000}
    (job,) = parse_lever("acme", [item])
    assert "intro" in job.description and "Python" in job.description and "perks" in job.description
    assert job.posted.startswith("2026-")


@pytest.mark.parametrize("parse, bad", [(parse_greenhouse, []), (parse_ashby, {"jobs": "no"}), (parse_lever, {"jobs": []})])
def test_unexpected_shapes_raise_instead_of_returning_nothing(parse, bad):
    with pytest.raises(ValueError, match="unexpected board response"):
        parse("acme", bad)


def test_boards_file_errors_name_the_line(tmp_path):
    path = tmp_path / "boards.txt"
    path.write_text("# comment\ngreenhouse ok\nworkday nope\n", encoding="utf-8")
    with pytest.raises(ValueError, match="boards.txt:3"):
        read_boards(path)
