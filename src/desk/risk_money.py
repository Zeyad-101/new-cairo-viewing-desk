"""Check financial proposals against the buyer's original wording."""

import re
from collections import Counter

from desk import finance
from desk.answers import phone_like
from desk.fields import Fact, _DIGITS, _LABELS, _NEGATIVE


_FINANCIAL = {*_LABELS, "cadence"}
_PAIR = {"installment_max", "cadence"}
_NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_WORDS = dict(finance._NUMBERS, سبعة=7, تمانية=8, تسعة=9, حداشر=11, اتناشر=12)
_THOUSANDS = "|".join(finance._THOUSANDS)
_AMOUNT = re.compile(
    rf"(?<![\w.,])(?:(?:{_NUMBER}\s*|(?:{'|'.join(_WORDS)})\s+)(?:million|m|مليون)|"
    rf"مليونين|مليون|(?:{_NUMBER}|{_THOUSANDS})\s*(?:thousand|grand|k|ألف|الف)|"
    rf"\d{{1,3}}(?:,\d{{3}})+|\d{{4,}})"
    rf"(?: و(?:نص|ربع|(?:\d{{1,3}}|{_THOUSANDS}) [أا]لف))?(?!\w)"
)
_SPLIT = re.compile(
    r"(?<!correction)(?<!تصحيح)(?<!actually)(?<!تعديل)(?:[،؛;!\n]|[.,](?!\d))|"
    r"(?<=[?؟])|\s+(?:and|then|including|شامل|منهم|مع|وبعدها|وبعد كده|والباقي)\s+|"
    r"\s+with\s+(?=\d)|"
    r"\s+و(?=مليون|ميزاني|المقدم|الميزاني|آخري|السعر|معايا|هحط|مقدم|القسط|قسط|"
    r"حدي|أقدر|أدفع|ممكن|هنقدر|نقدر|تمن|سعر|أستلم|استلم|نستلم|التسليم|الاستلام)|"
    r"(?<!مليون)\s+و(?=\d)|"
    r"\s+و(?=\d+\s*[أا]لف\s+(?:كل|شهري|ربع سنوي|في الشهر|monthly|quarterly))"
)
_PRICE = re.compile(
    r"\b(?:حدي|سقفنا|سقفي|آخرنا|اخرنا|تمن الشقة|ثمن الشقة|للسعر|سعرها|سقف الميزانية|"
    r"(?:can|could) spend|spending power|cost|purchase cap)\b"
)
_DOWN = re.compile(r"\b(?:at signing|initial payment|مقدمنا|المقدمات|أول دفعة|اول دفعة)\b")
_CAP = re.compile(
    r"\b(?:up to|stretch to|no more than|no higher than|not more than|can['’]t exceed|cannot exceed|"
    r"مش (?:عايز[ةه]? )?[هأا]عدي|مايزيدش عن)\b"
)
_DANGER = re.compile(
    r"[$€£¥%٪]|(?:\d|\b)(?:usd|eur|gbp|aed|sar|cad|aud|kwd|qar|dollars?|euros?|"
    r"دولار|يورو|ريال|دينار|درهم)\b|\b(?:subject to|depends on|forget that|scratch that|"
    r"depending on|not anymore|never mind|and a half|ونصف|بشرط|علي حسب|على حسب|مش متأكد|غيرت رأيي)\b"
)
_UNSAFE = re.compile(
    r"\b(?:my|our) \w+(?:['’]s| (?:has|have|can|could|wants|pays|earns))\b|"
    r"\b(?:alimony|tuition|taxes|debt|pension|insurance|expenses?|support payments|نفقة|مصاريف)\b|"
    r"\b(?:too much|too (?:expensive|high)|out of reach|beyond|unaffordable|impossible|"
    r"غالي|كتير عليا|فوق طاقتي|مستحيل)\b|"
    rf"{_NEGATIVE}|\b(?:salary|income|rent|rental|wage|loan|mortgage|fees?|commission|"
    r"previous|old|used to|previously|was|were|their|his|her|friend|relative|cousin|"
    r"brother|sister|colleague|listed|asking|advertised|exceeds?|above|over|double|twice|"
    r"more than|at least|minimum|extra|plus|half|billion|approximately|seller|earns?|"
    r"costs|per square|per sqm|to \d+|للمتر|في المتر|"
    r"مرتب[يى]?|راتب[يى]?|دخل[يى]?|إيجار|ايجار|قرض|صاحبي|قريبي|أخويا|اخويا|"
    r"كنت|كان|زمان|أكتر|أعلى|على الأقل|مليار|زيادة|ناقص)\b|[<>+]|[-–−]\s*\d"
)
_DETACHED = re.compile(
    r"^(?:maybe|perhaps|possibly|or|if|unless|يمكن|مش متأكد|أو|او)\b|^\d{1,3}$"
)
_YEAR = re.compile(r"\b20\d\d\b")
_CADENCE = {**finance._CADENCE, "quarterly": re.compile(
    finance._CADENCE["quarterly"].pattern + r"|\b(?:every third month|ربع سنويا|ربع سنويًا)\b"
)}


