"""Precision, recall and the list of mistakes."""
import json
import re

import pytest

from conftest import greenhouse_job
from remote_from_india import evaluate, history


def write_labels(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return path


def test_scores_and_lists_every_mistake(workspace, tmp_path, capsys):
    workspace.jobs_are(greenhouse_job(1), greenhouse_job(2), greenhouse_job(3, location="Remote - Germany"))
    workspace.update("2026-12-01")
    labels = write_labels(tmp_path / "labels.jsonl", [
        {"key": "greenhouse/acme/1", "verdict": "open", "checked_by": "human"},
        {"key": "greenhouse/acme/2", "verdict": "closed", "checked_by": "machine"},
        {"key": "greenhouse/acme/3", "verdict": "closed", "checked_by": "machine"},
        {"key": "greenhouse/acme/9", "verdict": "open", "checked_by": "machine"},
    ])
    evaluate.report(history.connect(workspace.db_path), labels)
    out = capsys.readouterr().out
    assert "4 labels, 1 human-checked, 3 not human-checked" in out
    assert re.search(r"open\s+0.50\s+0.50\s+1/2/2", out)
    assert "2 mistakes" in out
    assert "greenhouse/acme/2: labelled closed, got open" in out
    assert "greenhouse/acme/9: labelled open, not in the database" in out


def test_malformed_label_lines_say_where(tmp_path):
    path = write_labels(tmp_path / "labels.jsonl", [{"key": "a", "verdict": "maybe", "checked_by": "x"}])
    with pytest.raises(ValueError, match="labels.jsonl:1"):
        evaluate.read_labels(path)
