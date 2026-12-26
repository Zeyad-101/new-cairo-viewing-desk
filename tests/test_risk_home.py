"""Exercise evidence checks on buyer prose, independently of model availability."""

import pytest

from desk.fields import Fact
from desk.risk_home import verify_home


def fact(field, value, quote, correction=False):
    return Fact(field=field, value=value, quote=quote, explicit_correction=correction)


def test_home_anchors_survive_free_prose_and_preserve_quotes():
    text = ("After months abroad we'd love a three-bedroom place in Fifth Settlement for our family. "
            "Total budget 11m. وأستلم بنهاية ٢٠٢٩، نقدر نيجي نعاين يوم السبت؟")
    home = [
        fact("bedrooms", 3, "three-bedroom"),
        fact("district", "fifth_settlement", "Fifth Settlement"),
        fact("handover_by", "2029-12-31", "أستلم بنهاية ٢٠٢٩"),
        fact("wants_visit", True, "نقدر نيجي نعاين"),
        fact("visit_preference", "saturday", "السبت"),
    ]
    assert verify_home(text, [*home, fact("price_max", 11000000, "11m")]) == (home, False)
    assert verify_home(text, home[:-1]) == (home[:-1], True)
    assert verify_home("11m total", []) == ([], False)


@pytest.mark.parametrize("text,quote,count", [
    ("We'd prefer 2BR in town", "2BR", 2),
    ("بندور على شقة بأوضتين نوم", "أوضتين نوم", 2),
    ("محتاج تلات غرف نوم عشان الأولاد", "تلات غرف", 3),
    ("Could you find us a ٣ bed flat please?", "٣ bed", 3),
])
def test_count_must_be_anchored_to_a_bedroom_word(text, quote, count):
    beds = fact("bedrooms", count, quote)
    assert verify_home(text, [beds]) == ([beds], False)
    assert verify_home(text, [fact("bedrooms", count + 1, quote)]) == ([], True)
    assert verify_home(text, []) == ([], True)


@pytest.mark.parametrize("text,quote", [
    ("My old unit has 2 bedrooms", "2 bedrooms"),
    ("2 bedrooms or 3 bedrooms", "2 bedrooms"),
    ("Two or three bedrooms", "three bedrooms"),
    ("Need at least 2 bedrooms", "2 bedrooms"),
    ("We don't want 2 bedrooms", "2 bedrooms"),
    ("12 bedrooms", "2 bedrooms"),
    ("2 bedrooms", "2"),
    ("2 bedrooms", "2 Bedrooms"),
])
def test_clipped_or_ambiguous_count_cannot_be_confirmed(text, quote):
    assert verify_home(text, [fact("bedrooms", 2 if "three" not in quote else 3, quote)]) == ([], True)


@pytest.mark.parametrize("text", [
    "I'm living in Fifth Settlement currently", "My friend wants Fifth Settlement",
    "Not Fifth Settlement", "Fifth Settlement or Zayed", "I work in Fifth Settlement",
    "Fifth Settlement. Actually Zayed.", "Fifth Settlement. Fifth Settlement.",
])
def test_incidental_or_ambiguous_district(text):
    assert verify_home(text, [fact("district", "fifth_settlement", "Fifth Settlement")]) == ([], True)


@pytest.mark.parametrize("text,quote,deadline", [
    ("For us possession by December 2030 matters.", "by December 2030", "2030-12-31"),
    ("We'll need keys before 2029.", "before 2029", "2028-12-31"),
    ("Handover before 1 March 2028", "before 1 March 2028", "2028-02-29"),
    ("Delivery no later than 2029-04-01", "2029-04-01", "2029-04-01"),
    ("التسليم بحد أقصى ٣١ ديسمبر ٢٠٢٨", "٣١ ديسمبر ٢٠٢٨", "2028-12-31"),
    ("محتاج أستلم قبل ٢٠٣٠", "قبل ٢٠٣٠", "2029-12-31"),
    ("عندي لحد فبراير ٢٠٢٨ للاستلام", "فبراير ٢٠٢٨", "2028-02-29"),
])
def test_date_semantics_come_from_the_buyer(text, quote, deadline):
    proposal = fact("handover_by", deadline, quote)
    assert verify_home(text, [proposal]) == ([proposal], False)
    assert verify_home(text, [fact("handover_by", "2035-12-31", quote)]) == ([], True)
    assert verify_home(text, []) == ([], True)


@pytest.mark.parametrize("text,quote", [
    ("My lease runs through 2029", "2029"), ("Delivery after 2029", "2029"),
    ("Could you deliver by 2029?", "2029"), ("Handover before 2029", "2029"),
    ("Handover by 2029 or 2030", "2029"), ("Delivery by 12/11/2029", "2029"),
])
def test_date_cannot_convert_incidental_or_ambiguous_years(text, quote):
    assert verify_home(text, [fact("handover_by", "2029-12-31", quote)]) == ([], True)


