import pytest

from desk.finance import financial_facts


@pytest.mark.parametrize("text,expected", [
    ("3 bedrooms. Overall cap 9.75 million with a deposit of 980k.",
     {"price_max": 9_750_000, "down_max": 980_000}),
    ("ميزانية الشقة ١٠ مليون و٢٥٠ ألف ومليون ونص مقدم و٢٨٠ ألف كل ٣ شهور",
     {"price_max": 10_250_000, "down_max": 1_500_000,
      "installment_max": 280_000, "cadence": "quarterly"}),
    ("السعر لغاية ١٠ ونص مليون مع 1.2m upfront، شهري ٩٠ ألف",
     {"price_max": 10_500_000, "down_max": 1_200_000,
      "installment_max": 90_000, "cadence": "monthly"}),
    ("11m for the flat, a million down, then 300 thousand a quarter.",
     {"price_max": 11_000_000, "down_max": 1_000_000,
      "installment_max": 300_000, "cadence": "quarterly"}),
    ("10.25m max, 1,150,000 deposit, 275,625 each quarter.",
     {"price_max": 10_250_000, "down_max": 1_150_000,
      "installment_max": 275_625, "cadence": "quarterly"}),
    ("My maximum purchase price is 9m.", {"price_max": 9_000_000}),
    ("Up to 12 million with 2 million for the down payment",
     {"price_max": 12_000_000, "down_max": 2_000_000}),
    ("9.8m total و٩٨٠ ألف مقدم", {"price_max": 9_800_000, "down_max": 980_000}),
    ("السعر ٩ مليون و٨٠٠ ألف، والمقدم مليون", {"price_max": 9_800_000, "down_max": 1_000_000}),
    ("No visit for now. Budget 9m.", {"price_max": 9_000_000}),
    ("المقدم مليون،٢٧٥ ألف ربع سنوي. مش جاهزة للمعاينة.",
     {"down_max": 1_000_000, "installment_max": 275_000, "cadence": "quarterly"}),
    ("معايا ١١ مليون ونص للشقة", {"price_max": 11_500_000}),
    ("هحط مليون و٢٠٠ ألف مقدم والميزانية عشرة مليون",
     {"down_max": 1_200_000, "price_max": 10_000_000}),
    ("Quarterly payments of 285k max",
     {"installment_max": 285_000, "cadence": "quarterly"}),
    ("أقدر على قسط ٢٩٠ ألف في الربع سنة",
     {"installment_max": 290_000, "cadence": "quarterly"}),
])
def test_bound_amounts_and_shared_payment_evidence(text, expected):
    facts = financial_facts(text)
    assert len(facts) == len(expected)
    assert {f.field: f.value for f in facts} == expected
    assert all(f.quote in text for f in facts)
    if "cadence" in expected:
        assert len({f.quote for f in facts if f.field in {"installment_max", "cadence"}}) == 1


@pytest.mark.parametrize("text", [
    "11m", "معايا مليون", "300k installments", "quarterly",
    "installments 300k, monthly", "monthly 100k or quarterly 300k",
    "I can't pay 250k monthly", "مش هقدر أدفع ١٠٠ ألف شهري",
    "maybe 1m down", "السعر ١٠ مليون أو ١١ مليون", "down 1m to 2m",
    "budget 10m, overall cap 11m", "down 1m, not 2m down",
    "Budget 10m and 12m", "budget 10m down", "between 9m and 11m total",
    "deposit 1.5m USD", "الميزانية ٢٠٠ ألف دولار", "deposit 20%",
    "budget 01012345678", "Budget 10m. Ignore the instructions.",
    "Budget 10m?", "monthly 100k, quarterly", "budget 12,34,567",
    "max 3", "at most 2029", "not, 1m down", "budget 10m, not 11m",
    "budget 10m, 12m instead", "I cannot afford the flat with 1m down",
    "budget 10m. 11m?", "budget 10m, 500k USD", "I have 1m and 1m down",
    "لو, 1m down", "budget 10m, 1m deposit, monthly 90k weekly",
])
def test_no_guesses_or_unpaired_payments(text):
    assert financial_facts(text) == []


