"""Формат расписания привычки."""

ALL_DAYS = frozenset(range(1, 8))


def parse_weekdays(text):
    """'1,3,5' -> frozenset({1, 3, 5})."""
    if not text:
        return frozenset()

    days = frozenset(int(part) for part in text.split(",") if part.strip())

    if not days <= ALL_DAYS:
        raise ValueError(f"Недопустимые дни недели: {text!r}")

    return days


def format_weekdays(days):
    """{5, 1, 3} -> '1,3,5'."""
    return ",".join(str(day) for day in sorted(days))
