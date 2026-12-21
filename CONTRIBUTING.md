# Contributing

Issues and pull requests are welcome. For anything larger than a fix, open an issue first.

## Set up

Needs Python 3.12 or newer.

```
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt    # Windows: .venv/Scripts/python
.venv/bin/python -m pytest
```

## Rules for this project

- When a posting does not say, the verdict is `unclear`, never `open`.
- A rule change needs a row in `tests/test_hostile.py` with the posting's own words.
- To add a company, add a line to `boards.txt`. Keep to one request a second.

## Pull requests

Branch from `main`, keep one change per pull request, and say how you checked it. `main` takes changes only through pull requests with a green `ci` check.
