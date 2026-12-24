"""Check model-selected evidence against the complete original buyer turn."""

import re
from collections import Counter

from desk import explicit, finance, partial
from desk.answers import phone_like
from desk.fields import Fact, _DIGITS, _LABELS, _NEGATIVE
from desk.hybrid import _UNSAFE

_MONEY = {*_LABELS, "cadence"}
_CURRENCY = re.compile(r"[$€£¥%٪]|\b(?:usd|eur|gbp|aed|sar|dollars?|euros?|دولار|ريال|درهم|يورو)\b")
_FILLER = re.compile(
    r"(?:hi|hello|hey)(?: there)?|good (?:morning|evening|afternoon)|thanks?(?: a lot)?|"
    r"thank you(?: very much)?|please|okay|sure|sorry|السلام عليكم|مساء الخير|صباح الخير|"
    r"(?:let me )?(?:clarify|restate)(?: in (?:egp|egyptian pounds))?|to clarify|قصدي بالجنيه|للتوضيح|"
    r"شكرا|من فضلك|لو سمحت|تمام|معلش|أهلا|اهلا"
)
_MEDIA = re.compile(
    r"(?:(?:could|can|may) (?:i|we) (?:get|see)|(?:could|can) you (?:send|share)|please send) "
    r"(?:me |us )?(?:a |the |some )?(?:photos|pictures|floor plans?|brochures?)\??|"
    r"(?:ينفع|ممكن) (?:أشوف|اشوف|تبعتلي|تبعتوا) (?:ال)?(?:رسومات|صور|مسقط)[؟?]?"
)
_HEDGE = re.compile(
    r"maybe|perhaps|not (?:anymore|really|sure|any more)|possibly|on second thought|"
    r"ممكن|يمكن|مش (?:متأكد[ةه]?|عارف[ةه]?)|غيرت رأيي", re.I
)


def uncertain_limit(text: str) -> bool:
    for raw in finance._SPLIT.split(text):
        part = raw.strip()
        if _HEDGE.fullmatch(part.rstrip("?؟")):
            return True
        if part.endswith(("?", "؟")):
            value = part[:-1].casefold().translate(_DIGITS)
            if (finance.bare_amount(value) is not None or
                    any(p.search(value) for p in (finance._PRICE, finance._DOWN,
                        finance._INSTALLMENT, finance._UNRESOLVED, *finance._CADENCE.values()))):
                return True
    return False


_PREFIX = re.compile(
    r"^(?:please|ideally|personally|honestly|for (?:us|me)|in my case|to be clear|"
    r"as far as i['’]m concerned|بالنسبة لي|بالنسبالي|لو سمحت|من فضلك|ياريت)\s+"
)
_SUFFIX = re.compile(
    r"\s+(?:please|thanks|for (?:me|us|our family)|would (?:be great|suit us|work for me)|"
    r"works for (?:us|me)|لو سمحت|من فضلك|شكرا|مناسب(?: لي| ليا)?|يناسبني)$"
)
_HOME_CONTEXT = re.compile(
    r"\b(?:i['’]d|we['’]d|i|we|am|are|would|really|ideally|like|love|after|looking|searching|"
    r"prefer|need|want|buy|to|for|in|my|our|family|us|a|an|the|apartment|flat|unit|please|"
    r"أنا|انا|احنا|إحنا|نفسي|عايز[هة]?|عاوز[هة]?|محتاج(?:ين|ة)?|بدور|بندور|على|في|شقة|تكون|فيها|بس)\b"
)


