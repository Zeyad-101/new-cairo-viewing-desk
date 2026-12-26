"""Recognize one explicit uncertainty and validate the buyer's direct reply."""

import re
from dataclasses import dataclass

from desk import answers, finance
from desk.dialogue import _single_answer
from desk.explicit import _DISTRICT
from desk.fields import Fact, _DIGITS
from desk.hybrid import _UNSAFE
from desk.qualification import covered
from desk.risk import blocked


@dataclass(frozen=True)
class Issue:
    field: str
    choices: tuple
    peers: list[Fact]
    fragment: str


_PAIR = {"installment_max", "cadence"}
_DEPOSIT = r"(?:down(?: ?payment)?|deposit|up[ -]?front|(?:ال|ك)?مقدم)"
_PERCENT = r"(?:100|[1-9]\d?(?:\.\d+)?|five|ten|fifteen|twenty|thirty|fifty)\s*(?:[%٪]|percent|في المية|في الميه)"
_PRICE = r"(?:budget|price|total|(?:ال)?ميزاني(?:تي|ة|ه)|السعر|إجمالي)"
_PAYMENT = r"(?:instal{1,2}ments?|payments?|(?:ال)?قسط|(?:ال)?أقساط)"
_VISIT = r"(?:visit|viewing|tour|[أا]عاين|معاين[هة]|[أا]شوف الشقة)"
_ROOM = r"(?:bedrooms?|beds?|غرف(?: نوم)?|[أا]وض(?: نوم)?|غرفتين|[أا]وضتين)"
_GREETING = {"hi", "hello", "please", "thanks", "شكرا", "السلام عليكم", "مساء الخير"}


def _financial_number(amount: int) -> bool:
    return amount >= 1000 and not 1900 <= amount <= 2100


def _amount(value: str) -> int | None:
    """Reject years and small standalone numbers that might be room counts."""
    amount = finance.bare_amount(value)
    return amount if amount is not None and _financial_number(amount) else None


def _limits(value: str):
    for field, role in (("price_max", _PRICE), ("down_max", _DEPOSIT)):
        match = re.fullmatch(rf"(?:(?:my|our) )?{role}(?: is|:)? (.+)", value)
        if not match:
            continue
        limits = re.sub(r"^(?:between|from|من|بين) ", "", match[1])
        amounts = re.split(r"\s+(?:or|and|to|لحد|إلى|الى|أو|او|و)\s+|\s*[-–/]\s*", limits)
        if len(amounts) == 2:
            # Explicit alternatives can share a trailing scale ("9 to 10 million").
            scale = re.fullmatch(r"\d+(?:\.\d+)?\s*(million|m|مليون|thousand|k|[أا]لف)", amounts[1])
            if scale and re.fullmatch(r"\d{1,3}(?:\.\d+)?", amounts[0]):
                amounts[0] += " " + scale[1]
            left, right = map(_amount, amounts)
            if left and right and left != right:
                return field, (left, right)


def _unknown(raw: str):
    value = " ".join(raw.translate(_DIGITS).casefold().split()).rstrip("؟?")
    if re.fullmatch(rf"(?:maybe|perhaps|possibly|not sure about|مش متأكد من|ممكن|يمكن) (?:a |an |ال)?{_VISIT}", value):
        return "wants_visit", (True, False)
    value = re.sub(r"^(?:i need|i want|we want|(?:i'm )?looking for|عايز[هة]?|محتاج[هة]?|بدور على) ", "", value)
    rooms = re.split(r"\s+(?:or|أو|او|ولا)\s+|\s*[/–-]\s*", value)
    if len(rooms) == 2 and re.search(rf"\b{_ROOM}\b", value):
        left, right = map(answers._bedrooms, rooms)
        if left and right and left != right:
            return "bedrooms", (left, right)
    if re.fullmatch(
        rf"(?:(?:(?:i|we) can (?:pay|put|do)|i have|معايا|هحط|[أاه]قدر [أا]دفع) )?"
        rf"(?:{_PERCENT} (?:for the |as a )?{_DEPOSIT}|(?:my |our )?{_DEPOSIT}(?: is| of|:| في حدود)? {_PERCENT}"
        rf"|(?:i|we) (?:could|can) put down {_PERCENT})",
        value,
    ):
        return "down_max", ()
    for name, frequency in finance._CADENCE.items():
        if re.fullmatch(rf"(?:i can pay in )?(?:{_PAYMENT} )?{frequency.pattern}(?: {_PAYMENT})?", value):
            return "cadence", (name,)
    payment = re.fullmatch(
        rf"(?:(?:my )?{_PAYMENT}(?: limit)?(?: is| of|:)? (.+)|(.+?) (?:per )?{_PAYMENT})", value
    )
    if payment and (amount := _amount(payment[1] or payment[2])):
        return "installment_max", (amount,)
    return _limits(value)


