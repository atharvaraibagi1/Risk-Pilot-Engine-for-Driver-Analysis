import calendar
import re
from datetime import date

from backend.app.repository import InvestigationError

MONTHS = {name.casefold(): number for number, name in enumerate(calendar.month_name) if number}
MONTHS.update({name.casefold(): number for number, name in enumerate(calendar.month_abbr) if number})
MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
DATE_PATTERN = re.compile(
    rf"\b(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})\b|"
    rf"\b(?P<month>{MONTH})\.?\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\b(?:[,]?\s+(?P<year>\d{{4}})\b)?",
    re.IGNORECASE,
)


def question_dates(question: str, reporting_year: int) -> list[date]:
    mentions = list(DATE_PATTERN.finditer(question))
    if len(mentions) > 2:
        raise InvestigationError("Choose a single reporting date or two dates to compare.")
    explicit_year = next((m["year"] or m["iso"][:4] for m in reversed(mentions) if m["year"] or m["iso"]), None)
    try:
        return [date.fromisoformat(m["iso"]) if m["iso"] else
                date(int(m["year"] or explicit_year or reporting_year), MONTHS[m["month"].casefold()], int(m["day"]))
                for m in mentions]
    except ValueError as error:
        raise InvestigationError("Use valid reporting dates, for example Jan 9, 2026 or 2026-01-09.") from error