def _normalize(text: str) -> str:
    value = " ".join(text.casefold().translate(_DIGITS).split())
    value = re.sub(r"^(correction|تصحيح|تعديل):\s*", r"\1 ", value)
    value = re.sub(r"^(?:للتوضيح|to clarify)\s+", "", value)
    value = re.sub(r"\s+و(?:بلكونة|تراس)(?: كبير[ةه]?)? لو متاح[ةه]?$", "", value)
    value = _SUFFIX.sub("", _PREFIX.sub("", value))
    value = re.sub(r"^(?:we|i)(?:['’]d| would) like (?!to )", "want ", value)
    value = re.sub(r"^(?:we['’]re|i['’]m|we are|i am) (?:looking|searching|hunting) for ", "looking for ", value)
    value = re.sub(r"\b(?:a place|a home|an apartment)\b", "a flat", value)
    value = re.sub(r"\b(?:are|is) (?:needed|required|due) by\b", "by", value)
    value = re.sub(r"^((?:could|can|may) (?:i|we)) please ", r"\1 ", value)
    value = re.sub(r"^as for (?:the |my )?", "", value)
    value = re.sub(r"^بالنسبة لل", "ال", value)
    value = re.sub(r"\b(?:my (?:limit|ceiling)|(?:the most )?(?:i|we) can spend)\b", "budget", value)
    value = re.sub(r"\b(?:tops out at|cannot exceed|can['’]t exceed|no more than|مش هقدر [أا]عدي)\b",
                   "max", value)
    value = re.sub(r"^[أا]نا (?=معايا|[أا]قدر|ميزاني)", "", value)
    value = re.sub(r"\bفي سعر الشقة\b", "price", value)
    if finance._DOWN.search(value):
        value = re.sub(r"^(?:i|we) (?:can|could) put ", "", value)
        value = re.sub(r" for the (?:flat|apartment)$", "", value)
    value = re.sub(r"\b(?:i|we) can (?:cover|stretch to|do|manage|afford)\b", "i can pay", value)
    value = re.sub(r"\b(?:egyptian pounds|egyptian pound)\b", "egp", value)
    value = re.sub(r"\b(?:grand|آلاف)\b", "thousand", value)
    value = re.sub(r"^(?:we have|we've got|i've got) ", "i have ", value)
    value = re.sub(r"\bfor the apartment\b", "for the flat", value)
    value = re.sub(r"\b(?:i|we) can handle\b", "i can pay", value)
    value = re.sub(r"\b(?:budget|price) in egp\b", "budget", value)
    value = re.sub(r"\b(?:every third month|ربع السنوي)\b", "quarterly", value)
    return value.strip()


def _money_quote(fact: Fact, quote: str) -> bool:
    if fact.field == "cadence":
        return bool(finance._CADENCE[fact.value].search(quote))
    # The entire clause must already parse to this same amount and role.
    # Allow a quote to include some or all of the surrounding label.
    for pattern in (*finance._CADENCE.values(), finance._PRICE, finance._DOWN,
                    finance._INSTALLMENT, finance._LIMIT, finance._CONTEXT, finance._FIX):
        quote = re.sub(pattern, " ", quote)
    return finance.bare_amount(quote.strip(" ,،")) == fact.value


def disputed_fields(text: str, profile: dict) -> set[str]:
    """Recheck past model-readable limits without another provider request.

    A complete restatement still needs an explicit correction for each
    conflicting amount. This check can block a release, never add a fact.
    """
    conflicts = set()
    for raw in finance._SPLIT.split(text):
        clause = _normalize(raw)
        financial = finance.financial_facts(clause)
        if not financial:
            # The model may have located a limit inside a longer sentence.
            # Recover only a veto from the stored buyer text, never a new value.
            roles = _roles(clause) & _LABELS.keys()
            for name, pattern in finance._CADENCE.items():
                if pattern.search(clause):
                    if profile.get("cadence") not in (None, name):
                        conflicts.add("cadence")
                    clause = pattern.sub(" ", clause)
            amounts = {finance.bare_amount(m[0].strip()) for m in finance._MONEY.finditer(clause)}
            for role in roles:
                if profile.get(role) is not None and amounts - {profile[role]}:
                    conflicts.add(role)
        for candidate in financial + explicit.explicit_facts(clause):
            stored = profile.get(candidate.field)
            if stored is not None and stored != candidate.value:
                conflicts.add(candidate.field)
    return conflicts


