"""Can someone living in India apply for this job?  The answer is open, closed or unclear.

In plain words: each listed location is sorted into a kind (`kind_of_place`); the title and description are read clause
by clause for words that speak to the candidate, like "must be authorized to work in the US" (`DescriptionEvidence`);
`decide` combines them. India listed: open. Worldwide listed: open only if nothing anywhere names a particular place.
Only places outside India: closed. Contradictions, time-zone limits and "any country where we operate": unclear.
Office labels and address countries only count when the location field itself says nothing.
"Open" needs words saying India (or the world) is welcome. Silence is never "open": it is "unclear".
Every verdict carries the exact words that decided it and the field they sit in.
"""
import re
import unicodedata

from .model import Job, Place, Verdict

# Lists are comma separated so a name can have several words.
INDIA_WORDS = """india, bengaluru, bangalore, mumbai, delhi, gurugram, gurgaon, hyderabad, pune, chennai, noida, kolkata,
    ahmedabad, kochi, jaipur, chandigarh, coimbatore, thiruvananthapuram, trivandrum, lucknow, indore, nagpur,
    vadodara, surat, bhubaneswar, visakhapatnam, mysuru, mysore, mangalore, vijayawada, patna, bhopal, guwahati,
    dehradun, thane, faridabad, ghaziabad, kerala, karnataka, maharashtra, tamil nadu, telangana, gujarat"""
# Places that are not India. A job tied to one of these is closed to someone living in India.
COUNTRIES = """america, argentina, australia, austria, bangladesh, belgium, brazil, bulgaria, canada, chile, china, colombia,
    costa rica, croatia, czech republic, czechia, denmark, ecuador, egypt, england, estonia, finland, france,
    germany, greece, hong kong, hungary, iceland, indonesia, ireland, israel, italy, japan, jordan, kenya, korea,
    latvia, lithuania, luxembourg, malaysia, malta, mexico, morocco, nepal, netherlands, new zealand, nigeria,
    norway, pakistan, panama, peru, philippines, poland, portugal, qatar, romania, saudi arabia, scotland, serbia,
    singapore, slovakia, slovenia, south africa, spain, sri lanka, sweden, switzerland, taiwan, thailand, turkey,
    turkiye, ukraine, united arab emirates, united kingdom, united states, uruguay, vietnam, wales"""
US_STATES_AND_PROVINCES = """alabama, alaska, arizona, arkansas, california, colorado, connecticut, delaware, florida, hawaii, idaho,
    illinois, indiana, iowa, kansas, kentucky, louisiana, maine, maryland, massachusetts, michigan, minnesota,
    mississippi, missouri, montana, nebraska, nevada, new hampshire, new jersey, new mexico, new york,
    north carolina, north dakota, ohio, oklahoma, oregon, pennsylvania, rhode island, south carolina, south dakota,
    tennessee, texas, utah, vermont, virginia, washington, west virginia, wisconsin, wyoming, ontario, quebec,
    british columbia, alberta"""
CITIES = """san francisco, bay area, silicon valley, nyc, seattle, austin, boston, chicago, denver, los angeles, san diego,
    san jose, palo alto, mountain view, sunnyvale, menlo park, redwood city, foster city, oakland, atlanta, dallas,
    houston, miami, pittsburgh, portland, salt lake city, philadelphia, raleigh, minneapolis, detroit, las vegas,
    nashville, charlotte, indianapolis, pacific northwest, midwest, east coast, west coast, toronto, vancouver,
    montreal, ottawa, calgary, waterloo, london, dublin, paris, berlin, munich, hamburg, frankfurt, amsterdam,
    brussels, madrid, barcelona, lisbon, porto, milan, rome, zurich, geneva, vienna, prague, warsaw, krakow,
    wroclaw, budapest, bucharest, sofia, belgrade, athens, istanbul, stockholm, copenhagen, oslo, helsinki,
    tallinn, riga, vilnius, kyiv, tel aviv, tokyo, osaka, seoul, beijing, shanghai, shenzhen, taipei, manila,
    jakarta, kuala lumpur, bangkok, hanoi, sydney, melbourne, brisbane, auckland, dubai, abu dhabi, riyadh, cairo,
    lagos, nairobi, cape town, johannesburg, mexico city, guadalajara, monterrey, sao paulo, buenos aires, bogota,
    medellin, santiago, lima, montevideo, cork, galway, bordeaux, lyon, grenoble, montpellier, toulouse, princeton,
    georgia, bochum, novi sad, cologne, stuttgart, dusseldorf, utrecht, eindhoven, gothenburg, edinburgh, glasgow,
    manchester, bristol, cambridge, belfast, thessaloniki, cluj, gdansk, poznan, bratislava, zagreb, great britain"""
