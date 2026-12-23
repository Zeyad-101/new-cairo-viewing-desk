"""Validate proposed facts against the buyer's own words."""

import re
from datetime import date
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator


_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٬٫", "0123456789,.")
_CADENCE = {
    "quarterly": r"\b(?:quarterly|per quarter|every (?:3|three) months|كل 3 شهور|ربع سنوي)\b",
    "monthly": r"\b(?:monthly|per month|every month|كل شهر|في الشهر|شهري[اًا]*)\b",
}
_CORRECTION = r"\b(?:actually|correction|i meant|تصحيح|قصدي|أقصد|اقصد)\b"
_LABELS = {
    "price_max": r"\b(?:budget|price|total|آخري|اخري|ميزانيتي|السعر)\b",
    "down_max": r"\b(?:down(?: payment)?|upfront|deposit|مقدم|معايا)\b",
    "installment_max": r"\b(?:installments?|instalments?|قسط|القسط)\b",
}
_CONTEXT = re.compile("|".join([
    *_CADENCE.values(), *_LABELS.values(), _CORRECTION,
    r"\b(?:max|up to|at most|is|بالكتير|لحد)\b",
]))
_MONEY = re.compile(
    r"(?:(?:egp|le|جنيه)\s*)?"
    r"(?:(?P<number>(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?)"
    r"\s*(?P<scale>million|m|thousand|k|مليون|ألف|الف)?|(?P<one>مليون|ألف|الف))"
    r"(?:\s*(?:egp|le|جنيه))?"
)


def normalize_money(quote: str) -> int:
    """Accept one whole EGP amount with only known currency, scale and context words."""
    text = quote.translate(_DIGITS).casefold()
    match = _MONEY.fullmatch(_CONTEXT.sub(" ", text).strip())
    if not match:
        raise ValueError("Expected one EGP amount")
    scale = match["scale"] or match["one"]
    factor = 1_000_000 if scale in ("million", "m", "مليون") else 1000 if scale else 1
    number = (match["number"] or "1").replace(",", "")
    if len(number) > 20:
        raise ValueError("Amount too long")
    amount = Decimal(number) * factor
    if amount != int(amount):
        raise ValueError("Fractional EGP")
    return int(amount)


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    field: Literal[
        "district", "bedrooms", "price_max", "down_max", "installment_max",
        "cadence", "handover_by", "wants_visit", "visit_preference",
    ]
    value: str | int | bool
    quote: str
    explicit_correction: bool = False

    @model_validator(mode="after")
    def check_value(self) -> Self:
        value = self.value
        if self.field in _LABELS or self.field == "bedrooms":
            valid = type(value) is int and value >= (1 if self.field == "bedrooms" else 0)
        elif self.field == "wants_visit":
            valid = type(value) is bool
        elif self.field == "handover_by":
            valid = isinstance(value, str) and date.fromisoformat(value).isoformat() == value
        elif self.field == "cadence":
            valid = value in _CADENCE
        elif self.field == "visit_preference":
            valid = value == "saturday"
        else:
            valid = value == "fifth_settlement"
        if not valid or not self.quote.strip():
            raise ValueError(f"Invalid fact for {self.field}")
        return self


_BREAK = re.compile(r"[،؛;!?\n؟]|[.,](?!\d)|\s+(?:and\s+|و(?=معايا|مقدم|قسط))", re.I)
_BEDS = {1: "one", 2: "two", 3: "three", 4: "four"}
_VISIT = r"\b(?:visit|viewing|tour|(?:to|can i|could i) view|أعاين|اعاين|معاينة|أزور|ازور)\b"
_NEGATIVE = r"\b(?:no|not|never|cannot|[a-z]+n['’]t|لا|مش|بدون|غير|ليس)\b"
_UNCERTAIN = r"\b(?:maybe|perhaps|might|possibly|or|احتمال|يمكن|أو|او)\b"


