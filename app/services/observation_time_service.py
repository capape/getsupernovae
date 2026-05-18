"""Service for handling observation time validation and normalization.

This service provides utilities for processing and validating observation
time inputs from users, ensuring they conform to formats accepted by astropy.Time.
"""

from typing import Tuple
from datetime import datetime, timezone
from astropy.time import Time
from datetime import timezone


class ObservationTimeService:
    """Service for observation time validation and normalization.

    Handles conversion of various time formats (HH, HH:MM, HH:MM:SS) to
    standardized formats suitable for astronomical calculations.
    """

    @staticmethod
    def normalize_time(observation_time: str) -> str:
        """Normalize observation time to HH:MM or HH:MM:SS format.

        Accepts flexible input formats:
        - "21" -> "21:00"
        - "21:30" -> "21:30"
        - "21:30:45" -> "21:30:45"

        Args:
            observation_time: Time string in HH, HH:MM, or HH:MM:SS format

        Returns:
            Normalized time string in HH:MM or HH:MM:SS format

        Raises:
            ValueError: If time format is invalid or values are out of range
        """
        text = str(observation_time).strip()
        if not text:
            raise ValueError("Observation time is required")

        parts = text.split(":")
        if len(parts) not in (1, 2, 3):
            raise ValueError("Observation time must be HH, HH:MM or HH:MM:SS")

        try:
            hour = int(parts[0])
            minute = int(parts[1]) if len(parts) >= 2 else 0
            second = int(parts[2]) if len(parts) == 3 else None
        except (TypeError, ValueError) as exc:
            raise ValueError("Observation time must contain numeric values") from exc

        if hour < 0 or hour > 23:
            raise ValueError("Hour must be between 0 and 23")
        if minute < 0 or minute > 59:
            raise ValueError("Minute must be between 0 and 59")

        if second is None:
            return f"{hour:02d}:{minute:02d}"

        if second < 0 or second > 59:
            raise ValueError("Second must be between 0 and 59")
        return f"{hour:02d}:{minute:02d}:{second:02d}"

    @staticmethod
    def get_astropy_time(observation_date: str, observation_time: str) -> Time:
        """
        Create an astropy Time object from local date and time strings, converting to UTC.

        Args:
            observation_date: Date string (e.g., "YYYY-MM-DD")
            observation_time: Time string (e.g., "HH:MM:SS")

        Returns:
            An astropy Time object in UTC.
        """
        try:
            # Normalize observation_time to ensure consistent formats
            time_norm = ObservationTimeService.normalize_time(observation_time)
            # ensure seconds are present
            if len(time_norm.split(":")) == 2:
                time_norm = f"{time_norm}:00"

            # Combine date and normalized time strings
            local_time_str = f"{observation_date} {time_norm}"

            # Get local timezone (prefer tzlocal when available)
            try:
                import tzlocal  # type: ignore

                local_tz = tzlocal.get_localzone()
            except Exception:
                local_tz = datetime.now().astimezone().tzinfo

            # Create a timezone-aware datetime object in the local timezone
            dt_local = datetime.strptime(local_time_str, "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=local_tz
            )

            # Convert local time to UTC explicitly, then return an astropy Time in UTC
            dt_utc = dt_local.astimezone(timezone.utc)
            return Time(dt_utc)
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid date or time format for astropy Time conversion") from exc

    @staticmethod
    def parse_time_components(observation_time: str) -> Tuple[int, int, int]:
        """Parse observation time into hour, minute, second components.

        Args:
            observation_time: Time string in HH, HH:MM, or HH:MM:SS format

        Returns:
            Tuple of (hour, minute, second) as integers

        Raises:
            ValueError: If time format is invalid or values are out of range
        """
        normalized = ObservationTimeService.normalize_time(observation_time)
        parts = normalized.split(":")
        hour = int(parts[0])
        minute = int(parts[1])
        second = int(parts[2]) if len(parts) == 3 else 0
        return hour, minute, second

    @staticmethod
    def validate_time(observation_time: str) -> bool:
        """Check if observation time is valid without raising exceptions.

        Args:
            observation_time: Time string to validate

        Returns:
            True if time is valid, False otherwise
        """
        try:
            ObservationTimeService.normalize_time(observation_time)
            return True
        except ValueError:
            return False