REGIONS = "emea, europe, european, north america, namer, amer, americas, latam, latin america, dach, benelux, nordics, middle east"

# Regions that probably include India but do not say so: never open, never closed.
MAYBE_INDIA_WORDS = "apac, apj, apjc, japac, asia, asia pacific"
WORLDWIDE_WORDS = "worldwide, global, globally, anywhere"
# A location that says "except India" or "not US" is too tricky to read: unknown.
EXCLUSION_WORDS = "excl, excluding, except, outside, not, no, without, other than"
FILLER_WORDS = "remote, hybrid, in-office, in office, onsite, on-site, distributed, n/a, na, location, tbd, flexible, hq, office"

# Capital-letter abbreviations, matched case-sensitively so "US" is never found inside "focus" or "business",
# and "USD$500" or "Join us" are not the United States. Dots are removed first, so "U.S." is "US".
ABBREVIATIONS = re.compile(r"(?<![\w.$])(?:US|USA|UK|EU|UAE|SF)(?!\w)|(?i:\bthe us\b)")
US_STATE_CODE = re.compile(
    r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|IL|IA|KS|KY|LA|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR"
    r"|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)(?!\w)"
)
TIME_ZONE_ABBREVIATIONS = re.compile(r"\b(?:EST|EDT|PST|PDT|CET|CEST|GMT)\b|UTC[+-]?\d")
TIME_ZONE_WORDS = re.compile(r"\btime ?zones?\b|\boverlap\b|\bworking hours\b|\b(?:Pacific|Eastern|Central European)\b", re.I)


def compile_words(listed: str) -> re.Pattern:
    names = sorted((n.strip() for n in listed.split(",") if n.strip()), key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in names) + r")(?!\w)", re.I)


INDIA, OUTSIDE_INDIA, MAYBE_INDIA, WORLDWIDE, EXCLUSION, FILLER = map(compile_words, [
    INDIA_WORDS, ",".join([COUNTRIES, US_STATES_AND_PROVINCES, CITIES, REGIONS]), MAYBE_INDIA_WORDS, WORLDWIDE_WORDS,
    EXCLUSION_WORDS, FILLER_WORDS])
DOT = "\u2024"  # stands in for the dots of "U.S." while text is cut into sentences


