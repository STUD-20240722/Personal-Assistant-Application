"""Device-local datetime parsing and serialization helpers."""

from datetime import datetime, timedelta, timezone


def serialize_device_datetime(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Datetime must include the device's UTC offset.")
    return value.isoformat(timespec="seconds")


def parse_device_datetime(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Datetime must include the device's UTC offset.")
    return result


def parse_browser_local_datetime(value: str, browser_offset_minutes: str | int | None) -> datetime:
    """Attach the browser's current UTC offset to a datetime-local form value.

    JavaScript Date#getTimezoneOffset returns UTC - local, so its sign is
    inverted when constructing datetime.timezone.
    """
    parsed = datetime.fromisoformat((value or "").strip())
    if parsed.tzinfo is not None:
        return parsed
    try:
        offset = int(browser_offset_minutes)
    except (TypeError, ValueError) as exc:
        raise ValueError("Could not determine the device time zone. Reload the page and try again.") from exc
    if abs(offset) > 14 * 60:
        raise ValueError("Invalid device time-zone offset.")
    return parsed.replace(tzinfo=timezone(timedelta(minutes=-offset)))


def datetime_local_value(value: datetime | None) -> str:
    """Format an aware date-time for an HTML datetime-local input."""
    if value is None:
        return ""
    return value.strftime("%Y-%m-%dT%H:%M")
