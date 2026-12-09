"""Galaxy filtering and observing-visibility calculations."""

from datetime import timezone
from typing import List, Optional, Protocol

import astropy.units as u

from app.models.galaxy import Galaxy, GalaxySearchCriteria
from app.services.galaxy_provider import (
    GalaxyProvider,
    OpenNGCGalaxyProvider,
    SimbadGalaxyProvider,
)


class VisibilityCalculator(Protocol):
    """Visibility implementation contract used by galaxy search."""

    def get_visibility(self, site, coord, time1, time2):
        """Return visibility samples for a coordinate over an observing interval."""


class GalaxySearchService:
    """Filter galaxies, calculate visibility, and derive each transit time."""

    def __init__(
        self,
        visibility_factory,
        openngc_provider: Optional[GalaxyProvider] = None,
        simbad_provider: Optional[GalaxyProvider] = None,
    ) -> None:
        self.visibility_factory = visibility_factory
        self.providers = {
            False: openngc_provider or OpenNGCGalaxyProvider(),
            True: simbad_provider or SimbadGalaxyProvider(),
        }

    def search(self, criteria: GalaxySearchCriteria) -> List[Galaxy]:
        """Return galaxies passing catalog, observation, and visibility filters."""
        provider = self.providers[criteria.search_simbad]
        candidates = provider.fetch(criteria)
        filtered = [galaxy for galaxy in candidates if self._matches(galaxy, criteria)]
        visibility = self.visibility_factory(
            criteria.min_altitude,
            criteria.max_altitude,
            criteria.min_azimuth,
            criteria.max_azimuth,
        )
        observation_end = criteria.observation_start + criteria.duration_hours * u.hour
        visible = []
        for galaxy in filtered:
            result = visibility.get_visibility(
                criteria.site,
                galaxy.coordinates,
                criteria.observation_start,
                observation_end,
            )
            if not result.visible or not result.az_coords:
                continue
            transit_sample = max(
                result.az_coords,
                key=lambda sample: sample.coord.alt.to_value(u.deg),
            )
            galaxy.visibility = result
            galaxy.altitude = float(transit_sample.coord.alt.to_value(u.deg))
            galaxy.transit_time = transit_sample.time
            visible.append(galaxy)
        return self.sort_by_transit(visible)

    @staticmethod
    def _matches(galaxy: Galaxy, criteria: GalaxySearchCriteria) -> bool:
        if criteria.morphology and galaxy.morphology != criteria.morphology:
            return False
        if criteria.min_magnitude is not None or criteria.max_magnitude is not None:
            if galaxy.magnitude is None:
                return False
            if criteria.min_magnitude is not None and galaxy.magnitude < criteria.min_magnitude:
                return False
            if criteria.max_magnitude is not None and galaxy.magnitude > criteria.max_magnitude:
                return False
        if criteria.min_size_arcmin is not None or criteria.max_size_arcmin is not None:
            if galaxy.major_axis_arcmin is None:
                return False
            if (
                criteria.min_size_arcmin is not None
                and galaxy.major_axis_arcmin < criteria.min_size_arcmin
            ):
                return False
            if (
                criteria.max_size_arcmin is not None
                and galaxy.major_axis_arcmin > criteria.max_size_arcmin
            ):
                return False
        return True

    @staticmethod
    def sort_by_transit(galaxies: List[Galaxy], reverse: bool = False) -> List[Galaxy]:
        """Sort by the sampled time of maximum altitude, with unknown values last."""
        known = [galaxy for galaxy in galaxies if galaxy.transit_time is not None]
        unknown = [galaxy for galaxy in galaxies if galaxy.transit_time is None]
        known.sort(
            key=lambda galaxy: (
                float(galaxy.transit_time.jd) if galaxy.transit_time is not None else 0.0
            ),
            reverse=reverse,
        )
        return known + unknown


def format_transit_time(transit_time) -> str:
    """Format an Astropy time using the user's local timezone."""
    if transit_time is None:
        return ""
    try:
        return (
            transit_time.to_datetime(timezone=timezone.utc)
            .astimezone()
            .strftime("%H:%M")
        )
    except (AttributeError, TypeError, ValueError, OverflowError):
        return ""


def format_galaxy_size(galaxy: Galaxy) -> str:
    """Format major and minor angular axes in arcminutes."""
    major = galaxy.major_axis_arcmin
    minor = galaxy.minor_axis_arcmin
    if major is None:
        return ""
    if minor is None:
        return f"{major:g}′"
    return f"{major:g}′ × {minor:g}′"
