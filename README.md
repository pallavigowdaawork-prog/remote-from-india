# remote-from-india: can I apply from India?

Reads the public job boards of about 28 companies, decides for each engineering posting whether someone
living in India can apply, and quotes the exact words that decided it. Job boards say "Remote" for roles that
only a US resident can take; this keeps the words next to the verdict so you can check them.

> **Status, 22 Dec 2026: early version.** It runs on your own machine; the daily run and the public page are not switched on yet. Its verdicts have not been checked against real postings by a person.

A posting is `open`, `closed` or `unclear`.
`open` means an office in India, "Remote - India", or a worldwide location where the title, location and text name no
particular place anywhere. A bare "Remote" or "Remote, Global" that names any place (a time zone, a country, a city) is
`unclear`, or `closed` when the text plainly says so. Offices in India are shown separately from remote roles.
When the posting does not say, the answer is `unclear`, never `open`.

An open job is called remote only when something says so: its location, a sentence such as "All of our roles are remote"
or "This role will be remote", or the job board's own remote setting. An In-Office, Hybrid or Onsite label overrules these.
An open job with none of them is listed under India offices. "Global" without any word for remote is `unclear`.

## Run it

Needs Python 3.12 or newer and internet access. From this folder:

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt      # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m pytest                               # offline tests
.venv/Scripts/python -m remote_from_india update             # fetch, judge, record history (about 1 minute)
.venv/Scripts/python -m remote_from_india build              # write site/index.html and site/feed.xml
.venv/Scripts/python -m http.server 8102 --directory site    # open http://localhost:8102
.venv/Scripts/python -m remote_from_india evaluate labels/machine-drafted.jsonl
```

`update` asks each board once (one request a second, User-Agent `remote-from-india/0.1`, answers cached in `cache/` for an hour)
and keeps history in `data/history.sqlite`. Boards are listed in `boards.txt` (`greenhouse|ashby|lever <token>`).

## How it works

- `sources.py` fetches Greenhouse, Ashby and Lever boards and turns each posting into a `Job`.
- `rules.py` is the whole decision: location words are sorted into India (43 places and states), worldwide, outside
  India (78 countries, US states and provinces, about 145 cities), maybe India (APAC, Asia) or filler. Title and description
  are read clause by clause: "must be authorized to work in the US" or "open to candidates residing in Canada" closes a
  worldwide role or contradicts a location (`unclear`); a negation only affects its own clause. "Any country where we have a presence" is `unclear`. Office-list fields count only
  when the location field says nothing. `tests/test_hostile.py` is one table of 72 hostile postings plus 34 everyday
  US-only phrases that must never come out open.
- `history.py` keeps first seen, last seen and every change. A job missing from a successfully fetched board's full list
  is closed (a retitled job is not "vanished"); if it returns it is reopened. A failed fetch only records the failure. A job
  not seen for 7 days becomes `unclear`, also when its board left `boards.txt`. A malformed posting is skipped and reported.
- `site.py` and `templates/index.html` write one static page and an RSS feed of remote roles opened in the last 14 days.
  The page is a station sign whose boards pick the list (remote, India offices, unclear, closed, latest changes). Every row
  quotes the words that decided it, with the date last seen and a link; opening a remote row shows why it is remote. Tab, company and filter text are kept in the URL.
  The font is Hind (SIL OFL, `fonts/LICENSE.txt`), shipped with the site; the page asks nothing of other hosts.
- `evaluate <labels.jsonl>` prints precision and recall per verdict and lists every mistake. Each line needs `key`, `verdict`, `checked_by`.
- `.github/workflows/daily.yml` runs `update` and `build` daily, deploys to Pages and keeps `history.sqlite` on a `data`
  branch (a missing file is a first run only when that branch does not exist). **This workflow has not been run.** Only its
  YAML syntax was checked.

Setup on GitHub: Settings > Pages > Source "GitHub Actions"; Settings > Actions > General > Workflow permissions "Read and write"
(the workflow asks for `contents: write`, `pages: write`, `id-token: write`). GitHub pauses scheduled workflows after 60 days
without repository activity; re-enable it in the Actions tab.

## What is measured

- One run on 22 Dec 2026 over 28 boards: 1,772 engineering postings, 137 open (64 remote, 73 in India offices), 6 unclear,
  1,629 closed. Of the 64 remote, the words come from the location for 47, from a description sentence for 10 and from the
  board's setting for 7.
- 210 offline tests pass, including the table of hostile postings.
- Accuracy on real postings is **not measured**: no labels checked by a person exist yet.

## Limits

- Only the location fields and sentences matching a fixed set of patterns are read. Phrasings the patterns do not know
  are missed, so some `closed` roles whose text welcomes India, and some `unclear` ones, may exist.
- The place lists (countries, states, about 150 cities) are finite. An unlisted city makes a role `unclear`, not `closed`.
- Time zones, "any country where we operate" and a named place in a worldwide posting make real worldwide roles `unclear`.
- `labels/machine-drafted.jsonl` was drafted by the model that wrote the rules, from 30 open and 40 closed random postings plus every unclear one.
  It is not human-checked, goes stale as postings leave the boards (they then show as mistakes) and agrees with the rules by construction, so its scores of 1.00 prove nothing; replace it with human labels.
- "Engineering" is decided from the job title only; some non-software engineering titles are included.
- Postings can change after they are fetched; verdicts are as of the last update.
