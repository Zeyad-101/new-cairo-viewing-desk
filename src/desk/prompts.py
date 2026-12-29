"""Ask one targeted question about an unresolved buyer requirement."""

from desk.clarification import Issue
from desk.dialogue import clarification
from desk.store import emit_once


_ARABIC = str.maketrans("0123456789,", "٠١٢٣٤٥٦٧٨٩٬")


def question_field(issue: Issue) -> str | None:
    """Use the existing payment field. Leave an unlabeled amount unassigned."""
    if issue.field == "amount_role":
        return None
    if issue.field == "cadence":
        return "installment_max"
    return issue.field


def question(issue: Issue, language: str) -> str:
    """Interpolate only validated quantities, never the buyer's raw fragment."""
    index = {"en": 0, "ar": 1, "mixed": 2}[language]
    if issue.field == "bedrooms" and len(issue.choices) == 2:
        a, b = issue.choices
        return (
            f"Should I look for {a:d} or {b:d} bedrooms?",
            f"أدور لك على شقة فيها كام غرفة نوم، {a:d} ولا {b:d}؟".translate(_ARABIC),
            f"أدور لك على {a:d} ولا {b:d} bedrooms؟",
        )[index]
    if issue.field in {"price_max", "down_max"} and len(issue.choices) == 2:
        a, b = (f"{n:,d}" for n in issue.choices)
        total = issue.field == "price_max"
        en = "total budget" if total else "down payment"
        ar = "إجمالي السعر" if total else "المقدم"
        return (
            f"Which limit should I use for your {en}, EGP {a} or EGP {b}?",
            f"أحدد أقصى مبلغ لـ{ar} بكام، {a} ولا {b} جنيه؟".translate(_ARABIC),
            f"أحدد أقصى مبلغ للـ {en} بكام، {a} ولا {b} جنيه؟",
        )[index]
    if issue.field == "installment_max" and len(issue.choices) == 2:
        a, b = (f"{n:,d}" for n in issue.choices)
        return (
            f"Which installment limit should I use, EGP {a} or EGP {b}? Is that monthly or quarterly?",
            f"أقصى قسط تقدر تدفعه {a} ولا {b} جنيه؟ والمبلغ ده شهري ولا كل ٣ شهور؟".translate(_ARABIC),
            f"أقصى قسط عندك {a} ولا {b} جنيه؟ والمبلغ ده monthly ولا quarterly؟",
        )[index]
    if issue.field in {"amount_role", "installment_max"} and len(issue.choices) == 1:
        amount = f"{issue.choices[0]:,d}"
        arabic = amount.translate(_ARABIC)
        if issue.field == "amount_role":
            return (
                f"Is EGP {amount} your total budget, down payment or installment? "
                "Please repeat the amount with its purpose and include the frequency for installments.",
                f"الـ {arabic} جنيه دول إجمالي الميزانية ولا المقدم ولا القسط؟ "
                "اكتب المبلغ تاني مع نوعه، ولو قسط قول كل قد إيه.",
                f"الـ {amount} جنيه دول total budget ولا down payment ولا قسط؟ "
                "اكتب المبلغ تاني مع نوعه، ولو قسط قول monthly ولا quarterly.",
            )[index]
        return (
            f"Is the EGP {amount} installment monthly or quarterly?",
            f"القسط اللي قيمته {arabic} جنيه ده شهري ولا كل ٣ شهور؟",
            f"القسط اللي قيمته {amount} جنيه ده monthly ولا quarterly؟",
        )[index]
    if issue.field == "cadence" and issue.choices in {("monthly",), ("quarterly",)}:
        frequency = issue.choices[0]
        interval = "كل شهر" if frequency == "monthly" else "كل ٣ شهور"
        return (
            f"What's the maximum {frequency} installment you can pay in EGP?",
            f"أقصى قسط تقدر تدفعه {interval} كام بالجنيه؟",
            f"أقصى قسط {frequency} كام بالجنيه؟",
        )[index]
    return clarification(question_field(issue), language)


def ask_issue(conn, cid: str, event_id: str, issue: Issue, language: str) -> bool:
    """The worker holds the conversation lock until the event is published."""
    field = question_field(issue)
    eligible = conn.execute(
        """SELECT 1 FROM events e
           WHERE e.conversation_id = %s AND e.event_id = %s
             AND NOT EXISTS (SELECT 1 FROM events newer
                             WHERE newer.conversation_id = e.conversation_id
                               AND newer.sequence > e.sequence)
             AND NOT EXISTS (SELECT 1 FROM messages WHERE dedupe_key = 'ask/' || e.event_id)
             AND NOT EXISTS (
                 SELECT 1 FROM events prev JOIN messages m ON m.conversation_id = prev.conversation_id
                   AND m.dedupe_key IN ('clarify/' || prev.event_id, 'ask/' || prev.event_id)
                 WHERE prev.conversation_id = e.conversation_id AND prev.sequence = e.sequence - 1
                   AND m.clarification AND m.question_field IS NOT DISTINCT FROM %s
             )""", (cid, event_id, field),
    ).fetchone()
    if not eligible:
        return False
    return emit_once(conn, cid, f"clarify/{event_id}", "ask", question(issue, language),
                     question_field=field, clarification=True)
