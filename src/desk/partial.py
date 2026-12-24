"""Field-level evidence checks for the partial hybrid extractor."""

import calendar
import re
from collections import Counter
from datetime import date

import httpx

from desk import extract, hybrid
from desk.fields import (
    Fact, _BREAK, _CADENCE, _LABELS, _VISIT, _supported,
)


# Only split on conjunctions that introduce a separate constraint. Keep Arabic
# compound amounts and English fractions intact.
_SPLIT = re.compile(
    _BREAK.pattern.replace("and\\s+", r"and\s+(?!a half)") +
    r"|\s+/\s+|\s+و(?=ميزاني|السعر|سعر|التسليم|الاستلام|عايز|ممكن|\d(?!\d*\s+[أا]لف\b))"
    r"|\s+(?:with|including|incl|after|شامل|منهم)\s+(?=[^.،,;]*(?:down|deposit|upfront|مقدم|on signing))",
    re.I,
)
_PAIR = {"installment_max", "cadence"}
_MARKERS = {
    **_LABELS, "cadence": "|".join(_CADENCE.values()),
    "bedrooms": r"\b(?:bedrooms?|beds?|غرف|غرفتين)\b",
    "district": r"\b(?:التجمع|settlement|district|منطقة)\b",
    "handover_by": r"\b(?:handover|delivery|استلام|الاستلام|قبل|before|\d{4}-\d\d-\d\d)\b",
    "wants_visit": _VISIT, "visit_preference": r"\b(?:saturday|السبت)\b",
}
_ALIASES = [
    (r"sleeping rooms", "bedrooms"),
    (r"تسليم|التسليم|[أا]ستلم|نستلم|keys|possession|handoff", "handover"),
    (r"قبل سنة", "قبل"),
    (r"no later than|مايفوتش|بحد أقصى", "by"),
    (r"ربع السنوي|ربع سنوية|every third month", "quarterly"),
    (r"every three months", "quarterly"),
    (r"مليون ونص", "1.5m"),
    (r"مليون وربع", "1.25m"),
    (r"مليونين", "2m"),
    (r"mil", "million"),
    (r"egyptian pounds", "egp"),
    (r"or less", "max"),
    (r"no time for a", "no"),
    (r"grand|آلاف", "thousand"),
    (r"on signing|first payment|الدفعة الأولى|أول دفعة|كمقدم|للمقدم", "down"),
    (r"سعر|سعرها|إجمالي", "price"),
    (r"مفيش|بلاش|من غير|(?:skip|pass on)(?: the)?|hold off on|not ready for", "no"),
    (r"walkthrough|tours|viewings|site visits?|[أا]تفرج(?: على الشقة)?|نشوفها|أشوفها", "visit"),
    (r"let's|عايزين|رتبلي|احجزلي|نفسي|هاجي|هعدي", "want"),
    (r"أنزل|نيجي|جاي|هنزل|ألحق|أجي|آجي", ""),
]
_REWRITE = [(re.compile(rf"\b(?:{pattern})\b"), word) for pattern, word in _ALIASES]
_MONTHS = {name.lower(): i for names in (calendar.month_name, calendar.month_abbr,
          " يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split(" "))
           for i, name in enumerate(names) if i}
_MONTH = "|".join(_MONTHS)
_DATE = re.compile(
    rf"\b(?:(?P<day>\d{{1,2}})\s+(?P<month>{_MONTH})|"
    rf"(?P<month_first>{_MONTH})\s+(?P<ordinal>\d{{1,2}})(?:st|nd|rd|th)?|"
    rf"(?:end of|آخر|نهاية|year end)(?:\s+(?P<end>{_MONTH}))?)\s+(?P<year>\d{{4}})\b"
)


def _date(match: re.Match) -> str:
    year = int(match["year"])
    month = _MONTHS.get(match["month"] or match["month_first"] or match["end"], 12)
    day = int(match["day"] or match["ordinal"] or calendar.monthrange(year, month)[1])
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return match[0]


def _compound_amount(match: re.Match) -> str:
    millions = int(match[1] or "1")
    thousands = int({"مية": "100", "ميتين": "200"}.get(match[2], match[2]))
    return str(millions * 1_000_000 + thousands * 1000)


def _canonical(raw: str) -> str:
    text = hybrid.canonical(raw)
    text = re.sub(r"^can we view\b", "can we visit", text)
    text = re.sub(r"\b(\d+)br\b", r"\1 bedrooms", text)
    text = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b",
                  lambda m: f"{m[3]}-{m[2]}-{m[1]}" if int(m[1]) > 12 else m[0], text)
    text = _DATE.sub(_date, text)
    text = re.sub(r"\b(\d{1,3}) مليون ونص\b", r"\1.5m", text)
    text = re.sub(r"\b(\d{1,3}) مليون وربع\b", r"\1.25m", text)
    text = re.sub(r"\b(?:([0-9]{1,3}) )?(?:مليون|ملايين) و([0-9]{1,3}|مية|ميتين) [أا]لف\b",
                  _compound_amount, text)
    for pattern, word in _REWRITE:
        text = pattern.sub(word, text)
    text = re.sub(r"\b(?:need|can take|لازم|عايز)\s+(?=handover|delivery)", "", text)
    return " ".join(text.split())


