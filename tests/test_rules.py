"""The verdict rules, through judge(), including each trap named in the spec."""
import pytest

from remote_from_india.model import Job, Place
from remote_from_india.rules import is_engineering_role, judge


def job(location="Remote", description="", title="Software Engineer", extra=(), workplace=""):
    places = [Place("location", location)] + [Place("offices", e) for e in extra]
    return Job("greenhouse", "acme", "1", title, "https://example.com/1", places, description, workplace)


def verdict(**kwargs):
    return judge(job(**kwargs)).verdict


@pytest.mark.parametrize("location, expected", [
    ("Bengaluru, India", "open"),
    ("Remote - India", "open"),
    ("Bangalore, India - Remote", "open"),
    ("Remote, Global", "open"),
    ("Remote - United States", "closed"),
    ("Remote (EMEA)", "closed"),
    ("Tokyo, Japan", "closed"),
    ("Remote, APAC", "unclear"),
    ("Remote", "unclear"),
    ("Hybrid", "unclear"),
    ("", "unclear"),
])
def test_location_field(location, expected):
    assert verdict(location=location) == expected


def test_office_in_india_is_shown_separately_from_remote():
    assert judge(job(location="Gurugram")).mode == "office"
    assert judge(job(location="Remote - India")).mode == "remote"
    assert judge(job(location="Remote, Global")).mode == "remote"


def test_every_verdict_quotes_its_source():
    result = judge(job(location="Remote - United States"))
    assert (result.quote, result.field) == ("Remote - United States", "location")


# --- traps named in the spec ---

@pytest.mark.parametrize("location", ["Indiana", "Indianapolis, IN", "Remote, Indiana, USA", "Indianapolis"])
def test_indiana_is_not_india(location):
    assert verdict(location=location) != "open"


def test_remote_first_is_not_evidence_of_anything():
    text = "We are a remote-first company. Coinbase is remote-first but not remote-only."
    assert verdict(location="Remote", description=text) == "unclear"


def test_equal_opportunity_boilerplate_is_ignored():
    text = "We do not discriminate on the basis of race, national origin, citizenship, or any other protected status."
    assert verdict(location="Remote", description=text) == "unclear"
    assert verdict(location="Bengaluru", description=text) == "open"


def test_benefits_text_naming_countries_is_ignored():
    text = "Flexible time off in the US, generous entitlement in other countries. 401(k) in the US, provident fund in India."
    assert verdict(location="Remote - United States", description=text) == "closed"
    assert verdict(location="Remote", description=text) == "unclear"


@pytest.mark.parametrize("word", ["focus", "business", "status", "USD$500", "Join us", "bonus", "campus"])
def test_us_inside_other_words_is_not_the_united_states(word):
    assert judge(job(location=f"Remote {word}")).verdict == "unclear"


def test_us_as_a_standalone_capital_pair_is_the_united_states():
    assert verdict(location="Remote (US)") == "closed"
    assert verdict(location="Remote, U.S.") == "closed"


# --- the description can override the location ---

def test_remote_with_us_work_authorisation_is_closed():
    result = judge(job(location="Remote", description="Must be authorized to work in the United States."))
    assert result.verdict == "closed"
    assert result.field == "description"
    assert "authorized to work in the United States" in result.quote


def test_candidates_must_live_somewhere_else_is_closed():
    assert verdict(location="Remote", description="This role is open to candidates residing in Canada.") == "closed"


def test_the_text_alone_never_opens_a_role():
    assert verdict(location="Remote", description="This role will be remote, and based in India.") == "unclear"


def test_description_cannot_open_a_job_whose_location_is_elsewhere():
    text = "This role is open to candidates based in India."
    assert verdict(location="Remote - Germany", description=text) == "unclear"


def test_contradiction_is_unclear():
    text = "You must be authorized to work in the United States."
    assert verdict(location="Bengaluru", description=text) == "unclear"
    assert verdict(location="Remote, Global", description=text) == "closed"


# --- holes that would make a closed job look open ---

@pytest.mark.parametrize("location", ["Anywhere in the US", "Global - Americas", "Worldwide (excluding India)"])
def test_worldwide_word_beside_a_named_place_is_not_worldwide(location):
    assert verdict(location=location) != "open"


def test_worldwide_listed_beside_a_country_is_unclear():
    posting = Job("ashby", "acme", "1", "Engineer", "https://x", [Place("location", "Canada"),
                  Place("secondaryLocations", "Remote, Global")], "")
    assert judge(posting).verdict == "unclear"


def test_office_labels_only_count_when_the_location_says_nothing():
    assert verdict(location="Remote - United States", extra=["Bengaluru"]) == "closed"
    assert verdict(location="Hybrid", extra=["Bengaluru"]) == "open"
    assert verdict(location="N/A", extra=["India Locations"]) == "open"


def test_any_country_we_operate_in_beside_a_named_country_is_unclear():
    text = "This position can be based remotely in any country where we have a hiring presence."
    assert verdict(location="Japan", description=text) == "unclear"