def _parts(text: str):
    # Preserve the conjunction between the two ends of a budget range.
    start = 0
    for separator in finance._SPLIT.finditer(text):
        if separator[0].strip().casefold() == "and" and re.search(
            r"\bbetween [^,;،]+$", text[start:separator.start()], re.I
        ):
            continue
        yield text[start:separator.start()].strip()
        start = separator.end()
    yield text[start:].strip()


def _deferred(raw: str):
    """Respect an explicit deferral until the buyer volunteers a decision."""
    value = " ".join(raw.casefold().replace("’", "'").split())
    preference = re.fullmatch(r"(?:i'd|we'd|i would|we would) prefer (.+)", value)
    if preference:
        issue = _unknown(preference[1])
        if issue and issue[0] == "cadence":
            return issue
    for field, role in (("price_max", _PRICE), ("down_max", _DEPOSIT)):
        if re.fullmatch(
            rf"(?:(?:i |we )?haven't (?:worked out|decided on)|(?:i'm )?not sure about|"
            rf"مش متأكد[ةه]? من) (?:my |our |the )?{role}(?: yet| لسه)?", value
        ):
            return field, ()
    if re.fullmatch(
        rf"ممكن {_VISIT} بس مش [أا]كيد|مش عارف[ةه]? (?:لسه )?هقدر [أا]جي ولا لأ|"
        rf"(?:i'm )?not sure (?:yet )?if i can {_VISIT}", value
    ):
        return "wants_visit", (True, False)


def detect(text: str, *, held: bool = False) -> Issue | None:
    """Return one resolvable fragment only when all other requirements are known."""
    if not text.strip() or answers.phone_like(text) or _UNSAFE.search(text):
        return None
    if amount := _amount(text.strip()):
        return Issue("amount_role", (amount,), [], text.strip())
    unknown = None
    peers = []
    clauses = re.sub(r"\s+و(?=مش )", "،", text) if held else text
    for part in _parts(clauses):
        if not part or part.casefold() in _GREETING:
            continue
        # A district is often attached to the ambiguous bedroom count.
        area = re.search(rf" (?:in|في) ({_DISTRICT})$", part, re.I)
        fragment = part[:area.start()] if area else part
        issue = _unknown(fragment)
        if held and not issue:
            issue = _deferred(fragment)
        if issue and (not area or issue[0] == "bedrooms"):
            if unknown:
                return None
            unknown = (*issue, fragment)
            if area:
                peers.append(Fact(field="district", value="fifth_settlement", quote=area[1]))
            continue
        district = re.fullmatch(
            rf"(?:(?:i'll|we'll) buy in {_DISTRICT}|{_DISTRICT} مناسب (?:ليا|لينا))", part, re.I
        )
        group = ([Fact(field="district", value="fifth_settlement", quote=part)]
                 if district else covered(part))
        if not group or blocked(part):
            return None
        peers.extend(group)
    if not unknown:
        return None
    field, choices, fragment = unknown
    fields = {f.field for f in peers}
    if (len(fields) != len(peers) or field in fields or (field in _PAIR and fields & _PAIR)
            or any(f.explicit_correction or f.quote not in text for f in peers)):
        return None
    return Issue(field, choices, peers, fragment)


def answer(text: str, issue: Issue) -> list[Fact]:
    """Only a direct reply about the outstanding field can settle it."""
    if not issue or not text.strip() or len(text) > 128 or blocked(text) or re.search(r"[?؟]", text):
        return []
    field = issue.field
    target = "installment_max" if field == "cadence" else field
    reply = re.sub(r"[,،]?\s+(?:please|لو سمحت)[.!]?$", "", text.strip(), flags=re.I)
    facts = _single_answer(reply, target, True) or covered(reply)
    if not facts or any(f.explicit_correction or f.quote not in text for f in facts):
        return []
    values = {f.field: f.value for f in facts}
    if any(not _financial_number(values[k]) for k in values.keys() & {"price_max", "down_max", "installment_max"}):
        return []
    if field == "amount_role":
        if values.keys() not in ({"price_max"}, {"down_max"}, _PAIR):
            return []
        if "price_max" in values and not finance._PRICE.search(reply.casefold()):
            return []
        return facts if issue.choices[0] in values.values() else []
    if values.keys() != (_PAIR if field in _PAIR else {field}):
        return []
    return facts if not issue.choices or values[field] in issue.choices else []
