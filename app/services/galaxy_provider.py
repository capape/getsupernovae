"""Galaxy catalog providers for offline OpenNGC and online SIMBAD searches."""

import csv
import logging
import re
import sys
from pathlib import Path
from typing import List, Optional, Protocol
from urllib.parse import urlsplit

import astropy.units as u
import numpy as np
from astropy.coordinates import SkyCoord
from requests.exceptions import RequestException

from app.config.snconfig import load_api_urls
from app.models.galaxy import Galaxy, GalaxySearchCriteria
from app.services.galaxy_distance import resolve_distance_mpc
from app.services.messier_catalog import MESSIER_GALAXY_CROSS_REFERENCES
from app.utils.logger import log_exception

logger = logging.getLogger(__name__)

OPENNGC_CATALOG = Path("assets") / "data" / "openngc" / "NGC.csv"
SIMBAD_ROW_LIMIT = 10000
SIMBAD_SERVER_ALIASES = {
    "simbad.cfa.harvard.edu": "simbad.harvard.edu",
}


class GalaxyProvider(Protocol):
    """Catalog provider interface used by the galaxy search service."""

    def fetch(self, _criteria: GalaxySearchCriteria) -> List[Galaxy]:
        """Return catalog galaxies matching provider-side criteria."""
        ...


def galaxy_morphology(hubble_type: Optional[str]) -> str:
    """Map a Hubble type string to the broad filter categories."""
    normalized = re.sub(r"\s+", "", hubble_type or "").upper()
    if normalized.startswith(("E", "S0")):
        return "Elliptical"
    if normalized.startswith("I"):
        return "Irregular"
    if normalized.startswith("S"):
        return "Spiral"
    return "Other"


