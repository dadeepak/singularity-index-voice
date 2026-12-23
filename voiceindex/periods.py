"""Reporting periods. A period is keyed by its last month, YYYY-MM."""


def months(first, last):
    year, month = map(int, first.split("-"))
    while f"{year}-{month:02}" <= last:
        yield f"{year}-{month:02}"
        year, month = year + month // 12, month % 12 + 1


def last_closed_month(today):
    year, month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return f"{year}-{month:02}"


def quarter_key(month):
    year, number = map(int, month.split("-"))
    return f"{year}-{(number + 2) // 3 * 3:02}"


def month_index(period):
    year, month = map(int, period[:7].split("-"))
    return year * 12 + month - 1


def last_closed(step, today):
    month = last_closed_month(today)
    if step == 1:
        return month
    year, number = map(int, month.split("-"))
    if step == 3:
        closed = number // 3 * 3
        return f"{year}-{closed:02}" if closed else f"{year - 1}-12"
    return f"{year}-12" if number == 12 else f"{year - 1}-12"
