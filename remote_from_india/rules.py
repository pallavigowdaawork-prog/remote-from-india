"""Can someone living in India apply for this job?  The answer is open, closed or unclear.

The one rule: "open" needs positive proof, and any sign of a limit makes it "unclear". `kind_of_place` sorts each
listed location, `DescriptionEvidence` reads the title and description for limits, `decide` combines them. India listed:
open unless the text points elsewhere. Worldwide: open only if nothing names a place or sets a condition. Only places
outside India: closed. Office labels and address countries count only when the location field says nothing.
"""
import re
import unicodedata

from .model import Job, Place, Verdict

INDIA_WORDS = """india, bengaluru, bangalore, mumbai, delhi, gurugram, gurgaon, hyderabad, pune, chennai, noida, kolkata,
    ahmedabad, kochi, jaipur, chandigarh, coimbatore, thiruvananthapuram, trivandrum, lucknow, indore, nagpur,
    vadodara, surat, bhubaneswar, visakhapatnam, mysuru, mysore, mangalore, vijayawada, patna, bhopal, guwahati,
    dehradun, thane, faridabad, ghaziabad, kerala, karnataka, maharashtra, tamil nadu, telangana, gujarat"""
# Lists are comma separated (names can have spaces). A job tied to a place outside India is closed to India.
COUNTRIES = """afghanistan, albania, algeria, america, andorra, angola, antigua, argentina, armenia, australia, austria,
    azerbaijan, bahamas, bahrain, bangladesh, barbados, belarus, belgium, belize, benin, bhutan, bolivia, bosnia,
    botswana, brazil, brunei, bulgaria, burkina faso, burundi, cabo verde, cambodia, cameroon, canada, chad, chile,
    china, colombia, comoros, congo, costa rica, croatia, cuba, cyprus, czech republic, czechia, denmark, djibouti,
    dominica, dominican republic, ecuador, egypt, el salvador, england, eritrea, estonia, eswatini, ethiopia, fiji,
    finland, france, gabon, gambia, germany, ghana, greece, grenada, guatemala, guinea, guyana, haiti, honduras,
    hong kong, hungary, iceland, indonesia, iran, iraq, ireland, israel, italy, ivory coast, jamaica, japan, jordan,
    kazakhstan, kenya, kiribati, korea, kosovo, kuwait, kyrgyzstan, laos, latvia, lebanon, lesotho, liberia, libya,
    liechtenstein, lithuania, luxembourg, madagascar, malawi, malaysia, maldives, mali, malta, mauritania, mauritius,
    mexico, moldova, monaco, mongolia, montenegro, morocco, mozambique, myanmar, namibia, nauru, nepal, netherlands,
    new zealand, nicaragua, niger, nigeria, north macedonia, norway, oman, pakistan, palau, palestine, panama,
    paraguay, peru, philippines, poland, portugal, puerto rico, qatar, romania, russia, rwanda, samoa, san marino,
    saudi arabia, scotland, senegal, serbia, seychelles, sierra leone, singapore, slovakia, slovenia, somalia,
    south africa, spain, sri lanka, sudan, suriname, sweden, switzerland, syria, taiwan, tajikistan, tanzania,
    thailand, timor, togo, tonga, trinidad, tunisia, turkey, turkiye, turkmenistan, tuvalu, uganda, ukraine,
    united arab emirates, united kingdom, united states, uruguay, uzbekistan, vanuatu, venezuela, vietnam, wales,
    yemen, zambia, zimbabwe"""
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
REGIONS = """emea, europe, european, north america, namer, amer, americas, latam, latin america, latin american, dach,
    benelux, nordic, nordics, scandinavia, middle east, africa, african, oceania, caribbean, eea, schengen,
    european economic area, american, americans, british, canadian, german, french, dutch, irish, spanish, italian,
    polish, portuguese, swiss, swedish, australian, japanese, chinese, brazilian, mexican, stateside, the states"""

