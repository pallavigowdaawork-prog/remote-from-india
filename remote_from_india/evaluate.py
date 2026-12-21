"""`evaluate`: compare the stored verdicts with a labels file and list every mistake."""
import json
from pathlib import Path

VERDICTS = ("open", "closed", "unclear")


def read_labels(path: Path) -> list[dict]:
    labels = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            label = json.loads(line)
            label["key"], label["checked_by"]
        except (ValueError, KeyError) as error:
            raise ValueError(f"{path}:{number}: each line needs key, verdict and checked_by ({error})") from error
        if label.get("verdict") not in VERDICTS:
            raise ValueError(f"{path}:{number}: verdict must be one of {VERDICTS}")
        labels.append(label)
    return labels


def report(db, path: Path) -> int:
    labels = read_labels(path)
    found = {r["key"]: dict(r) for r in db.execute("SELECT * FROM jobs")}
    got = lambda label: (found.get(label["key"]) or {}).get("verdict")
    human = sum(1 for label in labels if label["checked_by"] == "human")
    print(f"{len(labels)} labels, {human} human-checked, {len(labels) - human} not human-checked")
    print(f"{'verdict':8} {'precision':>9} {'recall':>7}  right/predicted/labelled")
    for verdict in VERDICTS:
        predicted = sum(1 for l in labels if got(l) == verdict)
        actual = sum(1 for l in labels if l["verdict"] == verdict)
        right = sum(1 for l in labels if l["verdict"] == verdict == got(l))
        ratio = lambda top, bottom: f"{top / bottom:.2f}" if bottom else "n/a"
        print(f"{verdict:8} {ratio(right, predicted):>9} {ratio(right, actual):>7}  {right}/{predicted}/{actual}")
    mistakes = [l for l in labels if got(l) != l["verdict"]]
    print(f"{len(mistakes)} mistakes")
    for label in mistakes:
        row = found.get(label["key"])
        print(f"- {label['key']}: labelled {label['verdict']}, " + (
            f"got {row['verdict']} [{row['field']}] {row['quote']!r}" if row else "not in the database"))
    return 0