def _money(text: str) -> str:
    text = re.sub(r"^(?:only |my |i can (?:cover|stretch to) )", "", text)
    text = re.sub(r"\b(?:tops out at|cheques?|payments?|limit|cap|ceiling|tops|works|cash|"
                  r"مناسب|أقصاه|سقف|في القسط|بحد|نهائي|الإجمالي|عندي|أقدر أدفع)\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _supported_here(fact: Fact, clause: str, quote: str) -> bool:
    hybrid.check_clauses([clause])
    if re.search(r"\b(?:used to|previously|in the past|away from|moving from|"
                 r"كنت|كنا|زمان|نقلت من|سايب|سايبة)\b", clause):
        return False
    if fact.field == "bedrooms" and re.search(
        r"\b(?:more than|less than|fewer than|over|under|at least|at most|minimum|maximum|"
        r"[أا]كتر من|[أا]كثر من|[أا]قل من|على الأقل)\b|[<>+]", clause
    ):
        return False
    if fact.field == "wants_visit":
        # An arbitrary object of "visit" may be unrelated to the apartment.
        intent = re.search(_VISIT, clause)
        if fact.value and intent and not re.fullmatch(
            r"(?:(?:please|actually|correction) )?"
            r"(?:(?:can i|could i|may i|can we|could we|i want|we want|want|"
            r"i(?:['’]d| would) like|we(?:['’]d| would) like|i am interested in|"
            r"عايز|عاوز|عايزة|عاوزه|حابب|ممكن|ينفع) )?"
            r"(?:to )?(?:(?:book|schedule|arrange|request|have|please|أحجز|احجز) )?(?:an? )?",
            clause[:intent.start()]
        ):
            return False
        if intent and not re.fullmatch(
            r"(?:(?:the |this |a )?(?:apartment|property|unit|flat|model apartment)|الشقة|الوحدة)?"
            r"(?:\s*(?:this week|next week|(?:on |this )?saturday|السبت|please|yet|now|today|tomorrow|بكرة|النهاردة))?",
            clause[intent.end():].strip()
        ):
            return False
    if fact.field == "handover_by" and re.search(r"\b(?:before|قبل)\b", clause):
        if not re.fullmatch(
            r"(?:(?:actually|correction) )?(?:(?:the )?(?:handover|استلام|الاستلام) )?"
            r"(?:before|قبل) \d{4}", clause
        ):
            return False
        if re.fullmatch(r"\d{4}", quote) and clause.endswith(" " + quote):
            quote = clause
    if fact.field in {"district", "wants_visit"} and re.search(
        r"\b(?:if|unless|but|friend|relative|office|do you|zayed|heliopolis|لو|لكن|صاحبي|زايد)\b",
        clause
    ):
        return False
    if fact.field in _LABELS:
        clause, quote = _money(clause), _money(quote)
    if fact.field == "cadence" and quote == "quarter" and "quarter" in clause:
        if re.search(r"\b(?:quarterly|per quarter)\b", clause):
            quote = "quarterly"
    return _supported(fact, clause, quote)


def validate_partial(text: str, facts: list[Fact]) -> tuple[list[Fact], bool]:
    """Validate each proposal separately. Never infer a missing proposal."""
    if hybrid._UNSAFE.search(text):
        return [], True
    raw = [part.strip() for part in _SPLIT.split(text) if part.strip()]
    clauses = [_canonical(part) for part in raw]
    markers = [{key for key, pattern in _MARKERS.items() if re.search(pattern, clause)}
               for clause in clauses]
    repeated = Counter(field for fields in markers for field in fields)
    proposed = Counter(f.field for f in facts)
    accepted = {}
    for fact in facts:
        field = fact.field
        if repeated[field] > 1 or proposed[field] > 1 or fact.quote not in text:
            continue
        quote = fact.quote.strip().rstrip("?!؟.،,;")
        evidence = re.compile(rf"(?<!\w){re.escape(quote)}(?!\w)")
        hits = [i for i, part in enumerate(raw) if evidence.search(part)]
        if not quote or len(hits) != 1:
            continue
        index = hits[0]
        try:
            if _supported_here(fact, clauses[index], _canonical(quote)):
                accepted[field] = (index, fact)
        except ValueError:
            continue

    # When both components are mentioned, require two independently supported
    # facts from the same clause. A frequency alone can prompt for an amount.
    payment = _PAIR & (proposed.keys() | repeated.keys())
    if "cadence" in payment and any(
        "cadence" in fields and re.search(r"\d|مليون|ألف|الف", re.sub(_MARKERS["cadence"], "", clause))
        for fields, clause in zip(markers, clauses)
    ):
        payment.add("installment_max")
    if payment == _PAIR and (not _PAIR <= accepted.keys() or
                             accepted["cadence"][0] != accepted["installment_max"][0]):
        for key in _PAIR:
            accepted.pop(key, None)

    review = not accepted or len(accepted) != len(facts)
    for i, clause in enumerate(clauses):
        fields = {field for field, (index, _) in accepted.items() if index == i}
        if markers[i] - fields or (not fields and clause not in {
            "", "hi", "hello", "please", "thanks", "شكرا", "السلام عليكم",
            "to clarify", "let me clarify", "let me spell it out", "here's everything",
            "أوضح تاني", "توضيح", "معلش أصحح كلامي"
        }):
            review = True
        try:
            hybrid.check_numbers(clause, fields)
        except ValueError:
            review = True
    return [fact for _, fact in accepted.values()], review


def extract_partial(text: str, history: list[dict], usage: dict | None = None, *,
                    model_led: bool = False) -> tuple[list[Fact], bool]:
    """Use the hybrid fast path, otherwise check provider facts independently."""
    if usage is not None:
        usage["total_tokens"] = 0
    try:
        prior = [turn["text"] for turn in history]
        if not all(isinstance(item, str) for item in [*prior, text]):
            return [], True
        forced_review = False
        try:
            local = hybrid.local_facts(text, prior)
        except extract.ReviewRequired:
            return [], True
        except ValueError:
            # A conflicting clause may still have independent, safe peers.
            parts = [part for part in _SPLIT.split(text) if part.strip()]
            if not model_led and len(parts) < 2:
                return [], True
            groups = [_safe_local(part) for part in parts]
            if not model_led and None not in groups:
                return validate_partial(text, [f for group in groups for f in group])[0], True
            # The strict rules may not recognize a synonym. Only release that
            # hold if the entire normalized message passes the same safety checks.
            try:
                hybrid.check_clauses([_canonical(part) for part in parts])
            except ValueError:
                # Phase 14 verifies the whole original message independently.
                # A failed rule match alone cannot veto supported model spans.
                forced_review = not model_led
            local = None
        if local is not None:
            return validate_partial(text, local)
        if usage is not None:
            usage.pop("total_tokens")
            usage["provider_requested"] = True
        proposal = extract._live(text, prior, usage)
        original = proposal
        proposal = extract.facts_only(original)
        assessed = proposal is not original
        if model_led and assessed:
            forced_review = original["unresolved"]
            if usage is not None:
                usage["assessed"] = True
        if not isinstance(proposal, dict) or proposal.keys() != {"facts"} or not isinstance(proposal["facts"], list):
            return [], True
        facts = []
        for item in proposal["facts"]:
            try:
                facts.append(Fact.model_validate(item))
            except ValueError:
                continue
        if model_led:
            from desk.grounding import ground

            accepted, review = ground(text, facts, assessed=assessed)
            if usage is not None:
                usage["grounded"] = bool(accepted and not review and not forced_review
                                         and len(facts) == len(proposal["facts"]))
        else:
            accepted, review = validate_partial(text, facts)
        return accepted, forced_review or review or len(facts) != len(proposal["facts"])
    except httpx.TimeoutException:
        raise extract.ModelTimeout("Model request timed out") from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise extract.ReviewRequired("Model request failed") from None
    except (OSError, KeyError, TypeError, ValueError, RecursionError, OverflowError):
        raise extract.ReviewRequired("Invalid or unsupported extraction") from None


def _safe_local(part: str) -> list[Fact] | None:
    try:
        return hybrid.local_facts(part, [])
    except (ValueError, extract.ReviewRequired):
        return []