# Regions that probably include India but do not say so: never open, never closed.
MAYBE_INDIA_WORDS = "apac, apj, apjc, japac, asia, asia pacific"
WORLDWIDE_WORDS = "worldwide, global, globally, anywhere"
# A location that says "except India" or "not US" is too tricky to read: unknown.
EXCLUSION_WORDS = "excl, excluding, except, outside, not, no, non, ex, but, without, other than"
FILLER_WORDS = "remote, hybrid, in-office, in office, onsite, on-site, distributed, n/a, na, location, tbd, flexible, hq, office"

# Capital-letter abbreviations, matched case-sensitively so "US" is never found inside "focus" or "business",
# and "USD$500" or "Join us" are not the United States. Dots are removed first, so "U.S." is "US".
ABBREVIATIONS = re.compile(r"(?<![\w.$])(?:US|USA|UK|EU|UAE|SF)(?!\w)|(?i:\bthe us\b)")
US_STATE_CODE = re.compile(
    r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|IL|IA|KS|KY|LA|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR"
    r"|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)(?!\w)"
)
TIME_ZONES = re.compile(r"\b(?:EST|EDT|ET|CST|CDT|CT|MST|MT|PST|PDT|PT|CET|CEST|GMT|BST|AEST|JST|SGT)\b|UTC[+-]?\d|(?i:\b(?:eastern|pacific|central|mountain)(?: (?:standard|daylight|european|summer))* time(?: ?zones?)?\b)")
ASKS = r"(?:must|should|need\w*|requir\w+|overlap\w*|within|between|compatible|same|similar|close|prefer\w*|align\w*|expect\w*|your|our)"
# Signs of a limit where no place is named. "time zones" counts only beside an ASKS word; a named zone counts alone.
LIMIT = re.compile(
    r"\b(?:(?<!not )(?<!read-)(?:(?<!the )only|only(?! (?:\w+ )?(?:engineer|developer|sre)\b))|except(?:ion|ing)?|exclud\w+|citizen\w*|residen\w+|resid(?:e|es|ing)|(?:based|located|live|living) "
    r"(?:in|within)|relocat\w+|clearance|visas?|permit|green card|sponsor(?:ship)?|work authori[sz]\w+|authori[sz]ed to|"
    r"eligib\w+|right to work|e-verify|social security|w-?2|1099|itar|export control\w*|domestic|lower 48|contiguous|"
    r"nationals?|nationality|passport|fixed hours|\d{1,2}(?::\d\d)? ?[ap]m|\d{1,2}:\d\d|overlap (?:with|of|between)|hours? (?:of )?overlap|(?:working|business|core) hours|office|hybrid|on-?site|headquarters?)\b"
    rf"|\b{ASKS}\b[^.]{{0,60}}\btime ?zones?\b|\btime ?zones?\b[^.]{{0,60}}\b{ASKS}\b", re.I)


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
    if EXCLUSION.search(text) or TIME_ZONES.search(text):
        return "unknown"
    if INDIA.search(text):
        # "Delhi, New York" and "Hyderabad, Pakistan" are not India; "New York or Bengaluru" lists both.
        if any(INDIA.search(part) and names_outside_india(part) for part in re.split(r";|\||/|&| or | and ", text)):
            return "unknown"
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
# A clause speaks to the candidate: a STRONG word, or a WEAK one plus an ADDRESSEE, and it is not ABOUT_OTHERS.
STRONG = re.compile(r"\b(?:only|authori[sz]\w+ (?:\w+ ){0,3}work|work authori[sz]ation|employment authori[sz]ation|eligible to work|right to work|citizen\w*|permit|relocat\w+|work from|hir\w+|consider\w*)\b", re.I)
WEAK = re.compile(r"\b(?:based|located|within|resid\w+|live|living)\b", re.I)
ADDRESSEE = re.compile(r"\b(?:you|your|you're|must|candidates?|applicants?|role|position|job)\b", re.I)
ABOUT_OTHERS = re.compile(r"\b(?:reports? to|managers?|directors?|employees|colleagues|customers|users|people|teams?|groups?)\b", re.I)
ANY_COUNTRY = re.compile(r"\b(?:any country|anywhere)\b.{0,60}?\b(?:presence|we (?:operate|hire))\b", re.I)
STATED_ELSEWHERE = re.compile(r"^\W*(?:(?:work|job|position|office) )?(?:location\b|based in\b)|\bcandidates outside\b", re.I)
LOCATION_LINE = re.compile(r"^\W*(?:(?:available|office|job|work) )?locations?\b", re.I)
# A sentence saying this very role is partly or wholly done in an office.
OFFICE = re.compile(
    r"\bthis (?:is a |role is |position is )(?:\w+ )?hybrid\b|\bhybrid (?:role|position)\b"
    r"|\b(?:you will|you'll|you must|this role|this position)\b[^.]{0,60}\b(?:(?:from|in) (?:the|our) [^.]{0,30}(?:office|headquarters)|days? (?:a|per) week)", re.I)
