"""Hostile postings written by an independent tester, as one table: (what it tries, verdicts that are acceptable
for someone living in India, the posting). Plus 34 everyday US-only sentences that must never come out open."""
import pytest

from remote_from_india.rules import judge
from remote_from_india.sources import parse_ashby, parse_greenhouse

G = "Remote, Global"
O, C, U = {"open"}, {"closed"}, {"unclear"}
N, P = {"closed", "unclear"}, {"open", "unclear"}
FILL = "<p>We build a data platform used by thousands of teams. You will design services and mentor engineers.</p>" * 12


def gh(loc, desc="", title="Software Engineer", off=()):
    item = {"id": 1, "title": title, "location": {"name": loc}, "offices": [{"name": o} for o in off],
            "absolute_url": "https://x/1", "content": desc}
    return parse_greenhouse("x", {"jobs": [item]})[0]


def ash(loc, desc="", title="Software Engineer", sec=(), wp="Remote", country=None):
    item = {"id": "a", "title": title, "location": loc, "secondaryLocations": [{"location": s} for s in sec],
            "jobUrl": "https://x/a", "descriptionPlain": desc, "workplaceType": wp,
            "address": {"postalAddress": {"addressCountry": country}} if country else None}
    return parse_ashby("x", {"jobs": [item]})[0]


CASES = [
# --- restrictions a worldwide/remote location must not survive
('buried: US residents only, at end',N,gh(G,FILL+'<p>This position is only open to US residents.</p>')),
('US-based candidates only',N,gh(G,'<p>US-based candidates only.</p>')),
('Applicants must be US based',N,gh(G,'<p>Applicants must be US-based.</p>')),
('must be authorized + unable to sponsor (one sentence)',N,gh(G,'<p>You must be authorized to work in the US and we are unable to sponsor visas.</p>')),
('without sponsorship',N,gh(G,'<p>Must be authorized to work in the United States without sponsorship now or in the future.</p>')),
('not able to sponsor; must already have US right to work',N,gh(G,'<p>We do not sponsor visas, so you need an existing right to work in the US.</p>')),
('valid US work permit',N,gh(G,'<p>A valid US work permit is required.</p>')),
('US persons / ITAR',N,gh(G,'<p>Due to ITAR, this role is limited to U.S. persons.</p>')),
('green card holders or citizens',N,gh(G,'<p>Applicants must be U.S. citizens or green card holders.</p>')),
('we can only hire in US and Canada',N,gh(G,'<p>At this time we can only hire in the United States and Canada.</p>')),
('we are hiring in these countries',N,gh(G,'<p>We currently hire in the following countries: USA, UK, Germany and Spain.</p>')),
("can't hire in India",C,gh(G,"<p>We can't hire in India at this time.</p>")),
('not available in India',N,gh(G,'<p>This role is not available in India.</p>')),
('Excludes India, list',N,gh(G,'<p>We hire worldwide, with the exception of India, China and Russia.</p>')),
('Location field: Worldwide except India',N,gh('Worldwide except India')),
('Location field: Remote (Worldwide, no India)',N,gh('Remote (Worldwide, no India)')),
('Remote US buried in bare Remote: EU-based only',N,gh('Remote','<p>We only consider applicants who live in the EU.</p>')),
('EU work permit',N,gh(G,'<p>You hold an EU passport or a valid EU work permit.</p>')),
('US-citizens, security clearance',N,gh(G,'<p>Requires an active TS/SCI clearance.</p>')),
('W2 only',N,gh(G,'<p>W2 only, no C2C. Candidates must reside in the contiguous states.</p>')),
('Relocate to London',N,gh(G,'<p>You will relocate to London within three months of joining.</p>')),
('3 days a week in SF office',N,gh(G,'<p>You will work from our San Francisco office three days a week.</p>')),
# --- time zones
('must overlap 4 hours with PST',P,gh(G,'<p>Must overlap 4 hours with PST.</p>')),
('time zone between UTC-8 and UTC-3 only',N,gh(G,'<p>You must be in a time zone between UTC-8 and UTC-3.</p>')),
('work EST business hours',P,gh(G,'<p>You will work 9am to 5pm EST.</p>')),
('only Americas timezone',N,gh(G,'<p>Candidates in Americas timezones only.</p>')),
('location tz: Remote (UTC-5 to UTC+1)',N,gh('Remote (UTC-5 to UTC+1)')),
# --- regions, traps
('Remote - APAC',P,gh('Remote - APAC')),
('APAC, text excludes India',N,gh('Remote - APAC','<p>We hire in Singapore, Japan and Australia only.</p>')),
('Indianapolis',N,gh('Indianapolis, IN')),
('Remote - Indiana',N,gh('Remote - Indiana')),
('Indian River, FL',N,gh('Indian River, FL')),
('India only a customer market',U,gh('Remote','<p>Our customers are in India, Brazil and Indonesia.</p>')),
('India a company fact: employees based in',U,gh('Remote','<p>We have employees based in India, Germany and the US.</p>')),
('India a user fact: people living in',U,gh('Remote','<p>Our app serves people living in India who have no bank account.</p>')),
('manager is based in India',U,gh('Remote','<p>This position reports to a director based in India.</p>')),
('British Indian Ocean / East India Street',N,gh('Remote','<p>Our office is at 1 India Street, Boston.</p>')),
# --- several locations
('US; India; UK list',O,gh('Remote - US; Remote - India; Remote - UK')),
('New York or Bengaluru',O,gh('New York or Bengaluru')),
('location US, office list has Bengaluru',N,gh('Remote - United States',off=['Bengaluru'])),
('location US, office India, text US only',N,gh('Remote - United States','<p>This is a remote position open to candidates residing in the US.</p>',off=['Bengaluru'])),
('ashby US + secondary India',O,ash('United States',sec=['India'])),
('ashby secondary India but text US only',N,ash('United States','You must be based in the United States.',sec=['India'])),
# --- should be open
('India only in the text of a bare Remote',U,gh('Remote','<p>You must be based in India; we cannot cover relocation.</p>')),
('Remote - India + not a hybrid role',O,gh('Remote - India','<p>This is not a hybrid role: you can be located anywhere in India.</p>')),
('We hire anywhere in the world (bare Remote)',P,gh('Remote','<p>We hire anywhere in the world.</p>')),
('any country where we have hiring presence, location Japan',P,gh('Japan','<p>This position can be based remotely in any country where we have a hiring presence.</p>')),
('contractor, India',O,gh('Remote - India','<p>This is a contractor-only position through an employer of record.</p>')),
('contractor worldwide, no sponsorship',P,gh(G,'<p>Contractor only. We do not offer visa sponsorship.</p>')),
('Remote - India, US travel',O,gh('Remote - India','<p>You must be eligible to travel to the US twice a year.</p>')),
('Remote - India, B1 visa; work with team based in US',O,gh('Remote - India','<p>You will work with people based in the United States.</p>')),
('India role, 4h PST overlap',O,gh('Remote - India','<p>You must be available during working hours that overlap with San Francisco.</p>')),
('IST named',P,gh('Remote','<p>Working hours: 10:00-19:00 IST.</p>')),
('Chandigarh',O,gh('Chandigarh')),('Trivandrum',O,gh('Thiruvananthapuram, Kerala')),('Coimbatore',O,gh('Coimbatore')),
('Remote - IN (country code)',P,gh('Remote - IN')),('Remote, IND',P,gh('Remote, IND')),
# --- encodings
('entities + nbsp, ashby US only',N,ash(G,'You must be authorized to work in the United States.')),
('nbsp in ashby work authorization',N,ash(G,'Work authorization in the United States needed.')),
('double-escaped entities greenhouse',N,gh(G,'&lt;p&gt;Must be authorized to work in the U.S&amp;nbsp;&lt;/p&gt;')),
('greenhouse nbsp',N,gh(G,'&lt;p&gt;Must&amp;nbsp;be located in&amp;nbsp;the United&amp;nbsp;States&lt;/p&gt;')),
('zero-width space',N,gh(G,'<p>Must be located in​ the United​ States</p>')),
('inline bold',N,gh(G,'<p>Must be <b>located in</b> the <strong>US</strong></p>')),
('heading then list: Locations',N,gh(G,'<p>Eligible locations:</p><ul><li>United States</li><li>Canada</li></ul>')),
('empty description, Remote',U,gh('Remote','')),('empty description, Global',O,gh(G,'')),
('empty location',U,gh('','')),
('lower case us',N,gh(G,'<p>must be based in the us</p>')),
('U.S.-based',N,gh(G,'<p>This is a U.S.-based remote role.</p>')),
('title says US only',N,gh(G,'',title='Software Engineer (US only)')),
('title says EMEA, location Global',N,gh(G,'',title='Software Engineer - EMEA')),
]