def _evidence(fact: Fact, quote: str) -> bool:
    if fact.field in _MONEY:
        return _money_quote(fact, quote)
    if fact.field == "handover_by":
        return (explicit._deadline(quote) == fact.value or
                explicit._deadline("handover " + quote) == fact.value)
    if fact.field == "bedrooms":
        return bool(re.search(rf"\b{explicit._BED}\b", quote))
    if fact.field == "visit_preference":
        return bool(re.search(r"\b(?:saturday|السبت)\b", quote))
    return bool(re.search(rf"\b(?:{explicit._MARKERS[fact.field]})\b", quote))


def _locate(parts: list[str], fact: Fact) -> int | None:
    quote = fact.quote.strip().rstrip("?!؟.،,;")
    if not quote:
        return None
    pattern = re.compile(rf"(?<!\w){re.escape(quote)}(?!\w)")
    hits = [i for i, part in enumerate(parts) for _ in pattern.finditer(part)]
    return hits[0] if len(hits) == 1 else None


def _spans(raw: str, clause: str, group: list[Fact]) -> list[Fact]:
    """Use the model's spans when the sentence has no complete grammar match.

    Only consume independently recognized constraints, never a broad quote
    that might also contain a condition or an unsupported requirement.
    """
    if not group or re.search(finance._FIX, clause) or any(f.explicit_correction for f in group):
        return []
    if re.fullmatch(r"(?:i['’]ll |i will )?(?:pass on|skip) (?:the )?(?:tour|visit|viewing)", clause):
        return partial.validate_partial(raw, [f for f in group if f.field == "wants_visit"])[0]
    home = [f for f in group if f.field in {"district", "bedrooms"}]
    if not home:
        return []
    supported, review = partial.validate_partial(raw, home)
    if review:
        return []
    for fact in supported:
        pattern = explicit._BED if fact.field == "bedrooms" else explicit._DISTRICT
        clause = re.sub(rf"\b{pattern}\b", " ", clause, count=1)
    return [] if _HOME_CONTEXT.sub("", clause).strip() else supported


def _partition(raw: str, group: list[Fact]) -> list[Fact]:
    """Use quote positions as anchors when several constraints share a clause.

    Reachable offsets describe completely verified prefixes. A cut cannot split
    a quote. The payment pair must fit inside a single verified segment.
    """
    if (len(group) < 2 or len(raw.split()) > 40 or re.search(finance._FIX, raw.casefold())
            or any(f.explicit_correction for f in group)):
        return []
    spans = []
    for fact in group:
        quote = fact.quote.strip().rstrip("?!؟.،,;")
        hit = re.search(rf"(?<!\w){re.escape(quote)}(?!\w)", raw)
        if not hit:
            return []
        spans.append((hit.start(), hit.end(), fact))
    cuts = [0, *(m.end() for m in re.finditer(r"\s+", raw)
                 if not any(a < m.end() < b for a, b, _ in spans)), len(raw)]
    reached = {0}
    for end in cuts[1:]:
        for start in sorted(reached):
            selected = [f for a, b, f in spans if start <= a and b <= end]
            if not selected:
                continue
            chunk = _normalize(raw[start:end])
            parsed = finance.financial_facts(chunk)
            if not parsed and len([p for p in explicit._SPLIT.split(chunk) if p.strip()]) == 1:
                parsed = explicit.explicit_facts(chunk)
            if (parsed and {(f.field, f.value) for f in parsed} ==
                    {(f.field, f.value) for f in selected}):
                reached.add(end)
                break
    return group if len(raw) in reached else []


_INTRO = re.compile(
    r"(?:(?:i|we) (?:just moved back|just moved here|recently relocated|am interested|are interested)|"
    r"(?:i['’]m|we['’]re) (?:interested|moving|back in egypt)|"
    r"(?:here are|these are) (?:my|our) (?:requirements|details|numbers)|"
    r"(?:انا|أنا|احنا|إحنا) (?:لسه راجعين|لسه راجع|مهتمين|مهتم|مهتمة)|دي طلباتي)"
)
_FINANCIAL_CONTEXT = re.compile(
    r"\b(?:the|my|our|a|an|is|of|at|to|for|in|on|as|i|we|can|pay|put|have|spend|"
    r"afford|manage|cover|stretch to|set aside|allocated|available|maximum|purchase|"
    r"apartment|flat|unit|property|please|only|"
    r"أنا|انا|احنا|إحنا|هقدر|هحط|هدفع|معايا|عندي|أقدر|اقدر|أدفع|ادفع|في|لحد|"
    r"للشقة|الشقة|بتاعتي|بتاعي|عند|بس|بالكثير|بالكتير|المتاح)\b"
)