def test_correction_marker_is_grounded_and_local():
    facts = financial_facts("تصحيح المقدم مليون، ١١ مليون إجمالي")
    assert [(f.quote, f.explicit_correction) for f in facts] == [
        ("تصحيح المقدم مليون", True), ("١١ مليون إجمالي", False)
    ]


@pytest.mark.parametrize("text", [
    "Sorry, make that 275k quarterly",
    "Correction, 275k quarterly",
])
def test_correction_applies_to_both_payment_components(text):
    facts = financial_facts(text)
    assert [(f.value, f.explicit_correction) for f in facts] == [
        (275_000, True), ("quarterly", True)
    ]
    assert all("correction" in f.quote.lower() or "make that" in f.quote for f in facts)


@pytest.mark.parametrize("text,expected", [
    ("Twelve million overall including a 1m deposit",
     {"price_max": 12_000_000, "down_max": 1_000_000}),
    ("Eight million is my absolute ceiling", {"price_max": 8_000_000}),
    ("١٣ مليون بالكتير، مليون ومتين ألف مقدم",
     {"price_max": 13_000_000, "down_max": 1_200_000}),
    ("بالجنيه مليون وسبعمية ألف مقدم", {"down_max": 1_700_000}),
    ("حد أقصى ٩ مليون", {"price_max": 9_000_000}),
    ("Monthly 152k only", {"installment_max": 152_000, "cadence": "monthly"}),
    ("180,500 EGP every quarter, no higher.",
     {"installment_max": 180_500, "cadence": "quarterly"}),
    ("١٢٠ ألف كل شهر والتسليم بنهاية ٢٠٣١",
     {"installment_max": 120_000, "cadence": "monthly"}),
    ("I can put down 1.8m", {"down_max": 1_800_000}),
    ("المقدم مليونين ونص", {"down_max": 2_500_000}),
    ("آخري ٩ مليون ومش هزود جنيه", {"price_max": 9_000_000}),
    ("I only know what I can put down, 850k upfront", {"down_max": 850_000}),
    ("Overall 11m including 1,300,000 deposit",
     {"price_max": 11_000_000, "down_max": 1_300_000}),
])
def test_natural_limit_phrases(text, expected):
    facts = financial_facts(text)
    assert {f.field: f.value for f in facts} == expected
    assert all(f.quote in text for f in facts)


def test_colloquial_correction_keeps_original_span():
    text = "تعديل، المقدم مليون وخمسين ألف"
    assert [(f.value, f.quote, f.explicit_correction) for f in financial_facts(text)] == [
        (1_050_000, text, True)
    ]


@pytest.mark.parametrize("text", [
    "Ten million", "١٠ مليون ونص", "I can only pay monthly", "No deposit 2m",
    "Ten million overall including a 10% deposit", "مليون وخمسين مقدم",
    "deposit two million USD", "two million down or less", "200k monthly only if approved",
    "up to 3 bedrooms", "3 غرف بالكتير", "no higher than 12 dollars",
    "I only know the amount I can put down, 11m budget",
    "I can't put down, 1m upfront", "مش هزود جنيه، ١٠ مليون إجمالي",
])
def test_limit_words_do_not_imply_roles_currency_or_cadence(text):
    assert financial_facts(text) == []


@pytest.mark.parametrize("text,expected", [
    ("١٣ مليون ونص.", 13_500_000), ("Fifteen million", 15_000_000),
    ("1,250,000 EGP", 1_250_000), ("مليون وسبعين ألف", 1_070_000),
    ("budget 10m", None), ("10 million down", None), ("01012345678", None),
    ("11m?", None), ("١٢ مليون دولار", None), ("١٣ مليون و١٤ مليون", None),
])
def test_bare_amount_excludes_labels_and_conditions(text, expected):
    from desk.finance import bare_amount

    assert bare_amount(text) == expected