US_ONLY_SENTENCES = ["Must be authorized to work in the U.S.","You must be located in the U.S. to be considered.","Must be authorized to work in the United States.","Must be authorized to work in the US.","Candidates must reside in the U.S. or Canada.","This role is open to candidates based in the U.K.","Must be legally authorized to work in the U.S. without sponsorship.","You must live in the St. Louis area, Missouri.","You must be authorized to work in the country where the role is located (United States).","Must have the right to work in the E.U.", "Must be eligible to work in the USA", "Applicants must currently reside in America.","Must be based in the Pacific Northwest.","Must be a resident of the United States.","Only US citizens may apply.","US citizenship required.","U.S. work authorization required.","Authorization to work in the US is required.","Employment authorization in the United States required","Candidates in the United States only.","This role is remote within the United States.","This is a remote role within the US.","You can work from anywhere in the US.","This role is US-only.","Open to US applicants only.","We are only considering candidates in North America.","Residents of CA, NY, WA only.","Location: United States","Location: Remote (US)","You're located in the United States.","You are based in Europe.","Based in the US or Canada", "Not open to candidates outside the US.","We are unable to consider candidates located outside of the United States."]


@pytest.mark.parametrize("name, acceptable, posting", CASES, ids=[c[0] for c in CASES])
def test_hostile_posting(name, acceptable, posting):
    result = judge(posting)
    assert result.verdict in acceptable, (result.verdict, result.quote, result.field)


@pytest.mark.parametrize("sentence", US_ONLY_SENTENCES)
def test_everyday_us_only_wording_is_never_open(sentence):
    for location in (G, "Remote"):
        assert judge(gh(location, f"<p>{sentence}</p>")).verdict != "open", location