def _roles(clause: str) -> set[str]:
    fields = {k for k, p in explicit._MARKERS.items() if re.search(rf"\b(?:{p})\b", clause)}
    for field, pattern in (("price_max", finance._PRICE), ("down_max", finance._DOWN),
                           ("installment_max", finance._INSTALLMENT)):
        if pattern.search(clause):
            fields.add(field)
    if any(p.search(clause) for p in finance._CADENCE.values()):
        fields.update(partial._PAIR)
    if re.search(r"\b(?:saturday|السبت)\b", clause):
        fields.add("visit_preference")
    return fields


def _selected(clause: str, group: list[Fact]) -> list[Fact]:
    """Verify a model-selected value without requiring a grammar for surrounding prose."""
    if (clause.endswith(("?", "؟")) or re.search(rf"{_NEGATIVE}|{finance._FIX}", clause)
            or finance._UNCLEAR.search(clause)
            or any(f.explicit_correction for f in group)):
        return []
    roles = _roles(clause)
    fields = {f.field for f in group}
    if not fields or roles != fields:
        return []
    if fields <= {"district", "bedrooms"}:
        if explicit._BED_OPTIONS.search(clause):
            return []
        # Count the entire clause, even if the quote clipped another option.
        beds = list(re.finditer(rf"\b{explicit._BED}\b", clause))
        if len(beds) != int("bedrooms" in fields):
            return []
        remaining = re.sub(rf"\b(?:{explicit._BED}|{explicit._DISTRICT})\b", "", clause)
        if _HOME_CONTEXT.sub("", remaining).strip():
            return []
        for fact in group:
            quote = _normalize(fact.quote)
            if fact.field == "district":
                if not re.search(rf"\b{explicit._DISTRICT}\b", quote):
                    return []
            elif beds[0][0] not in quote or not any(
                f.field == "bedrooms" and f.value == fact.value
                for f in explicit.explicit_facts(beds[0][0])
            ):
                return []
        return group
    if fields not in ({"price_max"}, {"down_max"}, partial._PAIR):
        return []
    # A single role and one entire amount must agree with the selected quote.
    # Never drop numeric material while removing the prose.
    if not all(_money_quote(f, _normalize(f.quote)) for f in group):
        return []
    options = [k for k, p in finance._CADENCE.items() for _ in p.finditer(clause)]
    if options != [f.value for f in group if f.field == "cadence"]:
        return []
    amount = next(f for f in group if f.field != "cadence")
    remainder = finance._CADENCE[options[0]].sub("", clause) if options else clause
    tokens = list(re.finditer(r"(?<![\w.,])" + finance._MONEY.pattern + r"(?![\w.,])", remainder))
    if len(tokens) != 1 or finance.bare_amount(tokens[0][0].strip()) != amount.value:
        return []
    context = remainder[:tokens[0].start()] + " " + remainder[tokens[0].end():]
    for pattern in (finance._PRICE, finance._DOWN, finance._INSTALLMENT,
                    finance._LIMIT, _FINANCIAL_CONTEXT):
        context = pattern.sub(" ", context)
    return [] if context.strip() else group


def _review_peers(raw: str, group: list[Fact]) -> list[Fact]:
    """Recover quoted fields for the reviewer. Never release a turn here."""
    if re.search(
        r"\b(?:my (?:cousin|friend|relative|neighbor|colleague)|live in|living in|"
        r"currently|already|works? in|previous|old|salary|income|ساكن|شغلي|مرتبي|صاحبي|قريبي)\b",
        raw, re.I,
    ) or raw.endswith(("?", "؟")) or finance._UNCLEAR.search(raw):
        return []
    peers = [f for f in group if not f.explicit_correction]
    return partial.validate_partial(raw, peers)[0]