def squash(text: str) -> str:
    """Accents and the dots inside abbreviations go: 'Zürich' is 'Zurich', 'U.S.' is 'US.'."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"(?<=[A-Z])\.(?=\S)", "", plain.replace("\u200b", "").replace("\xa0", " "))


def names_outside_india(text: str) -> bool:
    text = squash(text)
    return bool(OUTSIDE_INDIA.search(text) or ABBREVIATIONS.search(text) or US_STATE_CODE.search(text))


def kind_of_place(text: str) -> str:
    """india, worldwide, maybe, outside, filler or unknown."""
    text = squash(text)
    if EXCLUSION.search(text) or TIME_ZONE_ABBREVIATIONS.search(text):
        return "unknown"
    if INDIA.search(text):
        return "india"
    if WORLDWIDE.search(text) and not names_outside_india(text):
        return "worldwide"
    if MAYBE_INDIA.search(text):
        return "maybe"
    if names_outside_india(text):
        return "outside"
    return "filler" if not re.sub(r"\W+", "", FILLER.sub("", text)) else "unknown"


def is_engineering_role(title: str) -> bool:
    wanted = r"\b(?:engineers?|engineering|developers?|sre|devops|programmer|software|swe)\b|technical staff"
    other_jobs = (r"\b(?:sales|solutions?|support|field|customer|partner|presales) (?:engineers?|architects?)|\bsales\b"
                  r"|customer success|technical support|account (?:executive|manager)|recruit\w*|marketing|gtm\b"
                  r"|developer (?:advocate|relations|evangelist)|technical writer|product manager|program manager|designer")
    return bool(re.search(wanted, title, re.I)) and not re.search(other_jobs, title, re.I)


PAY_TALK = re.compile(r"\$|[€£]|\b(?:salary|pay|compensation|range|ote|bonus|equity|benefits?)\b", re.I)
NEGATION = re.compile(r"\b(?:not|no|never|nor|without|unable|cannot|ineligible|unfortunately|outside|exclud\w+|except\w*|exception)\b|n['\u2019]t", re.I)
# A clause speaks to the candidate when it has a strong word ("must", "only", "authorized"...), or a weaker one
# ("based", "living") together with "you", "candidates", "this role"... and is not about somebody else.
STRONG = re.compile(r"\b(?:only|authori[sz]\w+ (?:\w+ ){0,3}work|work authori[sz]ation|employment authori[sz]ation|eligible to work|right to work|citizen\w*|permit|relocat\w+|work from|hir\w+|consider\w*)\b", re.I)
WEAK = re.compile(r"\b(?:based|located|within|resid\w+|live|living)\b", re.I)
ADDRESSEE = re.compile(r"\b(?:you|your|you're|must|candidates?|applicants?|role|position|job)\b", re.I)
ABOUT_OTHERS = re.compile(r"\b(?:reports? to|managers?|directors?|employees|colleagues|customers|users|people|teams?|groups?)\b", re.I)
ANY_COUNTRY = re.compile(r"\bany country where\b", re.I)
# Wording only a US job uses, even with no place named.
US_JOB = re.compile(r"\b(?:active|current)\b[^.]{0,25}\bclearance\b|\bTS/SCI\b|\bW-?2\b", re.I)
STATED_ELSEWHERE = re.compile(r"^\W*(?:location\b|based in\b)|\bcandidates outside\b", re.I)
REMOTE_LABEL = re.compile(r"remote|anywhere|work from home", re.I)
REMOTE_SENTENCE = re.compile(
    r"\b(?:this|the) (?:role|position)\b[^.;]{0,30}\b(?:is|will be)\b[^.;]{0,20}\bremote\b"
    r"|\bthis is an? (?:fully |100% )?remote (?:role|position)\b"
    r"|\ball(?: of (?:our|the))? (?:roles|positions) (?:are|is) (?:fully )?remote\b"
    r"|\ball-remote\b", re.I)
NOT_ALL_REMOTE = re.compile(r"\b(?:not|no|never|isn't|won't|some|many|most|unless|hybrid)\b", re.I)
CLAUSES = re.compile(r"[;:]|\bbut\b|\bso\b|\band we\b")


def sentences(text: str) -> list[str]:
    """Sentences, with the dots of "U.S." hidden so they do not end a sentence."""
    text = re.sub(r"(?<=[A-Z])\.(?=\S)|(?<=\b[SM]t)\.", DOT, text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\-\u2022])|\n+", text) if s.strip()]


def shorten(sentence: str, start: int = 0) -> str:
    """The whole sentence, or a 300-character slice of it."""
    return sentence if len(sentence) <= 400 else sentence[max(0, start - 100): start + 300]


class DescriptionEvidence:
    """What the title and description say. Each part is a Place holding the quote, or None.

    india:   a clause speaking to the candidate welcomes India.
    outside: such a clause requires somewhere else, or rules India out.
    muddled: a negative clause about somewhere else ("not open to candidates outside the US"): says nothing safe.
    doubt:   a time zone that may exclude India.
    wider:   "any country where we operate": the location field may not be the whole story.
    stated:  a short "Location: ..." or "Based in ..." line naming somewhere else; contradicts an India label.
    named:   any sentence at all that names a place; enough to stop a worldwide role being open.
    """

    def __init__(self, job: Job):
        self.india = self.outside = self.doubt = self.muddled = self.wider = self.named = self.stated = None
        for field, text in (("title", job.title), ("description", job.description)):
            for sentence in sentences(text):
                self._read(field, sentence)

    def _read(self, field: str, sentence: str) -> None:
        plain = sentence.replace(DOT, "")
        place = Place(field, shorten(sentence.replace(DOT, ".")))
        if ANY_COUNTRY.search(plain):
            self.wider = self.wider or place
        if US_JOB.search(plain):
            self.outside = self.outside or place
        if len(plain) < 60 and STATED_ELSEWHERE.search(plain) and names_outside_india(plain) and not INDIA.search(squash(plain)):
            self.stated = self.stated or place
        for clause in CLAUSES.split(plain):
            has_india, has_outside = bool(INDIA.search(squash(clause))), names_outside_india(clause)
            if has_india or has_outside:
                self.named = self.named or place
            if (TIME_ZONE_ABBREVIATIONS.search(clause) or (TIME_ZONE_WORDS.search(clause) and has_outside)) and not (
                    has_india or MAYBE_INDIA.search(clause)):
                self.doubt = self.doubt or place
            if (has_india or has_outside) and not PAY_TALK.search(plain) and self._speaks_to_candidate(clause):
                if NEGATION.search(clause):
                    kind = "outside" if has_india else "muddled"
                else:
                    kind = "india" if has_india else "outside"
                setattr(self, kind, getattr(self, kind) or place)

    @staticmethod
    def _speaks_to_candidate(clause: str) -> bool:
        strong = STRONG.search(clause) or (WEAK.search(clause) and ADDRESSEE.search(clause))
        return bool(strong) and not ABOUT_OTHERS.search(clause)


BACKUP_FIELDS = ("offices", "address.addressCountry")  # trusted only when the location field says nothing


def first_place(kinds: list[tuple[str, Place]], kind: str) -> Place | None:
    return next((place for k, place in kinds if k == kind), None)


def open_verdict(job: Job, place: Place) -> Verdict:
    """An open role is remote only when something says so: the location, a sentence about this role or
    all roles, or the board's own workplace setting. An In-Office, Hybrid or Onsite label overrules them."""
    where = " ".join(p.text for p in job.places if p.field in ("location", "categories.location"))
    if not (re.search(r"in-?office|hybrid|on-?site", where, re.I) or job.workplace in ("hybrid", "onsite")):
        if REMOTE_LABEL.search(place.text):
            return Verdict("open", "remote", place.text, place.field, place.text, place.field)
        for sentence in sentences(job.description):
            plain = sentence.replace(DOT, ".")
            found = REMOTE_SENTENCE.search(plain)
            if found and not NOT_ALL_REMOTE.search(plain[max(0, found.start() - 25):found.end()]):
                return Verdict("open", "remote", place.text, place.field, shorten(plain, found.start()), "description")
        if job.workplace == "remote":
            return Verdict("open", "remote", place.text, place.field, "", "setting")
    return Verdict("open", "office", place.text, place.field)


