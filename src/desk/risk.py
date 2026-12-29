"""Model-first proposals, checked separately for financial and housing risk."""

import re

import httpx

from desk import extract
from desk.answers import phone_like
from desk.explicit import LOCATION_DETAIL
from desk.fields import Fact
from desk.grounding import uncertain_limit
from desk.hybrid import _UNSAFE
from desk.risk_home import verify_home
from desk.risk_money import verify_money


# These terms change the matching decision, but cannot be represented by our
# inventory. An omitted dealbreaker must still veto automatic qualification.
_UNSUPPORTED = re.compile(
    rf"{LOCATION_DETAIL}|\b(?:"
    r"if|unless|subject to|conditional|depends on|only when|provided that|assuming|"
    r"cash only|only cash|changed (?:my|our) mind|forget (?:it|that)|"
    r"(?:scratch|cancel|withdraw|retract|disregard) (?:it|that|the|my|our)|"
    r"too (?:small|big|far|large|late|early)|not (?:suitable|enough)|"
    r"صغير[هة]? (?:جدا|علينا)|مش كفاية|الغي المعاينة|"
    r"square (?:metres?|meters?|feet)|sqm|bathrooms?|wheelchair|accessible|accessibility|"
    r"غيرت رأيي|متر|حمام(?:ات|ين)?|كاش بس|كرسي متحرك|"
    r"either|instead|otherwise|maybe|perhaps|possibly|might|not sure|or|"
    r"mandatory|dealbreaker|non[- ]negotiable|must have|require|guarantee|"
    r"loan|mortgage|salary|income|approval|contract|rent(?:al)?|lease|"
    r"garage|garden|parking|balcony|terrace|floor|pool|lift|elevator|furnished|"
    r"installment years|maintenance|fees?|second apartment|villa|duplex|"
    r"zayed|rehab|madinaty|october city|heliopolis|nasr city|"
    r"شرط|بشرط|لو(?! سمحت| متاح)|إلا|الا|يمكن|محتمل|احتمال|مش متأكد|او|أو|"
    r"جراج|جراجات|حديقة|جنينة|بلكونة|تراس|أسانسير|الدور|ارضي|أرضي|"
    r"موافقة|قرض|مرتبي|تمويل|صيانة|ضمان|ايجار|إيجار|فيلا|دوبلكس|"
    r"زايد|الرحاب|مدينتي|مدينة نصر)\b", re.I
)
_CORRECT = re.compile(
    r"\b(?:correction|correcting|actually|make that|i mean|change (?:the|my)|"
    r"تصحيح|تعديل|قصدي|اقصد|أقصد|خليها|خليه|بدل)\b", re.I
)


def blocked(text: str) -> bool:
    return bool(_UNSUPPORTED.search(text) or _UNSAFE.search(text) or phone_like(text)
                or uncertain_limit(text))


def verify(text: str, facts: list[Fact]) -> tuple[list[Fact], bool]:
    """Recheck verbatim evidence before saving any value to the profile."""
    if not facts or _UNSAFE.search(text) or phone_like(text):
        return [], True
    money, financial_risk = verify_money(text, facts)
    home, housing_risk = verify_home(text, facts)
    supported = set(money + home)
    # The financial verifier already scopes corrections to the beginning
    # of the same clause. A price quote can therefore be just the amount.
    accepted = [f for f in facts if f in supported and f.quote in text
                and (not f.explicit_correction or f in money or _CORRECT.search(f.quote))]
    review = (blocked(text) or financial_risk or housing_risk or len(accepted) != len(facts))
    return accepted, review


def propose(text: str, history: list[dict], usage: dict, *, reasoning=False,
            step=None, allow_question=False, semantic=False, adaptive=False,
            selective=False, fieldwise=False) -> tuple[list[Fact], bool]:
    if adaptive:
        from desk.adaptive import assess

        return assess(text, history, usage, step=step, allow_question=allow_question)
    prior = [turn["text"] for turn in history]
    if any(_UNSAFE.search(t) or phone_like(t) for t in [*prior, text]):
        usage["total_tokens"] = 0
        return [], True
    if selective and not step:
        from desk.selective import local

        if exact := local(text):
            usage["total_tokens"] = 0
            return exact, False
        if prior and fieldwise:
            from desk.egyptian import standalone

            if reply := standalone(text):
                usage["total_tokens"] = 0
                return reply, False
    usage["provider_requested"] = True
    try:
        if semantic:
            from desk.semantic import interpret

            response = extract._live(text, prior, usage, semantic=True)
            return interpret(text, prior, response, usage, step, allow_question)
        response = extract._live(text, prior, usage)
        if (not isinstance(response, dict) or response.keys() != {"facts", "unresolved"}
                or type(response["unresolved"]) is not bool or not isinstance(response["facts"], list)
                or len(response["facts"]) > 9):
            return [], True
        facts = []
        incomplete = response["unresolved"]
        for item in response["facts"]:
            try:
                facts.append(Fact.model_validate(item))
            except ValueError:
                incomplete = True
        if fieldwise and not step and not incomplete and "قبل" in text:
            from desk.egyptian import exclusive_year
            from desk.ready_evidence import clauses

            facts = exclusive_year(list(clauses(text)), facts)
        if reasoning:
            from desk.reasoning import joint, question, verify as check
            if selective:
                from desk.selective import find_issue, verify as check

            if step and len(facts) == len(response["facts"]):
                combined = joint(text, step.issue, facts)
                if combined:
                    usage["grounded"] = True
                    usage["joint"] = True
                    return combined, False
            elif allow_question and len(facts) == len(response["facts"]):
                if selective:
                    from desk.recovery import Step

                    issue = find_issue(text, facts)
                    if fieldwise and not issue:
                        from desk.followup import question as followup

                        issue = followup(text, facts)
                    prompt = Step(issue, True, issue.peers) if issue else None
                else:
                    prompt = question(text, facts)
                if prompt:
                    usage["step"] = prompt
                    usage["grounded"] = True
                    return prompt.issue.peers, False
        else:
            check = verify
        accepted, review = check(text, facts)
        if fieldwise and not step and review and facts and not incomplete:
            # Retry a whole-turn rejection only with complete clause coverage.
            # Never overrule provider uncertainty or a malformed proposal.
            from desk.fieldwise import assess

            _, review = assess(text, facts, strict=True, model_complete=True)
        usage["grounded"] = not (review or incomplete)
        if fieldwise and not step:
            # The transaction needs every proposal to detect disputed fields.
            return facts, review or incomplete
        return accepted, review or incomplete
    except httpx.TimeoutException:
        raise extract.ModelTimeout("Model request timed out") from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise extract.ReviewRequired("Model request failed") from None
    except (OSError, KeyError, TypeError, ValueError, RecursionError, OverflowError):
        raise extract.ReviewRequired("Invalid or unsupported extraction") from None