def test_a_place_named_anywhere_stops_a_worldwide_role_being_open():
    assert verdict(location="Remote, Global", description="Our customers are in India and Brazil.") == "unclear"
    assert verdict(location="Remote, Global", description="We are a team of builders.") == "open"
    assert verdict(location="Remote, Global", title="Engineer (US only)") != "open"


def test_a_negative_word_does_not_flip_another_clause():
    text = "You must be based in India; we cannot cover relocation."
    assert verdict(location="Remote - India", description=text) == "open"
    assert verdict(location="Remote, Global", description="We can't hire in India at this time.") == "closed"


def test_dots_in_abbreviations_do_not_cut_sentences():
    assert verdict(location="Remote, Global", description="Must be authorized to work in the U.S. or Canada.") == "closed"
    result = judge(job(location="Remote, Global", description="Intro. Candidates must reside in the U.S. We are kind."))
    assert result.quote == "Candidates must reside in the U.S."


@pytest.mark.parametrize("location, description, workplace, expected", [
    ("Bengaluru", "", "", "office"),
    ("Remote - India", "", "", "remote"),
    ("In-Office", "", "", "office"),
    ("Gurugram", "All of our roles are remote.", "", "remote"),
    ("Remote - India", "", "hybrid", "office"),
    ("Hybrid, Pune", "This role will be remote.", "", "office"),
    ("India", "", "remote", "remote"),
])
def test_remote_or_office(location, description, workplace, expected):
    text = description or "Hello."
    places = [Place("location", location), Place("offices", "Remote India")] if location == "In-Office" else [Place("location", location)]
    posting = Job("greenhouse", "acme", "1", "Engineer", "https://x", places, text, workplace)
    assert judge(posting).mode == expected


def test_title_filter_uses_whole_words_and_job_types():
    assert is_engineering_role("Engineering Manager, Accounting Products")
    assert is_engineering_role("Software Engineer, Customer Platform")
    assert not is_engineering_role("Customer Support Engineer")
    assert not is_engineering_role("Solutions Architect")
    assert not is_engineering_role("Head of Developer GTM")


@pytest.mark.parametrize("sentence", [
    "This role is not open to candidates residing in India.",
    "Candidates located in India are not eligible.",
    "We are unable to hire anyone based in India for this role.",
])
def test_negative_sentences_never_open(sentence):
    assert verdict(location="Remote", description=sentence) != "open"
    assert verdict(location="Remote - India", description=sentence) == "unclear"


def test_pay_sentences_never_open():
    text = "The salary range for candidates based in India is 20 to 30 lakh."
    assert verdict(location="Remote", description=text) == "unclear"


def test_citizenship_not_required_is_not_a_restriction():
    assert verdict(location="Remote", description="US citizenship is not required.") == "unclear"


def test_description_open_needs_a_location_that_does_not_point_elsewhere():
    assert verdict(location="Bochum", description="This role will be remote, and based in India.") == "unclear"


def test_time_zone_limits_make_a_worldwide_role_unclear():
    text = "You will need 4 hours of overlap with the US Pacific time zone."
    assert verdict(location="Remote, Global", description=text) == "unclear"


def test_title_country_settles_a_bare_remote_location():
    assert verdict(location="Remote", title="Backend Engineer - Japan") == "closed"
    assert verdict(location="Remote", title="Global Payments Engineer") == "unclear"


def test_address_country_settles_a_bare_remote_location():
    posting = Job("ashby", "acme", "1", "Engineer", "https://example.com", [Place("location", "Remote"),
                  Place("address.addressCountry", "US | EU")], "")
    assert judge(posting).verdict == "closed"


def test_which_roles_count_as_engineering():
    assert is_engineering_role("Senior Backend Engineer")
    assert is_engineering_role("Member of Technical Staff")
    assert not is_engineering_role("Sales Engineer")
    assert not is_engineering_role("Account Executive")
    assert not is_engineering_role("Staff Product Manager, Developer Experience")


@pytest.mark.parametrize("sentence", ["Location: United States", "Location: Remote (US)", "Based in the US or Canada.",
                                      "Not open to candidates outside the US."])
def test_india_label_beside_a_us_line_is_unclear_and_shows_both(sentence):
    job = Job("greenhouse", "acme", "1", "Software Engineer", "", [Place("location", "Remote - India")], sentence)
    verdict = judge(job)
    assert verdict.verdict == "unclear"
    assert verdict.quote == "Remote - India" and sentence.rstrip(".") in verdict.field


@pytest.mark.parametrize("location, description, workplace, mode, quote, field", [
    ("Remote - India", "", "", "remote", "Remote - India", "location"),
    ("Bangalore, India", "Join us. All of our roles are remote, however some may differ.", "", "remote",
     "All of our roles are remote, however some may differ.", "description"),
    ("Bangalore, India", "We work all-remote.", "", "remote", "We work all-remote.", "description"),
    ("India", "", "remote", "remote", "", "setting"),
    ("Bangalore, India", "We are a remote-first company with a remote team.", "", "office", "", ""),
    ("Bangalore, India", "This role is not remote.", "", "office", "", ""),
    ("Bangalore, India", "Some of our roles are remote.", "", "office", "", ""),
])
def test_remote_needs_words_or_the_board_setting(location, description, workplace, mode, quote, field):
    posting = Job("ashby", "acme", "1", "Software Engineer", "", [Place("location", location)], description, workplace)
    verdict = judge(posting)
    assert (verdict.verdict, verdict.mode, verdict.remote_quote, verdict.remote_field) == ("open", mode, quote, field)