def judge(job: Job) -> Verdict:
    kinds = [(kind_of_place(p.text), p) for p in job.places if p.text.strip() and p.field not in BACKUP_FIELDS]
    if all(k == "filler" for k, _ in kinds):
        backups = [p for p in job.places if p.field in BACKUP_FIELDS] + [Place("title", job.title)]
        kinds += [(k, p) for k, p in ((kind_of_place(p.text), p) for p in backups if p.text.strip()) if k in ("india", "outside")]
    return decide(job, kinds, DescriptionEvidence(job))


def decide(job: Job, kinds: list[tuple[str, Place]], said: DescriptionEvidence) -> Verdict:
    india, world, outside = (first_place(kinds, k) for k in ("india", "worldwide", "outside"))
    if india:
        blocker = said.muddled or ((said.outside or said.stated) if not said.india else None)
        return conflict(india, blocker) if blocker else open_verdict(job, india)
    if world and outside:
        return conflict(outside, world)
    if world:
        if said.outside:
            return Verdict("closed", "", said.outside.text, said.outside.field)
        blocker = said.doubt or said.named
        if blocker:
            return conflict(world, blocker)
        verdict = open_verdict(job, world)  # "Global" alone is neither an Indian office nor a remote role
        return verdict if verdict.mode == "remote" else Verdict("unclear", "", world.text, f"{world.field} (does not say remote)")
    if outside and all(k in ("outside", "filler") for k, _ in kinds):
        blocker = said.india or said.wider
        return conflict(outside, blocker) if blocker else Verdict("closed", "", outside.text, outside.field)
    return decide_from_description(job, kinds, said)


def conflict(place: Place, other: Place) -> Verdict:
    """Two statements disagree, so say nothing definite. Quote one and name the other."""
    return Verdict("unclear", "", place.text, f"{place.field} (disagrees with {other.field}: {other.text[:160]})")


def decide_from_description(job: Job, kinds: list[tuple[str, Place]], said: DescriptionEvidence) -> Verdict:
    """The location field did not settle it. A clause naming a place may, but never to open when the
    location field points elsewhere."""
    shown = first_place(kinds, "unknown") or first_place(kinds, "maybe") or (kinds[0][1] if kinds else Place("title", job.title))
    if said.outside:
        return conflict(shown, said.india) if said.india else Verdict("closed", "", said.outside.text, said.outside.field)
    if said.doubt or said.muddled:
        blocker = said.doubt or said.muddled
        return Verdict("unclear", "", blocker.text, blocker.field)
    if said.india and all(k in ("filler", "maybe") for k, _ in kinds):
        return open_verdict(job, said.india)
    return Verdict("unclear", "", shown.text, shown.field)
