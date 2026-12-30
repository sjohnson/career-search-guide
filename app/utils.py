from datetime import date, datetime, timezone


def utcnow() -> datetime:
    """Current UTC time as a naive datetime.

    Replaces the deprecated ``datetime.utcnow()`` (deprecated in Python 3.12;
    this project pins 3.13). The ``tzinfo`` is stripped deliberately: every
    ``DateTime`` column in ``app.models`` is naive, and SQLite stores naive
    values, so returning an aware datetime here would make comparisons against
    stored timestamps raise ``TypeError``.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_date(utc: datetime) -> date:
    """Local calendar date of a naive UTC timestamp, comparable to ``date.today()``.

    Calling ``.date()`` on a stored timestamp gives the UTC date, which is
    already tomorrow during a US evening.
    """
    return utc.replace(tzinfo=timezone.utc).astimezone().date()
