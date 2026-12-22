"""The two plain records everything else passes around."""
import html
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Place:
    """One location string exactly as the board wrote it, and which field it came from."""
    field: str
    text: str


@dataclass(frozen=True)
class Job:
    source: str  # greenhouse, ashby or lever
    board: str
    job_id: str
    title: str
    url: str
    places: list[Place]
    description: str
    workplace: str = ""  # remote, hybrid or onsite, only when the board says so
    posted: str = ""  # ISO date the board gives, if any

    @property
    def key(self) -> str:
        return f"{self.source}/{self.board}/{self.job_id}"


@dataclass(frozen=True)
class Verdict:
    verdict: str  # open, closed or unclear
    mode: str  # remote or office; empty unless the verdict is open
    quote: str  # exact words that decided it
    field: str  # where the quote sits: location, offices, description, title, ...
    remote_quote: str = ""  # for remote roles: the words that say so; empty when it is the board's own setting
    remote_field: str = ""  # location, description or setting


def html_to_text(markup: str) -> str:
    markup = re.sub(r"(?i)<li[^>]*>", "\n- ", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</(p|div|li|ul|ol|h\d|tr)>", "\n", markup)
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    return re.sub(r"[ \t\xa0]+", " ", text).strip()
