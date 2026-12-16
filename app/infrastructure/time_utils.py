"""Device-local datetime serialization helpers.

Browser forms should submit an ISO-8601 datetime including the device's UTC offset.
The offset is retained in SQLite; the app does not normalize every user to a server zone.
"""

from datetime import datetime


def serialize_device_datetime(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Datetime must include the device's UTC offset.")
    return value.isoformat(timespec="seconds")


def parse_device_datetime(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Datetime must include the device's UTC offset.")
    return result