def _value(token: str) -> int | None:
    first, _, rest = token.partition(" ")
    if first in _WORDS:
        token = f"{_WORDS[first]} {rest}"
    return finance.bare_amount(token.replace("grand", "thousand"))


def _roles(clause: str, frequencies: list[str]) -> set[str]:
    roles = set()
    without_deposit = finance._DOWN.sub(" ", _DOWN.sub(" ", clause))
    if without_deposit != clause:
        roles.add("down_max")
    if frequencies or finance._INSTALLMENT.search(without_deposit):
        roles.update(_PAIR)
    if finance._PRICE.search(clause) or _PRICE.search(clause):
        roles.add("price_max")
    if not roles and finance._LIMIT.search(clause):
        roles.add("price_max")
    return roles


def _evidence(fact: Fact, raw: str, token: str, frequencies: list[str]) -> bool:
    quote = fact.quote.strip().rstrip(".,،;؛!")
    if not quote or raw.count(quote) != 1:
        return False
    quote = quote.translate(_DIGITS).casefold()
    if fact.field == "cadence":
        if frequencies != [fact.value]:
            return False
        cadence = _CADENCE[fact.value]
        if cadence.search(quote):
            return True
        # A shorter quote may point inside a complete frequency expression.
        # The entire clause still needs exactly one matching frequency.
        hit = cadence.search(raw.translate(_DIGITS).lower())
        return bool(hit and re.fullmatch(
            r"quarter|month|(?:three|3) months|(?:تلات|ثلاث|ثلاثة|3) شهور|شهر", quote
        ) and re.search(rf"\b{re.escape(quote)}\b", hit[0]))
    return _AMOUNT.findall(quote) == [token] and _value(token) == fact.value


def verify_money(text: str, facts: list[Fact]) -> tuple[list[Fact], bool]:
    """Keep only exact quoted limits. Require frequency and payment as a pair."""
    money = [f for f in facts if f.field in _FINANCIAL]
    normalized = text.translate(_DIGITS).lower()
    if (money or _AMOUNT.search(normalized)) and (_DANGER.search(normalized) or phone_like(normalized)):
        return [], True
    counts = Counter(f.field for f in money)
    quotes = Counter(f.quote.strip() for f in money if f.field != "cadence")
    mentions = Counter()
    accepted = set()
    issue = False
    for start, end in _clauses(normalized):
        raw = text[start:end]
        clause = _CAP.sub("max", normalized[start:end].strip().removeprefix("لو سمحت "))
        frequencies = [key for key, pattern in _CADENCE.items() for _ in pattern.finditer(clause)]
        roles = _roles(clause, frequencies)
        amounts = [a for a in _AMOUNT.findall(clause) if not _YEAR.fullmatch(a)]
        if not amounts and not frequencies and not finance._UNRESOLVED.search(clause):
            if money and _DETACHED.search(clause):
                return [], True
            if (re.search(r"\b(?:budget|price|total|ميزانيتي|السعر)\b", clause)
                    or finance._DOWN.search(clause) or finance._INSTALLMENT.search(clause)):
                issue = True
            continue
        if not roles:
            return [], True
        mentions.update(roles)
        if (len(amounts) != 1 or roles not in ({"price_max"}, {"down_max"}, _PAIR)
                or re.search(r"\d+\.\d+", _AMOUNT.sub(" ", clause))
                or clause.endswith(("?", "؟")) or _UNSAFE.search(clause)
                or finance._UNCLEAR.search(clause) or len(frequencies) != int(roles == _PAIR)):
            issue = True
            continue
        corrected = bool(re.match(finance._FIX, clause))
        supported = [f for f in money if f.field in roles and counts[f.field] == 1 and f.quote in text
                     and (f.field == "cadence" or quotes[f.quote.strip()] == 1)
                     and f.explicit_correction == corrected and _evidence(f, raw, amounts[0], frequencies)]
        if len(supported) == len(roles):
            accepted.update(supported)
        else:
            issue = True
    result = [f for f in money if f in accepted and mentions[f.field] == 1]
    return result, issue or len(result) != len(money)


def _clauses(text: str):
    """Keep offsets for case-sensitive evidence in the unnormalized original."""
    start = 0
    for separator in _SPLIT.finditer(text):
        yield start, separator.start()
        start = separator.end()
    yield start, len(text)
