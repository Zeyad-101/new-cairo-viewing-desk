"""Rules-only extractor using the same evidence vocabulary as the validator."""

import re

from desk.extract import ReviewRequired
from desk.fields import (
    Fact, _BEDS, _BREAK, _CADENCE, _CORRECTION, _DIGITS, _LABELS, _NEGATIVE,
    _VISIT, normalize_money, validate_facts,
)


def _values(clause: str):
    if re.search(r"\b(?:التجمع|fifth settlement|5th settlement)\b", clause):
        yield "district", "fifth_settlement"
    if "غرفتين" in clause:
        yield "bedrooms", 2
    if bed := re.search(r"\b(\d+|one|two|three|four)[ -]*(?:bedrooms?|beds?|غرف)\b", clause):
        words = {word: count for count, word in _BEDS.items()}
        yield "bedrooms", int(bed[1]) if bed[1].isdigit() else words[bed[1]]

    labels = {name for name, pattern in _LABELS.items() if re.search(pattern, clause)}
    for cadence, pattern in _CADENCE.items():
        if frequency := re.search(pattern, clause):
            yield "cadence", cadence
            if frequency[0] != clause:
                labels.add("installment_max")
    for label in sorted(labels):
        yield label, normalize_money(clause)

    if before := re.search(r"\b(?:before|قبل)\s+(\d{4})\b", clause):
        yield "handover_by", f"{int(before[1]) - 1:04d}-12-31"
    elif deadline := re.search(r"\b\d{4}-\d\d-\d\d\b", clause):
        yield "handover_by", deadline[0]
    if re.search(r"\b(?:saturday|السبت)\b", clause):
        yield "visit_preference", "saturday"
    if re.search(_VISIT, clause) or re.search(r"\b(?:to|can i|could i) view\b", clause):
        yield "wants_visit", not re.search(_NEGATIVE, clause)
    elif clause in {"yes", "نعم", "أيوه", "ايوه", "no", "لا"}:
        yield "wants_visit", clause not in {"no", "لا"}


def baseline(text: str) -> list[Fact]:
    facts = []
    try:
        for fragment in _BREAK.split(text):
            quote = fragment.strip()
            clause = quote.translate(_DIGITS).casefold()
            correction = bool(re.search(_CORRECTION, clause))
            for field, value in _values(clause):
                facts.append(Fact(field=field, value=value, quote=quote, explicit_correction=correction))
        if not facts:
            raise ReviewRequired("No supported facts")
        return validate_facts(text, facts)
    except ValueError:
        raise ReviewRequired("Invalid or unsupported extraction") from None
