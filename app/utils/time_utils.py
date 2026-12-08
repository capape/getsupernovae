"""Time conversion utilities."""

from datetime import datetime, timezone
from typing import Optional

from astropy.time import Time
from datetime import timezone


def to_local_time(t: Optional[Time]) -> Optional[datetime]:
    """
    Convert an astropy Time object to a local datetime object.

    Args:
        t: The astropy Time object (assumed to be in UTC).

    Returns:
        A datetime object in the local timezone, or None.
    """
    if t is None:
        return None
    try:
        dt_utc = t.to_datetime()
        # Ensure dt_utc is timezone-aware in UTC
        if dt_utc.tzinfo is None:
            dt_utc = dt_utc.replace(tzinfo=timezone.utc)
        # Prefer tzlocal if available, otherwise use system local tz
        try:
            import tzlocal  # type: ignore

            local_tz = tzlocal.get_localzone()
        except Exception:
            local_tz = datetime.now().astimezone().tzinfo
        return dt_utc.astimezone(local_tz)
    except (ValueError, TypeError):
        return None


def to_local_time_str(t: Optional[Time], fmt: str = "%Y-%m-%d %H:%M:%S %Z") -> str:
    """
    Convert an astropy Time object to a formatted string in the local timezone.

    Args:
        t: The astropy Time object (assumed to be in UTC).
        fmt: The format string for the output.

    Returns:
        A string representing the time in the local timezone.
    """
    dt_local = to_local_time(t)
    if dt_local is None:
        return ""
    return dt_local.strftime(fmt)
