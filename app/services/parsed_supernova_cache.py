"""Persistent cache for parsed Rochester supernova records."""

from __future__ import annotations

import hashlib
import json
import tempfile
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import astropy.units as u
from astropy.coordinates import SkyCoord

from app.models.dto import SupernovaDTO
from app.utils.logger import get_logger


class ParsedSupernovaCache:
    """Cache parsed DTOs by the SHA-256 digest of their source HTML."""

    SCHEMA_VERSION = 2

    def __init__(self, source_path: Path) -> None:
        self.cache_path = source_path.with_name(f"{source_path.name}.parsed.json")
        self.logger = get_logger(__name__)

    def load(
        self, source_digest: str, link_base_url: str
    ) -> Optional[List[SupernovaDTO]]:
        """Return DTOs for this exact source file, or None when no valid cache exists."""
        try:
            with self.cache_path.open("r", encoding="utf-8") as cache_file:
                cached_data = json.load(cache_file)
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            self.logger.exception("Failed to load parsed supernova cache from %s", self.cache_path)
            return None

        if (
            not isinstance(cached_data, dict)
            or cached_data.get("schema_version") != self.SCHEMA_VERSION
            or cached_data.get("source_digest") != source_digest
            or cached_data.get("link_base_url") != link_base_url
        ):
            return None

        records = cached_data.get("supernovae")
        if not isinstance(records, list):
            self.logger.warning("Invalid parsed supernova cache format at %s", self.cache_path)
            return None

        try:
            return [self._decode_record(record) for record in records]
        except (KeyError, TypeError, ValueError):
            self.logger.exception("Invalid parsed supernova cache at %s", self.cache_path)
            return None

    def save(
        self,
        source_digest: str,
        supernovae: List[SupernovaDTO],
        link_base_url: str,
    ) -> None:
        """Atomically persist DTOs alongside their source-content digest."""
        cached_data = {
            "schema_version": self.SCHEMA_VERSION,
            "source_digest": source_digest,
            "link_base_url": link_base_url,
            "supernovae": [self._encode_record(supernova) for supernova in supernovae],
        }
        temporary_path = None
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.cache_path.parent,
                prefix=f".{self.cache_path.name}.",
                delete=False,
            ) as cache_file:
                temporary_path = Path(cache_file.name)
                json.dump(cached_data, cache_file, indent=2, ensure_ascii=False)
            temporary_path.replace(self.cache_path)
        except (OSError, TypeError, ValueError):
            self.logger.exception("Failed to save parsed supernova cache at %s", self.cache_path)
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    self.logger.exception("Failed to clean up temporary parsed supernova cache")

    @staticmethod
    def digest(source: bytes) -> str:
        """Return a stable digest for raw source bytes."""
        return hashlib.sha256(source).hexdigest()

    @staticmethod
    def _encode_record(supernova: SupernovaDTO) -> Dict[str, Any]:
        coordinates = None
        if supernova.coordinates is not None:
            coordinates = [
                float(supernova.coordinates.ra.deg),
                float(supernova.coordinates.dec.deg),
            ]

        return {
            "name": supernova.name,
            "last_observed_date": supernova.last_observed_date,
            "last_observed_date_obj": (
                supernova.last_observed_date_obj.isoformat()
                if supernova.last_observed_date_obj is not None
                else None
            ),
            "mag": supernova.mag,
            "host": supernova.host,
            "ra": supernova.ra,
            "decl": supernova.decl,
            "link": supernova.link,
            "coordinates": coordinates,
            "first_observed": supernova.first_observed,
            "max_magnitude": supernova.max_magnitude,
            "max_magnitude_date": supernova.max_magnitude_date,
            "type": supernova.type,
            "max_magnitude_date_obj": (
                supernova.max_magnitude_date_obj.isoformat()
                if supernova.max_magnitude_date_obj is not None
                else None
            ),
            "first_observed_obj": (
                supernova.first_observed_obj.isoformat()
                if supernova.first_observed_obj is not None
                else None
            ),
        }

    @staticmethod
    def _decode_record(record: Any) -> SupernovaDTO:
        if not isinstance(record, dict):
            raise TypeError("Parsed supernova cache record must be an object")

        coordinates_data = record.get("coordinates")
        coordinates = None
        if coordinates_data is not None:
            if (
                not isinstance(coordinates_data, list)
                or len(coordinates_data) != 2
                or not all(isinstance(value, (int, float)) for value in coordinates_data)
            ):
                raise ValueError("Invalid coordinates in parsed supernova cache")
            coordinates = SkyCoord(
                ra=coordinates_data[0],
                dec=coordinates_data[1],
                unit=(u.deg, u.deg),
                frame="icrs",
            )

        return SupernovaDTO(
            name=record["name"],
            last_observed_date=record.get("last_observed_date"),
            last_observed_date_obj=ParsedSupernovaCache._decode_date(
                record.get("last_observed_date_obj")
            ),
            mag=record.get("mag"),
            host=record.get("host"),
            ra=record.get("ra"),
            decl=record.get("decl"),
            link=record.get("link"),
            coordinates=coordinates,
            first_observed=record.get("first_observed"),
            max_magnitude=record.get("max_magnitude"),
            max_magnitude_date=record.get("max_magnitude_date"),
            type=record.get("type"),
            max_magnitude_date_obj=ParsedSupernovaCache._decode_date(
                record.get("max_magnitude_date_obj")
            ),
            first_observed_obj=ParsedSupernovaCache._decode_date(
                record.get("first_observed_obj")
            ),
        )

    @staticmethod
    def _decode_date(value: Any) -> Optional[date]:
        if value is None:
            return None
        if not isinstance(value, str):
            raise TypeError("Parsed supernova cache date must be a string")
        return date.fromisoformat(value)