REMOTE_LABEL = re.compile(r"remote|anywhere|work from home", re.I)
# Only a plain statement about this role or all roles counts, and nothing may take it back.
REMOTE_SENTENCE = re.compile(
    r"(?:\bthis (?:role|position) (?:is|will be) (?:an? )?(?:fully |100% )?remote"
    r"|\bthis is an? (?:fully |100% )?remote (?:role|position)"
    r"|\ball (?:of )?(?:our )?(?:roles|positions) (?:are|is) (?:fully )?remote"
    r"|\b(?:we are|we\u2019re|we're|we work) (?:an? )?(?:fully )?all-remote"
    r"|\bremote(?:ly)?,? (?:from )?(?:anywhere )?in India)\b"
    r"(?!-|[^.,;]*\b(?:except|until|but|days?|office)\b)", re.I)
NOT_REMOTE = re.compile(r"\b(?:not|no|never|unlike|isn't|partly|some|many|most|hybrid)\b", re.I)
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
    india, outside: a clause speaking to the candidate welcomes India; requires somewhere else or rules India out.
    stated: a short "Work location: ..." line naming somewhere else. office: partly or wholly done in an office.
    wider: "any country where we operate". limit: any place or condition at all, enough to stop worldwide being open.
    """

    def __init__(self, job: Job):
        self.india = self.outside = self.stated = self.office = self.wider = self.limit = None
        for field, text in (("title", job.title), ("description", job.description)):
            for sentence in sentences(text):
                self._read(field, sentence)

    def _note(self, kind: str, place: Place) -> None:
        setattr(self, kind, getattr(self, kind) or place)

    def _read(self, field: str, sentence: str) -> None:
        plain = sentence.replace(DOT, "")
        flat = squash(plain)
        place = Place(field, shorten(sentence.replace(DOT, ".")))
        if ANY_COUNTRY.search(flat):
            self._note("wider", place)
        outside, india = names_outside_india(plain), bool(INDIA.search(flat))
        if outside or india or MAYBE_INDIA.search(flat) or LIMIT.search(flat) or TIME_ZONES.search(flat):
            self._note("limit", place)
        if OFFICE.search(flat) and not NEGATION.search(flat):
            self._note("office", place)
        if len(plain) < 160 and outside and not india and STATED_ELSEWHERE.search(plain):
            self._note("stated", place)
        for clause in CLAUSES.split(plain):
            has_india, has_outside = bool(INDIA.search(squash(clause))), names_outside_india(clause)
            if (has_india or has_outside) and not PAY_TALK.search(plain) and self._speaks_to_candidate(clause):
                if not NEGATION.search(clause):
                    self._note("india" if has_india else "outside", place)
                elif has_india:
                    self._note("outside", place)
                else:  # "not open to candidates outside the US" contradicts an India label
                    self._note("stated", place)

    @staticmethod
    def _speaks_to_candidate(clause: str) -> bool:
        strong = STRONG.search(clause) or (WEAK.search(clause) and ADDRESSEE.search(clause))
        return bool(strong) and not ABOUT_OTHERS.search(clause)


BACKUP_FIELDS = ("offices", "address.addressCountry")  # trusted only when the location field says nothing


def first_place(kinds: list[tuple[str, Place]], kind: str) -> Place | None:
    return next((place for k, place in kinds if k == kind), None)


def own_words(job: Job, place: Place, *wanted) -> Place:
    """An office-list label is on no page: quote the posting's own line about the place, if it has one."""
    lines = sorted((s.replace(DOT, ".") for s in sentences(job.description)), key=lambda line: not LOCATION_LINE.search(line))
    found = next((line for fits in wanted for line in lines if fits(line)), None)
    return Place("description", shorten(found)) if found and place.field in BACKUP_FIELDS else place