@pytest.mark.parametrize("quote,intent", [
    ("I'd like to see it in person", True), ("Can you show me around", True),
    ("Could we come for a viewing", True), ("Let's book a tour", True),
    ("ينفع أشوفها على الطبيعة", True), ("عايزين نعمل site visit", True),
    ("احجزلي معاينة", True), ("أجل المعاينة", False),
    ("I'm not up for a tour yet", False), ("Please hold off on the viewing", False),
    ("No visit yet", False), ("مش جاهزين ننزل معاينات", False),
    ("مش عايز أشوفها على الطبيعة", False),
])
def test_viewing_requires_correct_polarity(quote, intent):
    proposal = fact("wants_visit", intent, quote)
    assert verify_home(quote, [proposal]) == ([proposal], False)
    assert verify_home(quote, [fact("wants_visit", not intent, quote)]) == ([], True)
    assert verify_home(quote, []) == ([], True)


@pytest.mark.parametrize("text,quote", [
    ("I don't want a visit", "visit"), ("مش عايز أعاين", "عايز أعاين"),
    ("Maybe I want a tour", "I want a tour"), ("I want to visit my cousin", "I want to visit"),
    ("I want a tour if approved", "I want a tour"), ("I want a tour. No visit now", "I want a tour"),
    ("Can we see photos?", "see"), ("I want a virtual tour", "I want a virtual tour"),
])
def test_unsupported_viewing_does_not_create_intent(text, quote):
    assert verify_home(text, [fact("wants_visit", True, quote)]) == ([], True)


def test_missing_and_duplicate_proposals_retain_other_supported_fields():
    district = fact("district", "fifth_settlement", "التجمع")
    beds = fact("bedrooms", 2, "غرفتين")
    text = "غرفتين في التجمع"
    assert verify_home(text, [district]) == ([district], True)
    assert verify_home(text, [beds, beds, district]) == ([district], True)
    amended = fact("bedrooms", 2, "غرفتين", True)
    assert verify_home(text, [amended, district]) == ([district], True)
    assert verify_home("قصدي غرفتين", [amended]) == ([amended], False)


@pytest.mark.parametrize("clause", [
    "I want a tour of your gym", "I'd like a brochure about the viewing",
    "Can you tell me about the tour", "Do I need a visit", "I didn't ask to visit",
    "I want to visit after you secure funding", "Can I visit the office",
])
def test_an_unrelated_request_with_a_visit_word_is_not_an_invitation(clause):
    assert verify_home(clause, [fact("wants_visit", True, clause)]) == ([], True)


@pytest.mark.parametrize("text,quote", [
    ("I can't visit Saturday but maybe later", "can't visit"),
    ("I want a tour, but not Saturday", "I want a tour"),
])
def test_refused_day_must_not_be_scheduled(text, quote):
    facts = [fact("wants_visit", False, quote), fact("visit_preference", "saturday", "Saturday")]
    verified, issue = verify_home(text, facts)
    assert issue and facts[1] not in verified


@pytest.mark.parametrize("text,field,value", [
    ("Not in Fifth Settlement", "district", "fifth_settlement"),
    ("Fifth Settlement is where I work", "district", "fifth_settlement"),
    ("I don't want 2 bedrooms", "bedrooms", 2),
    ("Delivery by 2029 is too late", "handover_by", "2029-12-31"),
    ("We don't need keys by 2029", "handover_by", "2029-12-31"),
    ("قبل ٢٠٣٠ مش عايز أستلم", "handover_by", "2029-12-31"),
    ("التسليم بحد أقصى ٢٠٢٩ أو ٢٠٣٠", "handover_by", "2029-12-31"),
])
def test_broad_quotes_cannot_bypass_negation(text, field, value):
    assert verify_home(text, [fact(field, value, text)]) == ([], True)


@pytest.mark.parametrize("text", [
    "Two bedrooms. Handover by 2029", "Two bedrooms, keys before 2030",
    "Two bedrooms. أشوفها على الطبيعة؟", "Two bedrooms, delivery unknown",
    "Two bedrooms, not in Zayed", "Two bedrooms. By 2029 at the latest",
])
def test_omitted_qualifying_terms_require_review(text):
    beds = fact("bedrooms", 2, "Two bedrooms")
    assert verify_home(text, [beds]) == ([beds], True)


@pytest.mark.parametrize("text,quote", [
    ("I'd like to tour a three bedroom apartment", "tour"),
    ("Can we come see the flat?", "see the flat"),
    ("عايز أعاين الشقة", "أعاين"),
])
def test_short_tour_quote_requires_a_direct_request(text, quote):
    visit = fact("wants_visit", True, quote)
    assert visit in verify_home(text, [visit])[0]
    assert not verify_home("I want a flat. Information about a " + quote, [visit])[0]
