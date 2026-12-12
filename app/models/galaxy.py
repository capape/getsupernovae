"""Galaxy search models."""

from dataclasses import dataclass, field
import math
from typing import List, Optional

from astropy.coordinates import EarthLocation, SkyCoord
from astropy.time import Time

from app.models.snmodels import Visibility


@dataclass
class Galaxy:
    """A galaxy and the observing data calculated for it."""

    name: str
    magnitude: Optional[float]
    major_axis_arcmin: Optional[float]
    minor_axis_arcmin: Optional[float]
    morphology: str
    hubble_type: Optional[str]
    constellation: str
    coordinates: SkyCoord
    source: str
    visibility: Optional[Visibility] = None
    altitude: Optional[float] = None
    transit_time: Optional[Time] = None
    distance_mpc: Optional[float] = None
    distance_source: Optional[str] = None
    alternative_names: List[str] = field(default_factory=list)
    position_angle_deg: Optional[float] = None


@dataclass(frozen=True)
class GalaxySearchCriteria:
    """Galaxy search filters and observing context."""

    observation_start: Time
    duration_hours: float
    site: EarthLocation
    min_altitude: float = 0.0
    max_altitude: float = 90.0
    min_azimuth: float = 0.0
    max_azimuth: float = 360.0
    min_magnitude: Optional[float] = None
    max_magnitude: Optional[float] = None
    min_size_arcmin: Optional[float] = None
    max_size_arcmin: Optional[float] = None
    morphology: Optional[str] = None
    search_simbad: bool = False

    def __post_init__(self) -> None:
        """Reject contradictory or physically invalid search bounds."""
        numeric_bounds = (
            self.duration_hours,
            self.min_altitude,
            self.max_altitude,
            self.min_azimuth,
            self.max_azimuth,
            self.min_magnitude,
            self.max_magnitude,
            self.min_size_arcmin,
            self.max_size_arcmin,
        )
        if any(
            value is not None
            and (not isinstance(value, (int, float)) or not math.isfinite(value))
            for value in numeric_bounds
        ):
            raise ValueError("Galaxy search bounds must be finite numbers")
        if self.duration_hours <= 0:
            raise ValueError("Observation duration must be greater than zero")
        if self.min_altitude > self.max_altitude:
            raise ValueError("Minimum altitude cannot exceed maximum altitude")
        if self.min_magnitude is not None and self.max_magnitude is not None:
            if self.min_magnitude > self.max_magnitude:
                raise ValueError("Minimum magnitude cannot exceed maximum magnitude")
        if self.min_size_arcmin is not None and self.min_size_arcmin < 0:
            raise ValueError("Minimum angular size cannot be negative")
        if self.max_size_arcmin is not None and self.max_size_arcmin < 0:
            raise ValueError("Maximum angular size cannot be negative")
        if self.min_size_arcmin is not None and self.max_size_arcmin is not None:
            if self.min_size_arcmin > self.max_size_arcmin:
                raise ValueError("Minimum angular size cannot exceed maximum angular size")
