"""Checks a pack against the published schemas."""

from datetime import datetime

from jsonschema import FormatChecker

FORMATS = FormatChecker()


@FORMATS.checks("date-time", raises=ValueError)
def _is_date_time(value: object) -> bool:
    """jsonschema only checks date-time with an extra package; Python parses ISO 8601 itself."""
    if isinstance(value, str):
        if "T" not in value:
            raise ValueError(f"{value!r} has no time")
        datetime.fromisoformat(value)
    return True
