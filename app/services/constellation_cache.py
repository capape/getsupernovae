"""Persistent cache for resolved supernova constellations."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Dict, Optional

from app.config.snconfig import get_user_config_dir
from app.utils.logger import get_logger


class ConstellationCache:
    """Load and persist constellation names in the user's configuration directory."""

    DEFAULT_CACHE_NAME = "constellation_cache.json"

    def __init__(self, cache_path: Optional[Path] = None) -> None:
        self.cache_path = (
            cache_path
            if cache_path is not None
            else Path(get_user_config_dir()) / "cache" / self.DEFAULT_CACHE_NAME
        )
        self.logger = get_logger(__name__)
        self._constellations = self._load()
        self._dirty = False

    def get(self, supernova_name: str) -> Optional[str]:
        """Return a previously persisted constellation, if present."""
        return self._constellations.get(supernova_name)

    def remember(self, supernova_name: str, constellation: str) -> None:
        """Keep a resolved constellation in memory until the next save."""
        if self._constellations.get(supernova_name) == constellation:
            return

        self._constellations[supernova_name] = constellation
        self._dirty = True

    def save(self) -> None:
        """Atomically persist pending cache entries."""
        if not self._dirty:
            return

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
                json.dump(self._constellations, cache_file, indent=2, ensure_ascii=False)
            temporary_path.replace(self.cache_path)
        except (OSError, TypeError, ValueError):
            self.logger.exception("Failed to save constellation cache at %s", self.cache_path)
            return
        else:
            self._dirty = False
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    self.logger.exception("Failed to clean up temporary constellation cache")

    def _load(self) -> Dict[str, str]:
        try:
            with self.cache_path.open("r", encoding="utf-8") as cache_file:
                data = json.load(cache_file)
        except FileNotFoundError:
            return {}
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            self.logger.exception("Failed to load constellation cache from %s", self.cache_path)
            return {}

        if not isinstance(data, dict):
            self.logger.error("Invalid constellation cache format at %s", self.cache_path)
            return {}

        invalid_entries = [
            name
            for name, constellation in data.items()
            if not isinstance(name, str) or not isinstance(constellation, str)
        ]
        if invalid_entries:
            self.logger.warning(
                "Ignoring invalid entries in constellation cache at %s", self.cache_path
            )

        return {
            name: constellation
            for name, constellation in data.items()
            if isinstance(name, str) and isinstance(constellation, str)
        }
