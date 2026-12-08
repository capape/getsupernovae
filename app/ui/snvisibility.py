"""Visibility window calculations for supernova observations."""

import numpy as np
import astropy.units as u

from astropy.coordinates import AltAz

from app.models.snmodels import AxCordInTime, Visibility

# Use the pure visibility helpers to compute summary metadata (non-breaking)
from app.services.visibility import visibility_summary


class VisibilityWindow:  # pylint: disable=too-few-public-methods
    """Data class for visibility window configuration."""

    def __init__(
        self,
        min_alt: float = 0,
        max_alt: float = 90,
        min_az: float = 0,
        max_az: float = 360,
    ):
        self.min_alt = min_alt
        self.max_alt = max_alt
        self.min_az = min_az
        self.max_az = max_az

    def get_visibility(self, site, coord, time1, time2):
        """
        Compute visibility samples for `coord` between `time1` and `time2` at `site`.

        Returns a `Visibility` object (from `snmodels`).
        """
        duration_hours = (time2 - time1).to_value(u.hour)
        times = time1 + np.arange(0, duration_hours, 0.5) * u.hour
        altaz = coord.transform_to(AltAz(obstime=times, location=site))

        alt = altaz.alt.degree
        az = altaz.az.degree
        az_visible = (
            (az >= self.min_az) & (az <= self.max_az)
            if self.min_az <= self.max_az
            else (az >= self.min_az) | (az <= self.max_az)
        )
        mask = (
            (alt >= self.min_alt)
            & (alt <= self.max_alt)
            & az_visible
        )
        visible = bool(mask.any())
        az_visibles = [
            AxCordInTime(sample_time, sample_coord)
            for sample_time, sample_coord in zip(times[mask], altaz[mask])
        ]

        # Compute optional summary and pass into Visibility constructor
        min_alt = max_alt = min_az = max_az = None
        try:
            summary = visibility_summary(az_visibles)
            if summary:
                min_alt = summary.get("min_alt")
                max_alt = summary.get("max_alt")
                min_az = summary.get("min_az")
                max_az = summary.get("max_az")
        except (AttributeError, TypeError, KeyError, ValueError):
            pass

        return Visibility(
            visible, az_visibles, min_alt=min_alt, max_alt=max_alt, min_az=min_az, max_az=max_az
        )