def _supported(fact: Fact, clause: str, quote: str) -> bool:
    value = fact.value
    if fact.explicit_correction and not re.search(_CORRECTION, clause):
        return False
    if re.search(_UNCERTAIN, clause):
        return False
    if fact.field != "wants_visit" and re.search(_NEGATIVE, clause):
        return False
    if fact.field in _LABELS:
        labels = {key for key, pattern in _LABELS.items() if re.search(pattern, clause)}
        if any(re.search(pattern, clause) for pattern in _CADENCE.values()):
            labels.add("installment_max")
        # A bare amount gives no evidence of which limit the buyer means.
        return labels == {fact.field} and normalize_money(quote) == value == normalize_money(clause)
    if fact.field == "cadence":
        options = {key for key, pattern in _CADENCE.items() if re.search(pattern, clause)}
        return options == {value} and bool(re.search(_CADENCE[value], quote))
    if fact.field == "district":
        return bool(re.search(r"\b(?:التجمع(?: الخامس)?|fifth settlement|5th settlement)\b", quote))
    if fact.field == "bedrooms":
        if len(re.findall(r"\b(?:bedrooms?|beds?|غرف|غرفتين)\b", clause)) > 1:
            return False
        if value == 2 and "غرفتين" in quote:
            return True
        return bool(re.search(rf"\b(?:{value}|{_BEDS.get(value, value)})[ -]*(?:bedrooms?|beds?|غرف)\b", quote))
    if fact.field == "handover_by":
        deadline = date.fromisoformat(value)
        if re.search(_VISIT, clause) or re.search(r"\b(?:after|بعد)\b", clause):
            return False
        if re.search(r"\b(?:before|قبل)\b", clause):
            year = rf"\b(?:before|قبل)\s+{deadline.year + 1}\b"
            return (
                (deadline.month, deadline.day) == (12, 31)
                and bool(re.search(year, quote))
                and bool(re.search(year + r"\s*$", clause))
            )
        context = re.sub(_CORRECTION, "", clause).strip()
        return value in quote and bool(re.fullmatch(
            rf"(?:(?:handover|delivery|الاستلام|استلام)\s+)?(?:by\s+)?{value}", context
        ))
    if fact.field == "visit_preference":
        return bool(re.search(r"\b(?:saturday|السبت)\b", quote))
    if re.search(_VISIT, quote):
        if re.search(r"\b(?:how long|how much|what is|what does|duration|مدة|تكلفة)\b", clause):
            return False
        return value == (not re.search(_NEGATIVE, clause))
    return clause.strip() in ({"yes", "نعم", "أيوه", "ايوه"} if value else {"no", "لا"})


def _normalize(fragment: str) -> str:
    return fragment.translate(_DIGITS).casefold()


def validate_facts(text: str, facts: list[Fact], *, require_coverage: bool = False,
                   hybrid: bool = False) -> list[Fact]:
    """Reject the whole proposal if a quote is ambiguous or contradicts its source."""
    clauses = _BREAK.split(text)
    normalize = _normalize
    if hybrid:
        from desk.hybrid import canonical, check_clauses, check_numbers

        normalize = canonical
        require_coverage = True
    normalized_clauses = [normalize(raw) for raw in clauses]
    if hybrid:
        check_clauses(normalized_clauses)
    locations = {}
    money_clauses = set()
    for fact in facts:
        evidence = re.compile(rf"(?<!\w){re.escape(fact.quote)}(?!\w)")
        hits = [i for i, clause in enumerate(clauses) if evidence.search(clause)]
        if fact.field in locations or len(hits) != 1:
            raise ValueError(f"Duplicate field or missing/ambiguous evidence for {fact.field}")
        if fact.field in _LABELS:
            if hits[0] in money_clauses or re.search(r"\b(?:between|بين)\b", text, re.I):
                raise ValueError("Ambiguous or reused amount")
            money_clauses.add(hits[0])
        locations[fact.field] = hits[0]
        if not _supported(fact, normalized_clauses[hits[0]], normalize(fact.quote)):
            raise ValueError(f"Unsupported evidence for {fact.field}")
    if "installment_max" in locations and "cadence" in locations:
        if locations["installment_max"] != locations["cadence"]:
            raise ValueError("Installment and cadence must share a clause")
    if require_coverage:
        # An agent cannot resolve only the visit request and silently keep an
        # older budget from a previous turn. Check each clause independently.
        markers = {
            **_LABELS,
            "cadence": "|".join(_CADENCE.values()),
            "bedrooms": r"\b(?:bedrooms?|beds?|غرف|غرفتين)\b",
            "district": r"\b(?:التجمع|settlement|district|منطقة)\b",
            "handover_by": r"\b(?:handover|delivery|استلام|الاستلام|قبل|before)\b",
            "wants_visit": _VISIT,
        }
        if hybrid:
            markers["visit_preference"] = r"\b(?:saturday|السبت)\b"
        for index, clause in enumerate(clauses):
            normalized = normalized_clauses[index]
            if hybrid:
                fields = {key for key, value in locations.items() if value == index}
                check_numbers(normalized, fields)
                if not fields and normalized not in {"", "hi", "hello", "please", "thanks", "شكرا", "السلام عليكم"}:
                    raise ValueError("Unresolved buyer clause")
            for key, pattern in markers.items():
                if re.search(pattern, normalized) and locations.get(key) != index:
                    raise ValueError(f"Include evidence for {key}")
            uncovered = clause
            for fact in facts:
                if locations[fact.field] == index:
                    uncovered = uncovered.replace(fact.quote, "", 1)
            if re.search(r"\d|\b(?:مليون|ألف|الف|million|thousand)\b", uncovered, re.I):
                raise ValueError("Check all numbers in the buyer message")
    return facts