def open_verdict(job: Job, place: Place, said: DescriptionEvidence) -> Verdict:
    """An open role is remote only when something says so: the location, a plain sentence about this role or all
    roles, or the board's own workplace setting. An In-Office, Hybrid or Onsite label overrules them."""
    shown = own_words(job, place, lambda line: INDIA.search(squash(line)))
    where = " ".join(p.text for p in job.places if p.field in ("location", "categories.location"))
    if re.search(r"in-?office|hybrid|on-?site", where, re.I) or job.workplace in ("hybrid", "onsite"):
        return Verdict("open", "office", shown.text, shown.field)
    remote = (place.text, place.field) if REMOTE_LABEL.search(place.text) else None
    for sentence in [] if remote else sentences(job.description):
        plain = sentence.replace(DOT, ".")
        found = REMOTE_SENTENCE.search(plain)
        if found and not NOT_REMOTE.search(plain[:found.end()]):
            remote = (shorten(plain, found.start()), "description")
            break
    if not remote and job.workplace == "remote":
        remote = ("", "setting")
    if remote and said.office:
        return conflict(shown, said.office)
    return Verdict("open", "remote" if remote else "office", shown.text, shown.field, *(remote or ()))


def judge(job: Job) -> Verdict:
    kinds = [(kind_of_place(p.text), p) for p in job.places if p.text.strip() and p.field not in BACKUP_FIELDS]
    if all(k == "filler" for k, _ in kinds):
        backups = [p for p in job.places if p.field in BACKUP_FIELDS] + [Place("title", job.title)]
        kinds += [(k, p) for k, p in ((kind_of_place(p.text), p) for p in backups if p.text.strip()) if k in ("india", "outside")]
    return decide(job, kinds, DescriptionEvidence(job))


def decide(job: Job, kinds: list[tuple[str, Place]], said: DescriptionEvidence) -> Verdict:
    india, world, outside = (first_place(kinds, k) for k in ("india", "worldwide", "outside"))
    if india:
        blocker = said.stated or (said.outside if not said.india else None)
        return conflict(india, blocker) if blocker else open_verdict(job, india, said)
    if world and outside:
        return conflict(outside, world)
    if world:
        if said.outside:
            return Verdict("closed", "", said.outside.text, said.outside.field)
        if said.limit:
            return conflict(world, said.limit)
        verdict = open_verdict(job, world, said)  # "Global" alone is neither an Indian office nor a remote role
        return verdict if verdict.mode != "office" else Verdict("unclear", "", world.text, f"{world.field} (does not say remote)")
    if outside and all(k in ("outside", "filler") for k, _ in kinds):
        if said.india or said.wider:
            return conflict(outside, said.india or said.wider)
        city = re.compile(rf"\b{re.escape(outside.text.split(',')[0])}\b")
        shown = own_words(job, outside, lambda line: city.search(line) and not INDIA.search(squash(line)),
                          lambda line: LOCATION_LINE.search(line) and kind_of_place(line) == "outside")
        return Verdict("closed", "", shown.text, shown.field)
    # The location settles nothing. The text may close the job, but never opens it.
    shown = first_place(kinds, "unknown") or first_place(kinds, "maybe") or (kinds[0][1] if kinds else Place("title", job.title))
    if said.outside:
        return conflict(shown, said.india) if said.india else Verdict("closed", "", said.outside.text, said.outside.field)
    return Verdict("unclear", "", shown.text, shown.field)


def conflict(place: Place, other: Place) -> Verdict:
    """Two statements disagree, so say nothing definite. Quote one and name the other."""
    return Verdict("unclear", "", place.text, f"{place.field} (disagrees with {other.field}: {other.text[:160]})")
