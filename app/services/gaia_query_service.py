"""Query Gaia and cache nearby stars for supernova SkyCharts."""

from __future__ import annotations

import json
import logging
import math
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Lock, RLock, Thread
from typing import Optional

import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.table import Table
import numpy as np

from app.utils.logger import get_logger, log_exception

try:
    from astroquery.gaia.core import GaiaClass

    HAS_ASTROQUERY = True
except (ImportError, ModuleNotFoundError, AttributeError) as error:
    logging.getLogger(__name__).exception("astroquery.gaia import failed: %s", error)
    GaiaClass = None
    HAS_ASTROQUERY = False

from app.config.snconfig import get_user_config_dir, load_api_urls
from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class GaiaQueryResult:
    """The chart center and its cached Gaia sources."""

    center: SkyCoord
    stars: Table


@dataclass(frozen=True)
class _GaiaTarget:
    name: str
    center: SkyCoord


@dataclass
class _CacheEntry:
    fov_deg: float
    magnitude_limit: float
    center_ra_deg: float
    center_dec_deg: float
    stars: Table
    last_accessed: float


class GaiaQueryService:
    """Fetch Gaia sources, prefetch them asynchronously, and persist per-SN results."""

    CACHE_SCHEMA_VERSION = 1
    DEFAULT_MAGNITUDE_LIMIT = 17.0
    CACHE_MAX_AGE_SECONDS = 30 * 24 * 60 * 60
    DEFAULT_CACHE_NAME = "gaia_star_cache.sqlite3"

    def __init__(self, cache_path: Optional[Path] = None) -> None:
        self.cache_path = cache_path or (
            Path(get_user_config_dir()) / "cache" / self.DEFAULT_CACHE_NAME
        )
        self._lock = RLock()
        self._cache = self._load_cache()
        self._inflight: dict[tuple[str, tuple[float, ...]], Event] = {}
        self._latest_request: dict[str, tuple[float, ...]] = {}

    def prefetch_for_supernovae(
        self,
        supernovae,
        fov_deg: float,
        magnitude_limit: float = DEFAULT_MAGNITUDE_LIMIT,
    ) -> None:
        """Start one background query for uncached supernova chart regions."""
        fov_deg, magnitude_limit = self._validate_query_settings(fov_deg, magnitude_limit)
        targets = self._get_unique_targets(supernovae)
        if not targets:
            return

        pending = self._reserve_uncached_targets(targets, fov_deg, magnitude_limit)
        if pending:
            thread = Thread(
                target=self._query_and_cache,
                args=(pending, fov_deg, magnitude_limit),
                name="GaiaChartPrefetch",
                daemon=True,
            )
            try:
                thread.start()
            except RuntimeError:
                logger.exception("Could not start background Gaia chart prefetch")
                self._finish_requests(pending, fov_deg, magnitude_limit)

    def get_stars_for_supernovae(
        self,
        supernovae,
        fov_deg: float,
        magnitude_limit: float = DEFAULT_MAGNITUDE_LIMIT,
    ) -> list[Optional[GaiaQueryResult]]:
        """Return cached chart data, synchronously querying any cache misses."""
        fov_deg, magnitude_limit = self._validate_query_settings(fov_deg, magnitude_limit)
        input_targets = [self._get_target(supernova) for supernova in supernovae]
        targets_by_name = {}
        for target in input_targets:
            if target is not None:
                targets_by_name.setdefault(target.name, target)
        targets = list(targets_by_name.values())
        if not targets:
            return [None] * len(input_targets)

        attempted: set[str] = set()
        results_by_name: dict[str, Optional[GaiaQueryResult]] = {}
        while True:
            pending_events = []
            new_targets = []
            touched_names = []
            with self._lock:
                self._invalidate_changed_entries(targets, fov_deg, magnitude_limit)
                for target in targets:
                    signature = self._signature(target, fov_deg, magnitude_limit)
                    entry = self._matching_entry(target, signature)
                    if entry is not None:
                        touched_names.append(target.name)
                        results_by_name[target.name] = GaiaQueryResult(
                            target.center, Table(entry.stars)
                        )
                        continue

                    request_key = (target.name, signature)
                    event = self._inflight.get(request_key)
                    if event is not None:
                        pending_events.append(event)
                    elif target.name not in attempted:
                        event = Event()
                        self._inflight[request_key] = event
                        new_targets.append(target)
                        attempted.add(target.name)
                    else:
                        results_by_name[target.name] = None
                if touched_names:
                    self._touch_entries_locked(touched_names)

            if new_targets:
                self._query_and_cache(new_targets, fov_deg, magnitude_limit)
                continue
            if pending_events:
                for event in set(pending_events):
                    event.wait()
                continue
            break

        return [
            results_by_name.get(target.name) if target is not None else None
            for target in input_targets
        ]

    @staticmethod
    def _validate_query_settings(fov_deg: float, magnitude_limit: float) -> tuple[float, float]:
        try:
            fov_deg = float(fov_deg)
            magnitude_limit = float(magnitude_limit)
        except (TypeError, ValueError) as error:
            raise ValueError("Gaia FOV and magnitude limit must be finite numbers") from error
        if (
            not math.isfinite(fov_deg)
            or fov_deg <= 0
            or not math.isfinite(magnitude_limit)
        ):
            raise ValueError("Gaia FOV must be positive and query settings finite")
        return fov_deg, magnitude_limit

    @staticmethod
    def _get_target(supernova) -> Optional[_GaiaTarget]:
        name = getattr(supernova, "name", None)
        if not isinstance(name, str) or not name.strip():
            return None

        try:
            center: Optional[SkyCoord] = getattr(supernova, "coordinates", None)
            if center is None:
                ra = getattr(supernova, "ra", None)
                dec = getattr(supernova, "decl", None)
                if dec is None:
                    dec = getattr(supernova, "dec", None)
                if ra is None or dec is None:
                    return None
                center = SkyCoord(ra, dec, frame="icrs", unit=(u.hourangle, u.deg))
            ra_deg, dec_deg = GaiaQueryService._center_degrees(center)
            if not math.isfinite(ra_deg) or not math.isfinite(dec_deg):
                return None
            return _GaiaTarget(name.strip(), center)
        except (ValueError, TypeError, AttributeError):
            logger.exception(
                "Could not resolve Gaia chart coordinates for %s", name
            )
            return None

    @classmethod
    def _get_unique_targets(cls, supernovae) -> list[_GaiaTarget]:
        targets = {}
        for supernova in supernovae:
            target = cls._get_target(supernova)
            if target is not None:
                targets.setdefault(target.name, target)
        return list(targets.values())

    @staticmethod
    def _signature(
        target: _GaiaTarget, fov_deg: float, magnitude_limit: float
    ) -> tuple[float, ...]:
        ra_deg, dec_deg = GaiaQueryService._center_degrees(target.center)
        return (
            fov_deg,
            magnitude_limit,
            ra_deg,
            dec_deg,
        )

    @staticmethod
    def _center_degrees(center: SkyCoord) -> tuple[float, float]:
        icrs_center = center.icrs
        if icrs_center is None:
            raise ValueError("Gaia chart center could not be converted to ICRS")
        coordinate_text = str(icrs_center.to_string("decimal", precision=15))
        ra, dec = coordinate_text.split()
        return float(ra), float(dec)

    def _invalidate_changed_entries(
        self, targets: list[_GaiaTarget], fov_deg: float, magnitude_limit: float
    ) -> None:
        invalidated = []
        for target in targets:
            signature = self._signature(target, fov_deg, magnitude_limit)
            self._latest_request[target.name] = signature
            entry = self._cache.get(target.name)
            if entry is not None and not self._entry_matches(entry, signature):
                del self._cache[target.name]
                invalidated.append(target.name)
        if invalidated:
            self._persist_entries_locked(invalidated)

    def _matching_entry(
        self, target: _GaiaTarget, signature: tuple[float, ...]
    ) -> Optional[_CacheEntry]:
        entry = self._cache.get(target.name)
        return entry if entry is not None and self._entry_matches(entry, signature) else None

    @staticmethod
    def _entry_matches(entry: _CacheEntry, signature: tuple[float, ...]) -> bool:
        return signature == (
            entry.fov_deg,
            entry.magnitude_limit,
            entry.center_ra_deg,
            entry.center_dec_deg,
        )

    def _reserve_uncached_targets(
        self, targets: list[_GaiaTarget], fov_deg: float, magnitude_limit: float
    ) -> list[_GaiaTarget]:
        pending = []
        with self._lock:
            self._invalidate_changed_entries(targets, fov_deg, magnitude_limit)
            touched_names = []
            for target in targets:
                signature = self._signature(target, fov_deg, magnitude_limit)
                if self._matching_entry(target, signature) is not None:
                    touched_names.append(target.name)
                    continue
                request_key = (target.name, signature)
                if request_key not in self._inflight:
                    self._inflight[request_key] = Event()
                    pending.append(target)
            if touched_names:
                self._touch_entries_locked(touched_names)
        return pending

    def _query_and_cache(
        self,
        targets: list[_GaiaTarget],
        fov_deg: float,
        magnitude_limit: float,
    ) -> None:
        radius_deg = fov_deg * math.sqrt(2.0) / 2.0
        try:
            stars = self._query_gaia_stars(
                [target.center for target in targets], radius_deg, magnitude_limit
            )
            with self._lock:
                cache_changed = False
                for target in targets:
                    signature = self._signature(target, fov_deg, magnitude_limit)
                    if self._latest_request.get(target.name) != signature:
                        continue
                    target_stars = self._select_stars(stars, target.center, radius_deg)
                    self._cache[target.name] = _CacheEntry(
                        fov_deg=fov_deg,
                        magnitude_limit=magnitude_limit,
                        center_ra_deg=signature[2],
                        center_dec_deg=signature[3],
                        stars=target_stars,
                        last_accessed=time.time(),
                    )
                    cache_changed = True
                if cache_changed:
                    self._persist_entries_locked(
                        [
                            target.name
                            for target in targets
                            if self._latest_request.get(target.name)
                            == self._signature(target, fov_deg, magnitude_limit)
                        ]
                    )
        except (
            OSError,
            ValueError,
            TypeError,
            AttributeError,
            ImportError,
            KeyError,
            RuntimeError,
        ):
            logger.exception("Gaia chart query failed")
        finally:
            self._finish_requests(targets, fov_deg, magnitude_limit)

    @staticmethod
    def _select_stars(stars: Table, center: SkyCoord, radius_deg: float) -> Table:
        if len(stars) == 0:
            return Table(stars)
        coordinates = SkyCoord(stars["ra"], stars["dec"], unit=(u.deg, u.deg), frame="icrs")
        separations = np.asarray(coordinates.separation(center).to_value(u.deg), dtype=float)
        mask = separations <= radius_deg
        return Table(stars[mask])

    @staticmethod
    def _query_gaia_stars(
        centers: list[SkyCoord], radius_deg: float, magnitude_limit: float
    ) -> Table:
        """Query Gaia DR3 for all requested chart regions in one TAP request."""
        if not HAS_ASTROQUERY or GaiaClass is None:
            raise ImportError("astroquery.gaia is not available")

        cones = []
        for center in centers:
            center_ra, center_dec = GaiaQueryService._center_degrees(center)
            if not all(
                math.isfinite(value)
                for value in (center_ra, center_dec, radius_deg, magnitude_limit)
            ):
                raise ValueError("Gaia query coordinates and limits must be finite numbers")
            cones.append(
                "1 = CONTAINS("
                "POINT('ICRS', ra, dec), "
                f"CIRCLE('ICRS', {center_ra:.12f}, {center_dec:.12f}, {radius_deg:.12f})"
                ")"
            )

        query = f"""SELECT ra, dec, phot_g_mean_mag
FROM gaiadr3.gaia_source
WHERE phot_g_mean_mag < {magnitude_limit:.6f}
AND (
    {" OR ".join(cones)}
)"""
        logger.debug("Gaia query: %s", query)
        gaia = GaiaClass(gaia_tap_server=load_api_urls()["gaia"])
        job = gaia.launch_job_async(query, dump_to_file=False, verbose=False)
        results = job.get_results()
        if not isinstance(results, Table):
            raise TypeError("Gaia query did not return an Astropy Table")
        return results

    def _finish_requests(
        self, targets: list[_GaiaTarget], fov_deg: float, magnitude_limit: float
    ) -> None:
        with self._lock:
            for target in targets:
                signature = self._signature(target, fov_deg, magnitude_limit)
                event = self._inflight.pop((target.name, signature), None)
                if event is not None:
                    event.set()

    def _load_cache(self) -> dict[str, _CacheEntry]:
        connection = None
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(str(self.cache_path))
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, self.CACHE_SCHEMA_VERSION):
                connection.execute("DROP TABLE IF EXISTS gaia_star_cache")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS gaia_star_cache (
                    supernova_name TEXT PRIMARY KEY,
                    fov_deg REAL NOT NULL,
                    magnitude_limit REAL NOT NULL,
                    center_ra_deg REAL NOT NULL,
                    center_dec_deg REAL NOT NULL,
                    stars_json TEXT NOT NULL,
                    last_accessed REAL NOT NULL
                )"""
            )
            connection.execute(f"PRAGMA user_version = {self.CACHE_SCHEMA_VERSION}")
            expiration_time = time.time() - self.CACHE_MAX_AGE_SECONDS
            connection.execute(
                "DELETE FROM gaia_star_cache WHERE last_accessed < ?",
                (expiration_time,),
            )
            rows = connection.execute(
                """SELECT supernova_name, fov_deg, magnitude_limit,
                          center_ra_deg, center_dec_deg, stars_json, last_accessed
                   FROM gaia_star_cache"""
            ).fetchall()
            connection.commit()
        except (OSError, sqlite3.Error):
            logger.exception("Failed to load Gaia cache from %s", self.cache_path)
            return {}
        finally:
            if connection is not None:
                connection.close()

        entries = {}
        invalid_names = []
        for name, fov, magnitude_limit, ra, dec, stars_json, last_accessed in rows:
            try:
                signature_values = tuple(
                    float(value) for value in (fov, magnitude_limit, ra, dec)
                )
                last_accessed = float(last_accessed)
                if not all(math.isfinite(item) for item in (*signature_values, last_accessed)):
                    raise ValueError("Non-finite Gaia cache settings")
                stars = self._decode_stars(json.loads(stars_json))
                entries[name] = _CacheEntry(
                    fov_deg=signature_values[0],
                    magnitude_limit=signature_values[1],
                    center_ra_deg=signature_values[2],
                    center_dec_deg=signature_values[3],
                    stars=stars,
                    last_accessed=last_accessed,
                )
            except (json.JSONDecodeError, TypeError, ValueError):
                logger.warning("Ignoring invalid Gaia cache entry for %s", name)
                invalid_names.append(name)
        if invalid_names:
            self._delete_invalid_entries(invalid_names)
        return entries

    @staticmethod
    def _decode_stars(value) -> Table:
        if not isinstance(value, list):
            raise ValueError("Cached Gaia stars must be a list")
        rows = []
        for row in value:
            if not isinstance(row, list) or len(row) != 3:
                raise ValueError("Invalid cached Gaia star row")
            ra = float(row[0])
            dec = float(row[1])
            magnitude = math.nan if row[2] is None else float(row[2])
            if not math.isfinite(ra) or not math.isfinite(dec):
                raise ValueError("Invalid cached Gaia coordinates")
            rows.append((ra, dec, magnitude))
        return Table(
            rows=rows,
            names=("ra", "dec", "phot_g_mean_mag"),
            dtype=("f8", "f8", "f8"),
        )

    def _persist_entries_locked(self, names) -> None:
        connection = None
        try:
            connection = sqlite3.connect(str(self.cache_path))
            for name in set(names):
                entry = self._cache.get(name)
                if entry is None:
                    connection.execute(
                        "DELETE FROM gaia_star_cache WHERE supernova_name = ?", (name,)
                    )
                    continue
                stars_json = json.dumps(
                    self._encode_stars(entry.stars),
                    ensure_ascii=False,
                    allow_nan=False,
                    separators=(",", ":"),
                )
                connection.execute(
                    """INSERT INTO gaia_star_cache (
                           supernova_name, fov_deg, magnitude_limit,
                           center_ra_deg, center_dec_deg, stars_json, last_accessed
                       ) VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(supernova_name) DO UPDATE SET
                           fov_deg = excluded.fov_deg,
                           magnitude_limit = excluded.magnitude_limit,
                           center_ra_deg = excluded.center_ra_deg,
                           center_dec_deg = excluded.center_dec_deg,
                           stars_json = excluded.stars_json,
                           last_accessed = excluded.last_accessed""",
                    (
                        name,
                        entry.fov_deg,
                        entry.magnitude_limit,
                        entry.center_ra_deg,
                        entry.center_dec_deg,
                        stars_json,
                        entry.last_accessed,
                    ),
                )
            connection.commit()
        except (OSError, sqlite3.Error, TypeError, ValueError):
            logger.exception("Failed to save Gaia cache to %s", self.cache_path)
        finally:
            if connection is not None:
                connection.close()

    def _touch_entries_locked(self, names) -> None:
        accessed_at = time.time()
        names = set(names)
        for name in names:
            entry = self._cache.get(name)
            if entry is not None:
                entry.last_accessed = accessed_at
        if not names:
            return
        connection = None
        try:
            connection = sqlite3.connect(str(self.cache_path))
            connection.executemany(
                "UPDATE gaia_star_cache SET last_accessed = ? WHERE supernova_name = ?",
                [(accessed_at, name) for name in names],
            )
            connection.commit()
        except (OSError, sqlite3.Error):
            logger.exception("Failed to update Gaia cache access times")
        finally:
            if connection is not None:
                connection.close()

    def _delete_invalid_entries(self, names) -> None:
        connection = None
        try:
            connection = sqlite3.connect(str(self.cache_path))
            connection.executemany(
                "DELETE FROM gaia_star_cache WHERE supernova_name = ?",
                [(name,) for name in names],
            )
            connection.commit()
        except (OSError, sqlite3.Error):
            logger.exception("Failed to remove invalid Gaia cache entries")
        finally:
            if connection is not None:
                connection.close()

    @staticmethod
    def _encode_stars(stars: Table) -> list[list[Optional[float]]]:
        rows = []
        for star in stars:
            ra_value = GaiaQueryService._finite_float(star["ra"])
            dec_value = GaiaQueryService._finite_float(star["dec"])
            if ra_value is None or dec_value is None:
                continue
            rows.append(
                [
                    ra_value,
                    dec_value,
                    GaiaQueryService._finite_float(star["phot_g_mean_mag"]),
                ]
            )
        return rows

    @staticmethod
    def _finite_float(value) -> Optional[float]:
        try:
            converted = float(value)
        except (TypeError, ValueError):
            return None
        return converted if math.isfinite(converted) else None


_default_service = None
_default_service_lock = Lock()


def get_default_gaia_query_service() -> GaiaQueryService:
    """Return the shared service used by application searches and PDF charts."""
    global _default_service
    with _default_service_lock:
        if _default_service is None:
            _default_service = GaiaQueryService()
        return _default_service
