"""Telescope and camera settings used to calculate an imaging field of view."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class EquipmentProfile:
    """A telescope-camera pairing with the dimensions needed for FOV calculation."""

    name: str
    telescope_name: str
    aperture_mm: float
    focal_length_mm: float
    camera_name: str
    pixel_size_um: float
    sensor_width_px: int
    sensor_height_px: int

    def __post_init__(self) -> None:
        for field_name in ("name", "telescope_name", "camera_name"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name.replace('_', ' ').capitalize()} is required")

        for field_name in (
            "aperture_mm",
            "focal_length_mm",
            "pixel_size_um",
        ):
            value = getattr(self, field_name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(f"{field_name.replace('_', ' ').capitalize()} must be positive")

        for field_name in ("sensor_width_px", "sensor_height_px"):
            value = getattr(self, field_name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{field_name.replace('_', ' ').capitalize()} must be positive")

    def field_of_view_degrees(self) -> tuple[float, float]:
        """Return horizontal and vertical FOV using the sensor and focal length."""
        sensor_width_mm = self.sensor_width_px * self.pixel_size_um / 1000
        sensor_height_mm = self.sensor_height_px * self.pixel_size_um / 1000
        return (
            math.degrees(2 * math.atan(sensor_width_mm / (2 * self.focal_length_mm))),
            math.degrees(2 * math.atan(sensor_height_mm / (2 * self.focal_length_mm))),
        )