def ground(text: str, proposals: list[Fact], *, assessed: bool = False) -> tuple[list[Fact], bool]:
    """Return only independently supported proposals, retaining their verbatim quotes."""
    if not proposals or _UNSAFE.search(text) or phone_like(text) or uncertain_limit(text):
        return [], True
    parts = [part.strip() for part in finance._SPLIT.split(text) if part.strip()]
    locations = {f: _locate(parts, f) for f in proposals if f.quote in text}
    counts = Counter(f.field for f in proposals)
    seen = Counter()
    accepted = set()
    review = False
    blocked = set()
    if _CURRENCY.search(text.casefold()):
        blocked.update(_MONEY)
    for i, raw in enumerate(parts):
        clause = _normalize(raw)
        if _FILLER.fullmatch(raw.casefold()) or _MEDIA.fullmatch(raw.casefold()):
            continue
        # A topical introduction has no value of its own.
        if re.fullmatch(r"as for (?:the |my )?budget", raw.casefold()):
            continue
        group = [f for f in proposals if locations.get(f) == i and counts[f.field] == 1]
        parsed = finance._parse(clause) if not finance._UNCLEAR.search(clause) else []
        if not parsed and len([p for p in explicit._SPLIT.split(clause) if p.strip()]) == 1:
            parsed = explicit.explicit_facts(clause) or _spans(raw, clause, group)
        if not parsed and not finance._UNCLEAR.search(clause):
            parsed = _partition(raw, group)
        if assessed and not parsed:
            parsed = _selected(clause, group)
        expected = {f.field: f for f in parsed}
        if clause.endswith(("?", "؟")) and "wants_visit" not in expected:
            expected.clear()
        if re.search(explicit.LOCATION_DETAIL, clause):
            review = True

        # Count competing mentions even when no proposal quotes the second one.
        mentions = {key for key, marker in explicit._MARKERS.items()
                    if re.search(rf"\b(?:{marker})\b", clause)}
        seen.update(mentions | expected.keys())
        if not expected:
            if assessed and not group and _INTRO.fullmatch(clause):
                continue
            if re.search(finance._FIX, clause) or re.fullmatch(_NEGATIVE, clause):
                return [], True
            peers = _review_peers(raw, group) if assessed and group else []
            accepted.update(peers)
            peer_money = {f.field for f in peers} & _MONEY
            if peer_money:
                seen.update(peer_money)
                review = True
                continue
            if (finance.bare_amount(clause) is not None
                    or re.search(r"\b(?:afford|between|unless|بين|إلا)\b", clause)
                    or any(p.search(clause) for p in (finance._PRICE, finance._DOWN, finance._INSTALLMENT,
                                                      finance._UNRESOLVED, *finance._CADENCE.values()))):
                # A single named limit can be ambiguous without invalidating
                # the buyer's independently stated limits in other clauses.
                roles = _roles(clause) & _MONEY
                isolated = (assessed and roles in ({"price_max"}, {"down_max"}, partial._PAIR)
                            and len(list(finance._MONEY.finditer(clause))) == 1
                            and not re.search(r"\b(?:if|unless|between|لو|بين|إلا)\b", clause))
                blocked.update(roles if isolated else _MONEY)
            review = True
            continue
        verified = set()
        for fact in group:
            reference = expected.get(fact.field)
            if not reference or (reference.value, reference.explicit_correction) != (
                fact.value, fact.explicit_correction
            ):
                continue
            quote = _normalize(fact.quote.rstrip("?!؟.،,;"))
            if quote == clause or _evidence(fact, quote):
                verified.add(fact)
        fields = {f.field for f in verified}
        if fields != expected.keys():
            review = True
        if partial._PAIR & fields and not partial._PAIR <= fields:
            blocked.update(partial._PAIR)
        accepted.update(verified)
    blocked.update(key for key, count in seen.items() if count > 1)
    if blocked & partial._PAIR:
        blocked.update(partial._PAIR)
    result = [f for f in proposals if f in accepted and f.field not in blocked]
    return result, review or len(result) != len(proposals)