def _catalog_path() -> Path:
    """Locate bundled OpenNGC data in source and PyInstaller builds."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / OPENNGC_CATALOG
    return Path(__file__).resolve().parents[2] / OPENNGC_CATALOG


def _optional_float(value: Optional[str]) -> Optional[float]:
    """Parse a catalog number, treating blank or invalid values as unavailable."""
    if value is None or not value.strip():
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _parse_alternative_names(primary_name: str, *values: Optional[str]) -> List[str]:
    """Split, deduplicate, and omit the primary name from catalog aliases."""
    names = []
    seen = {primary_name.casefold()}
    for value in values:
        for candidate in (value or "").split(","):
            name = candidate.strip()
            normalized = name.casefold()
            if name and normalized not in seen:
                names.append(name)
                seen.add(normalized)
    return names


class OpenNGCGalaxyProvider:  # pylint: disable=too-few-public-methods
    """Read the bundled OpenNGC galaxy catalog without network access."""

    GALAXY_TYPES = {"G", "GPAIR", "GTRPL", "GGROUP"}

    def __init__(self, catalog_path: Optional[Path] = None) -> None:
        self.catalog_path = catalog_path or _catalog_path()
        self._galaxies: Optional[List[Galaxy]] = None
        self._galaxies_by_name: Optional[
            tuple[dict[str, Galaxy], dict[str, Galaxy]]
        ] = None

    def fetch(self, _criteria: GalaxySearchCriteria) -> List[Galaxy]:
        """Load and cache NGC/IC galaxies from the local semicolon CSV."""
        return list(self._load_catalog())

    def find_by_name(self, name: Optional[str]) -> Optional[Galaxy]:
        """Find a galaxy by its catalog name, listed aliases, or Messier name."""
        if not name or not name.strip():
            return None

        exact_names, normalized_names = self._get_name_index()
        normalized_name = _normalize_catalog_name(name)
        return exact_names.get(name.strip().casefold()) or normalized_names.get(
            normalized_name
        )

    def _load_catalog(self) -> List[Galaxy]:
        if self._galaxies is None:
            self._galaxies = self._read_catalog()
        return self._galaxies

    def _get_name_index(self) -> tuple[dict[str, Galaxy], dict[str, Galaxy]]:
        if self._galaxies_by_name is None:
            exact_names: dict[str, Galaxy] = {}
            normalized_names: dict[str, Galaxy] = {}
            for galaxy in self._load_catalog():
                for name in (galaxy.name, *galaxy.alternative_names):
                    exact_names.setdefault(name.casefold(), galaxy)
                    normalized_name = _normalize_catalog_name(name)
                    if normalized_name:
                        normalized_names.setdefault(normalized_name, galaxy)
            for messier_number, ngc_name in MESSIER_GALAXY_CROSS_REFERENCES:
                galaxy = normalized_names.get(_normalize_catalog_name(ngc_name))
                if galaxy is None:
                    continue
                for alias in (f"M {messier_number}", f"Messier {messier_number}"):
                    exact_names.setdefault(alias.casefold(), galaxy)
                    normalized_names.setdefault(_normalize_catalog_name(alias), galaxy)
            self._galaxies_by_name = (exact_names, normalized_names)
        return self._galaxies_by_name

    def _read_catalog(self) -> List[Galaxy]:
        galaxies = []
        constellation_names = {}
        with self.catalog_path.open("r", encoding="utf-8-sig", newline="") as catalog_file:
            for row in csv.DictReader(catalog_file, delimiter=";"):
                if (row.get("Type") or "").upper() not in self.GALAXY_TYPES:
                    continue
                try:
                    coordinates = SkyCoord(
                        row["RA"],
                        row["Dec"],
                        unit=(u.hourangle, u.deg),
                        frame="icrs",
                    )
                except (KeyError, TypeError, ValueError):
                    log_exception(
                        logger,
                        f"Skipping OpenNGC row with invalid coordinates: {row.get('Name')}",
                    )
                    continue

                hubble_type = (row.get("Hubble") or "").strip() or None
                distance_mpc, distance_source = resolve_distance_mpc(
                    None,
                    None,
                    _optional_float(row.get("Redshift")),
                )
                constellation_code = (row.get("Const") or "").strip()
                constellation = constellation_names.get(constellation_code)
                if constellation is None:
                    constellation = str(coordinates.get_constellation(short_name=False))
                    if constellation_code:
                        constellation_names[constellation_code] = constellation
                name = (row.get("Name") or "").strip()
                galaxies.append(
                    Galaxy(
                        name=name,
                        magnitude=_optional_float(row.get("V-Mag")),
                        major_axis_arcmin=_optional_float(row.get("MajAx")),
                        minor_axis_arcmin=_optional_float(row.get("MinAx")),
                        position_angle_deg=_optional_float(row.get("PosAng")),
                        morphology=galaxy_morphology(hubble_type),
                        hubble_type=hubble_type,
                        constellation=constellation,
                        coordinates=coordinates,
                        source="OpenNGC",
                        distance_mpc=distance_mpc,
                        distance_source=distance_source,
                        alternative_names=_parse_alternative_names(
                            name, row.get("Identifiers"), row.get("Common names")
                        ),
                    )
                )
        return galaxies


def _normalize_catalog_name(name: str) -> str:
    return "".join(character for character in name.casefold() if character.isalnum())


class SimbadGalaxyProvider:  # pylint: disable=too-few-public-methods
    """Query SIMBAD TAP for galaxies with morphology and angular dimensions."""

    def __init__(self, simbad_client=None) -> None:
        self._simbad_client = simbad_client

    def fetch(self, _criteria: GalaxySearchCriteria) -> List[Galaxy]:
        """Fetch matching galaxies using the currently configured SIMBAD mirror."""
        from pyvo.dal.exceptions import DALServiceError

        simbad = self._simbad_client or self._create_simbad_client()
        query = self._build_query(_criteria)
        try:
            table = simbad.query_tap(query, maxrec=SIMBAD_ROW_LIMIT)
        except (DALServiceError, OSError, RequestException, TimeoutError) as error:
            raise RuntimeError(f"SIMBAD query failed: {error}") from error
        if table is None:
            raise RuntimeError("SIMBAD returned no galaxy table")
        if len(table) >= SIMBAD_ROW_LIMIT:
            raise RuntimeError(
                "SIMBAD returned at least 10,000 galaxies; narrow the filters to avoid "
                "an incomplete result set."
            )
        return [self._to_galaxy(row) for row in table]

    @staticmethod
    def _create_simbad_client():
        """Create an Astroquery client using the configured SIMBAD host/mirror."""
        from astroquery.simbad import Simbad

        client = Simbad()
        configured_host = urlsplit(load_api_urls()["simbad"]).hostname
        if configured_host:
            client.server = SIMBAD_SERVER_ALIASES.get(configured_host, configured_host)
        return client

    @staticmethod
    def _build_query(criteria: GalaxySearchCriteria) -> str:
        """Build one bounded ADQL query for the requested morphology and limits."""
        conditions = [
            "b.morph_type IS NOT NULL",
            "b.galdim_majaxis IS NOT NULL",
        ]
        if criteria.min_magnitude is not None:
            conditions.append(f"f.V >= {criteria.min_magnitude}")
        if criteria.max_magnitude is not None:
            conditions.append(f"f.V <= {criteria.max_magnitude}")
        if criteria.min_size_arcmin is not None:
            conditions.append(f"b.galdim_majaxis >= {criteria.min_size_arcmin}")
        if criteria.max_size_arcmin is not None:
            conditions.append(f"b.galdim_majaxis <= {criteria.max_size_arcmin}")

        morphology_condition = {
            "Spiral": "b.morph_type LIKE 'S%'",
            "Elliptical": "(b.morph_type LIKE 'E%' OR b.morph_type LIKE 'S0%')",
            "Irregular": "b.morph_type LIKE 'I%'",
        }.get(criteria.morphology or "")
        if morphology_condition:
            conditions.append(morphology_condition)

        where_clause = " AND ".join(conditions)
        return (
            f"SELECT TOP {SIMBAD_ROW_LIMIT} b.main_id, b.ra, b.dec, b.morph_type, "
            "b.galdim_majaxis, b.galdim_minaxis, b.rvz_redshift, "
            "d.dist, d.unit, f.V, STRING_AGG(i.id, ', ') AS alternative_names "
            "FROM basic AS b LEFT JOIN allfluxes AS f ON b.oid = f.oidref "
            "LEFT JOIN mesDistance AS d ON b.oid = d.oidref AND d.mespos = 1 "
            "LEFT JOIN ident AS i ON b.oid = i.oidref "
            f"WHERE {where_clause} "
            "GROUP BY b.main_id, b.ra, b.dec, b.morph_type, b.galdim_majaxis, "
            "b.galdim_minaxis, b.rvz_redshift, d.dist, d.unit, f.V "
            "ORDER BY main_id"
        )

    @staticmethod
    def _cell_value(row, column: str):
        """Return None for masked SIMBAD table cells."""
        value = row[column]
        return None if np.ma.is_masked(value) else value

    @classmethod
    def _to_galaxy(cls, row) -> Galaxy:
        """Normalize one SIMBAD TAP row to the shared galaxy model."""
        name = str(cls._cell_value(row, "main_id") or "").strip()
        ra = cls._cell_value(row, "ra")
        dec = cls._cell_value(row, "dec")
        if not name or ra is None or dec is None:
            raise ValueError("SIMBAD galaxy row is missing its name or coordinates")

        alternative_names = cls._cell_value(row, "alternative_names")
        hubble_type = cls._cell_value(row, "morph_type")
        if hubble_type is not None:
            hubble_type = str(hubble_type).strip() or None
        catalog_distance = _optional_float(str(cls._cell_value(row, "dist")))
        catalog_unit = cls._cell_value(row, "unit")
        redshift = _optional_float(str(cls._cell_value(row, "rvz_redshift")))
        distance_mpc, distance_source = resolve_distance_mpc(
            catalog_distance,
            str(catalog_unit) if catalog_unit is not None else None,
            redshift,
        )
        coordinates = SkyCoord(float(ra), float(dec), unit=u.deg, frame="icrs")
        return Galaxy(
            name=name,
            magnitude=_optional_float(str(cls._cell_value(row, "V"))),
            major_axis_arcmin=_optional_float(str(cls._cell_value(row, "galdim_majaxis"))),
            minor_axis_arcmin=_optional_float(str(cls._cell_value(row, "galdim_minaxis"))),
            morphology=galaxy_morphology(hubble_type),
            hubble_type=hubble_type,
            constellation=str(coordinates.get_constellation(short_name=False)),
            coordinates=coordinates,
            source="SIMBAD",
            distance_mpc=distance_mpc,
            distance_source=distance_source,
            alternative_names=_parse_alternative_names(
                name, str(alternative_names) if alternative_names is not None else None
            ),
        )
