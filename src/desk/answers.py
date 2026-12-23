"""Interpret a short reply only when the caller verified the delivered question."""

import re

from desk.fields import Fact, _BEDS, _CADENCE, _DIGITS, _MONEY, normalize_money


_COUNTS = {
    **{word: count for count, word in _BEDS.items()},
    "واحد": 1, "واحدة": 1, "واحده": 1, "اتنين": 2, "اثنين": 2,
    "تلات": 3, "تلاتة": 3, "ثلاث": 3, "ثلاثة": 3,
    "اربع": 4, "أربع": 4, "أربعة": 4, "اربعة": 4,
}
_VISIT = {
    "yes": True, "نعم": True, "أيوه": True, "ايوه": True, "أيوة": True, "ايوة": True,
    "no": False, "لا": False,
}
_FREQUENCIES = {
    "monthly": _CADENCE["monthly"] + r"|each month|a month|بالشهر|شهرياً",
    "quarterly": _CADENCE["quarterly"] + r"|every quarter|each quarter|a quarter|"
                 r"كل (?:تلات|ثلاث|ثلاثة|تلاتة|3) (?:شهور|أشهر|اشهر)|كل ربع سنة",
}


def _bedrooms(reply: str) -> int | None:
    if reply in {"غرفتين", "أوضتين", "اوضتين", "حجرتين"}:
        return 2
    count = re.sub(r"[ -]?(?:bedrooms?|beds?|غرف(?: نوم)?|أوض|اوض|حجرات)$", "", reply)
    return int(count) if re.fullmatch("[1-9]", count) else _COUNTS.get(count)


def phone_like(text: str) -> bool:
    # A long ungrouped identifier is unsafe to treat as a financial answer.
    return bool(re.search(r"\d{10,}|(?<!\d)(?:\+?20|0)1[0125](?:[ -]?\d){8}(?!\d)",
                          text.translate(_DIGITS)))


def answer(text: str, field: str | None) -> list[Fact] | None:
    """None leaves unsupported or more complex turns to the ordinary pipeline."""
    if not field or len(text) > 96 or phone_like(text):
        return None
    reply = " ".join(text.translate(_DIGITS).casefold().split())
    reply = re.sub(r"[.!]$", "", reply).strip()

    def fact(name, value):
        return Fact(field=name, value=value, quote=text)

    try:
        if field == "wants_visit" and reply in _VISIT:
            return [fact(field, _VISIT[reply])]
        if field == "district" and re.fullmatch(
            r"(?:fifth|5th) settlement|ب?التجمع(?: الخامس)?|(?:el )?tagamo[au]3", reply
        ):
            return [fact(field, "fifth_settlement")]
        if field == "bedrooms" and (count := _bedrooms(reply)):
            return [fact(field, count)]
        if field == "handover_by":
            if before := re.fullmatch(r"(?:before|قبل) ([0-9]{4})", reply):
                return [fact(field, f"{int(before[1]) - 1:04d}-12-31")]
            if deadline := re.fullmatch(r"(?:by )?([0-9]{4}-[0-9]{2}-[0-9]{2})", reply):
                return [fact(field, deadline[1])]
        # normalize_money also accepts contextual labels. Require bare amounts
        # first so an explicit price cannot become a down payment or vice versa.
        if field in ("price_max", "down_max") and _MONEY.fullmatch(reply):
            return [fact(field, normalize_money(reply))]
        if field == "installment_max":
            for cadence, pattern in _FREQUENCIES.items():
                for shape in (rf"(.+) (?:{pattern})", rf"(?:{pattern}) (.+)"):
                    if (pair := re.fullmatch(shape, reply)) and _MONEY.fullmatch(pair[1]):
                        return [fact(field, normalize_money(pair[1])), fact("cadence", cadence)]
    except ValueError:
        # Invalid calendar date or unsupported EGP amount.
        return None
    return None
