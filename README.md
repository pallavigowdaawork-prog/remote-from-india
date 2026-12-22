# remote-from-india: can I apply from India?

Reads the public job boards of about 28 companies, decides for each engineering posting whether someone
living in India can apply, and quotes the exact words that decided it. Job boards say "Remote" for roles that
only a US resident can take; this keeps the words next to the verdict so you can check them.

> **Status, 22 Dec 2026.** It runs on your own machine; the daily run and the public page are not switched on yet. An AI agent read all 19 rows changed by the previous round and 40 random postings against the live boards and found no wrong verdict; that was before the last changes, which opened 5 more roles. No person has checked any verdict.

A posting is `open`, `closed` or `unclear`. The rule: `open` needs positive proof, and any sign of a limit makes it `unclear`.

`open` means an office or "Remote - India" label with nothing in the text pointing elsewhere, or a worldwide location
("Remote, Global") where neither the title, the location nor the text names a place or sets a condition (citizenship,
visa, clearance, a required time zone, fixed hours, office and so on). A bare "Remote" is never opened by its description.
Offices in India are shown separately from remote roles.

An open job is called remote only when something says so: its location, a plain sentence such as "All of our roles are
remote" or "This role is fully remote", or the job board's own remote setting. An In-Office, Hybrid or Onsite label
overrules these; a sentence saying this role is hybrid or done in an office, beside a remote claim, makes it `unclear`.

## Run it

Needs Python 3.12 or newer and internet access. From this folder:

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt      # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m pytest                               # offline tests
.venv/Scripts/python -m remote_from_india update             # fetch, judge, record history (about 1 minute)
.venv/Scripts/python -m remote_from_india build              # write site/index.html and site/feed.xml
.venv/Scripts/python -m remote_from_india evaluate labels/machine-drafted.jsonl
.venv/Scripts/python -m http.server 8102 --directory site    # open http://localhost:8102; Ctrl+C stops it
```

`update` asks each board once (one request a second, User-Agent `remote-from-india/0.1`, answers cached in `cache/` for an hour)
and keeps history in `data/history.sqlite`. Boards are listed in `boards.txt` (`greenhouse|ashby|lever <token>`).

## How it works

- `sources.py` fetches Greenhouse, Ashby and Lever boards and turns each posting into a `Job`.
- `rules.py` is the whole decision: each location is sorted into India (43 places and states), worldwide, outside India
  (countries, nationality words, regions, US states, about 145 cities), maybe India (APAC, Asia) or filler. Title and
  description are read for limits. Only places outside India: `closed`, unless the text welcomes India or "any country
  where we hire", which is `unclear`. `tests/test_hostile.py` is one table of hostile postings and US-only phrases.
- `history.py` keeps first seen, last seen and every change. A job missing from a successfully fetched board's full list
  is closed; if it returns it is reopened, and counts as new in the feed only if it was closed to India when it left. A failed fetch only records the failure. An open job not seen for 7 days
  becomes `unclear`; a board removed from `boards.txt` is dropped 30 days after it was last seen. A posting with a
  missing or wrongly typed field is skipped and reported, and is not counted as gone.
- `site.py` and `templates/index.html` write one static page and an RSS feed of remote roles opened in the last 14 days.
  The page is a station sign whose boards pick the list (remote, India offices, unclear, closed, latest changes). Every row
  quotes the words that decided it, with the date last seen and a link. A remote row whose quote does not say remote also shows the words or board setting that do. Tab, company and filter text are kept in the URL.
  The font is Hind (SIL OFL, `fonts/LICENSE.txt`), shipped with the site; the page asks nothing of other hosts.
- `evaluate <labels.jsonl>` prints precision and recall per verdict and lists every mistake. Each line needs `key`, `verdict`, `checked_by`.
- `.github/workflows/daily.yml` runs `update` and `build` daily, deploys to Pages and keeps `history.sqlite` on a `data`
  branch (a missing file is a first run only when that branch does not exist). **This workflow has not been run.** Only its
  YAML syntax was checked.

Setup on GitHub: Settings > Pages > Source "GitHub Actions"; Settings > Actions > General > Workflow permissions "Read and write"
(the workflow asks for `contents: write`, `pages: write`, `id-token: write`). GitHub pauses scheduled workflows after 60 days
without repository activity; re-enable it in the Actions tab.

## What is measured

- One run on 22 Dec 2026 over 28 boards: 1,772 engineering postings, 137 open (64 remote, 73 in India offices), 20 unclear,
  1,615 closed. Of the 64 remote, the words come from the location for 47, from a description sentence for 10 and from the
  board's setting for 7.
- 277 offline tests pass; a test that tries to reach the network fails.
- 20 hostile postings written after the rules were finished, and not used to tune them: 13 judged acceptably, 6 wrongly
  `open` (a limit worded without any known word, such as "our approved list of locations") and 1 wrongly called remote.
- Accuracy on real postings is **not measured**: the AI check above is a small sample, and no labels checked by a person exist.

## Limits

- Limits are found by a word list. A limit worded without one ("our approved list of locations", "a +1 phone number",
  an unlisted nationality word) is missed, and a worldwide role can then show as `open`.
- The place lists are finite. An unlisted city in the location field makes a role `unclear`; in the text of a worldwide
  role it is missed unless a word such as "based in" or "office" is beside it.
- Harmless wording ("our team spans many time zones") can still make a real worldwide role `unclear`.
- A closed role decided by the board's office list quotes the posting's location line. Where the code finds no line (32 roles in
  this run, at Stripe and Cloudflare; in two of them a "locations" heading with a list below, which it does not read) it quotes the office list's label, which the posting's text does not contain.
- `labels/machine-drafted.jsonl` was drafted by the model that wrote the rules, from 30 open and 40 closed random postings plus every unclear one.
  It is not human-checked, goes stale as postings leave the boards (they then show as mistakes) and agrees with the rules by construction, so its scores prove nothing; replace it with human labels.
- "Engineering" is decided from the job title only; some non-software engineering titles are included.
- Postings can change after they are fetched; verdicts are as of the last update.