def test_global_that_does_not_say_remote_is_unclear():
    posting = Job("ashby", "acme", "1", "Software Engineer", "", [Place("location", "Global")], "")
    assert judge(posting).verdict == "unclear"


@pytest.mark.parametrize("sentence", [
    "You must be based in Ghana.", "British applicants only.", "Candidates must be stateside.", "A security clearance is required.",
    "Green card holders preferred.", "You will work 9 to 5 CST.", "This is a hybrid role.", "We are hiring across Africa.",
    "We cannot hire in APAC for this role.", "You must work from our headquarters every day."])
def test_any_sign_of_a_limit_stops_a_worldwide_role_being_open(sentence):
    assert verdict(location="Remote, Global", description=sentence) != "open"


@pytest.mark.parametrize("location", ["Hyderabad, Pakistan", "Delhi, New York", "Delhi, NY, USA", "APAC ex-India",
                                      "Remote, APAC (non-India)", "Remote, anywhere but India"])
def test_places_that_only_look_like_india(location):
    assert verdict(location=location) != "open"


@pytest.mark.parametrize("sentence", [
    "Unlike all-remote companies, we are office-first.", "This role is partly remote.", "This role is not eligible for remote work.",
    "All of our roles are remote except engineering.", "We were all-remote until 2023.", "Our customers are all-remote teams.",
    "We are moving away from being an all-remote company.", "This role is remote-friendly, with four days in the office."])
def test_a_sentence_that_takes_remote_back_is_not_proof_of_it(sentence):
    assert judge(job(location="Bengaluru, India", description=sentence)).mode != "remote"


@pytest.mark.parametrize("sentence", ["This is a hybrid role with three days in our Pune office.", "Work location: London"])
def test_text_against_a_remote_india_label_is_unclear(sentence):
    assert verdict(location="Remote - India", description=sentence) == "unclear"


def test_any_country_where_we_hire_is_unclear_not_closed():
    text = "NOTE: this role can be located anywhere Acme has a hiring presence."
    assert verdict(location="Germany", description=text) == "unclear"
    assert verdict(location="United States", description="You can work from anywhere in the US.") == "closed"


def test_an_internal_office_label_is_replaced_by_the_posting_own_location_line():
    result = judge(job(location="In-Office", description="Intro.\nAvailable Locations: Bangalore India", extra=["Remote India"]))
    assert (result.verdict, result.quote, result.field) == ("open", "Available Locations: Bangalore India", "description")


def test_a_state_code_alone_marks_a_place_outside_india():
    assert verdict(location="Reno, NV") == "closed"


def test_a_us_pay_sentence_does_not_contradict_an_india_label():
    text = "The salary range for candidates based in the United States is listed below."
    assert verdict(location="Remote - India", description=text) == "open"


def test_a_not_before_the_remote_phrase_takes_it_back():
    text = "It is not the case that this role is remote."
    assert judge(job(location="Bengaluru, India", description=text)).mode == "office"


def test_only_a_short_line_counts_as_saying_where_the_job_is():
    story = "Location has shaped our story since two founders met in Berlin " + "and kept on building things " * 5 + "."
    assert verdict(location="Remote - India", description="Location: Berlin") == "unclear"
    assert verdict(location="Remote - India", description=story) == "open"


@pytest.mark.parametrize("sentence, expected", [
    ("Have managed teams that work asynchronously across disparate time zones.", "open"),
    ("You will be the only engineer on this platform.", "open"),
    ("You must be in a compatible time zone.", "unclear"),
    ("We need four hours within our time zone.", "unclear"),
    ("Your time zone should be close to ours.", "unclear"),
    ("Candidates in a similar time zone are preferred.", "unclear"),
    ("This role works in the Eastern time zone.", "unclear"),
    ("This role follows Mountain time.", "unclear"),
    ("Hours follow the Pacific timezone.", "unclear"),
    ("Time zone alignment with the team is expected.", "unclear"),
    ("Only engineers from our list may apply.", "unclear"),
    ("We are the only platform that hires citizens.", "unclear")])
def test_time_zones_and_only_count_when_they_ask_something(sentence, expected):
    assert verdict(location="Remote, Global", description=sentence) == expected


@pytest.mark.parametrize("body, quote", [
    ("Intro.\nAvailable Locations: Austin, TX", "Available Locations: Austin, TX"),
    ("Available Location: Seoul", "Available Location: Seoul"),
    ("Available Locations: Austin, TX; Washington D.C.", "Available Locations: Austin, TX; Washington D.C."),
    ("We pay well.", "Austin, TX")])
def test_a_closed_office_label_is_replaced_by_the_posting_own_line(body, quote):
    result = judge(job(location="Hybrid", description=body, extra=["Austin, TX"]))
    assert (result.verdict, result.quote) == ("closed", quote)
