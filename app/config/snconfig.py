"""Configuration loading utilities for the Get Supernovae application.

This module provides functions to load configuration from various sources:
- Old supernova names from text files
- Observing sites from JSON files
- Visibility windows for observations
- Bootstrap configuration and directory management
"""

import json
import math
import os
import shutil
import sys
from collections import OrderedDict
from urllib.parse import urlsplit

import astropy.units as u
from astropy.coordinates import EarthLocation

from app.models.equipment_profile import EquipmentProfile
from app.config.ui_constants import NETWORK_CONSTANTS
from app.utils.logger import get_logger, log_exception

logger = get_logger(__name__)

# System font candidates for PDF generation (cross-platform)
SYSTEM_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
]

DEFAULT_API_URLS = {
    "rochester": "https://www.rochesterastronomy.org/snimages/snactive.html",
    "simbad": NETWORK_CONSTANTS.SIMBAD_QUERY_URL,
    "tns": NETWORK_CONSTANTS.TNS_OBJECT_URL,
    "gaia": "https://gea.esac.esa.int/",
}
DEFAULT_PDF_SETTINGS = {"sky_chart_fov_arcmin": 30.0}


def load_old_supernovae(path: str | None = None):
    """Load old supernova names from a file (one per line). If the file
    is missing, returns an empty list."""

    candidates = get_config_candidates(path, "old_supernovae.txt")

    for p in candidates:
        try:
            if not p:
                continue
            with open(p, "r", encoding="utf-8") as fh:
                lines = [l.strip() for l in fh if l.strip() and not l.strip().startswith("#")]
            return lines
        except (OSError, IOError, UnicodeDecodeError):
            continue

    return []


def load_sites(path: str | None = None):
    """Load observing sites from a JSON file and return an OrderedDict of
    name -> EarthLocation. If missing, return reasonable defaults."""
    defaults = OrderedDict(
        [
            ("Sabadell", {"lat": 41.55, "lon": 2.09, "height": 224}),
            ("Sant Quirze", {"lat": 41.32, "lon": 2.04, "height": 196}),
            ("Requena", {"lat": 39.45, "lon": -1.21, "height": 587}),
        ]
    )

    candidates = get_config_candidates(path, "sites.json")

    sites_conf = None
    for p in candidates:
        try:
            if not p:
                continue
            with open(p, "r", encoding="utf-8") as fh:
                sites_conf = json.load(fh)
            break
        except (OSError, IOError, json.JSONDecodeError, UnicodeDecodeError):
            sites_conf = None
            continue

    # Start with defaults and then overlay any user-provided sites so that
    # canonical defaults like 'Sabadell' remain available unless explicitly
    # overridden by the user. This avoids breaking tests or code that expects
    # the default sites to always be present.
    result = OrderedDict()
    try:
        for name, v in defaults.items():
            try:
                lat = float(v.get("lat", 0.0))
                lon = float(v.get("lon", 0.0))
                h = float(v.get("height", 0.0))
                result[name] = EarthLocation(lat=lat * u.deg, lon=lon * u.deg, height=h * u.m)  # type: ignore[operator]
            except (ValueError, TypeError, KeyError, AttributeError):
                continue

        if isinstance(sites_conf, dict):
            for name, v in sites_conf.items():
                try:
                    if isinstance(v, dict):
                        lat = float(v.get("lat", 0.0))
                        lon = float(v.get("lon", 0.0))
                        h = float(v.get("height", 0.0))
                    else:
                        lat = float(v.lat.value)
                        lon = float(v.lon.value)
                        h = float(v.height.value)
                    result[name] = EarthLocation(lat=lat * u.deg, lon=lon * u.deg, height=h * u.m)  # type: ignore[operator]
                except (ValueError, TypeError, KeyError, AttributeError):
                    continue
    except (ValueError, TypeError, KeyError, AttributeError):
        # On any unexpected error, fall back to defaults already populated.
        pass

    return result


def get_config_candidates(path: str | None, config_file: str):
    """Get list of candidate paths for config file."""
    candidates = []
    if path:
        candidates.append(path)
    config_path = get_user_config_dir()
    candidates.append(os.path.join(config_path, config_file))
    # Note: XDG_CONFIG_HOME support could be added here if needed
    return candidates


def load_visibility_windows(path: str | None = None):
    """Load visibility windows from config file."""
    defaults = {"Default": {"min_alt": 0.0, "max_alt": 90.0, "min_az": 0.0, "max_az": 360.0}}

    candidates = get_config_candidates(path, "visibility_windows.json")

    for p in candidates:
        try:
            if not p:
                continue
            with open(p, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                if isinstance(data, dict):
                    return data
        except (OSError, IOError, json.JSONDecodeError, UnicodeDecodeError):
            continue

    return defaults


def load_api_urls(path: str | None = None) -> dict[str, str]:
    """Load configured third-party API URLs, filling missing values with defaults."""
    urls = DEFAULT_API_URLS.copy()
    for candidate in get_config_candidates(path, "api_urls.json"):
        try:
            with open(candidate, "r", encoding="utf-8") as file:
                configured = json.load(file)
            if not isinstance(configured, dict):
                continue
            for name in urls:
                value = configured.get(name)
                if isinstance(value, str) and _is_http_url(value.strip()):
                    urls[name] = value.strip()
            return urls
        except (OSError, IOError, json.JSONDecodeError, UnicodeDecodeError):
            continue
    return urls


def save_api_urls(urls: dict[str, str], path: str | None = None) -> None:
    """Validate and persist third-party API URLs."""
    normalized = {}
    for name in DEFAULT_API_URLS:
        value = urls.get(name)
        if not isinstance(value, str) or not _is_http_url(value.strip()):
            raise ValueError(f"Invalid URL for {name}")
        normalized[name] = value.strip()

    config_path = path or os.path.join(get_user_config_dir(), "api_urls.json")
    os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(normalized, file, indent=2)


def load_equipment_profiles(path: str | None = None) -> list[EquipmentProfile]:
    """Load valid telescope-camera profiles from the user configuration."""
    for candidate in get_config_candidates(path, "equipment_profiles.json"):
        try:
            with open(candidate, "r", encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, list):
                raise ValueError("Equipment profiles must be stored as a list")
            if not all(isinstance(profile, dict) for profile in data):
                raise ValueError("Each equipment profile must be an object")
            profiles = [EquipmentProfile(**profile) for profile in data]
            names = [profile.name.casefold() for profile in profiles]
            if len(names) != len(set(names)):
                raise ValueError("Equipment profile names must be unique")
            return profiles
        except FileNotFoundError:
            continue
        except (
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ):
            log_exception(logger, f"Could not load equipment profiles from {candidate}")
            continue
    return []


def save_equipment_profiles(
    profiles: list[EquipmentProfile], path: str | None = None
) -> None:
    """Validate and persist telescope-camera profiles."""
    if not all(isinstance(profile, EquipmentProfile) for profile in profiles):
        raise ValueError("Equipment profiles must contain EquipmentProfile values")

    names = [profile.name.casefold() for profile in profiles]
    if len(names) != len(set(names)):
        raise ValueError("Equipment profile names must be unique")

    config_path = path or os.path.join(get_user_config_dir(), "equipment_profiles.json")
    os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as file:
        json.dump([profile.__dict__ for profile in profiles], file, indent=2)


def load_pdf_settings(path: str | None = None) -> dict[str, float]:
    """Load PDF settings, falling back to defaults for missing or invalid values."""
    for candidate in get_config_candidates(path, "pdf_settings.json"):
        try:
            with open(candidate, "r", encoding="utf-8") as file:
                configured = json.load(file)
            if not isinstance(configured, dict):
                continue
            fov_arcmin = configured.get(
                "sky_chart_fov_arcmin", DEFAULT_PDF_SETTINGS["sky_chart_fov_arcmin"]
            )
            if isinstance(fov_arcmin, bool):
                raise ValueError("SkyChart FOV must be a positive number")
            fov_arcmin = float(fov_arcmin)
            if not math.isfinite(fov_arcmin) or fov_arcmin <= 0:
                raise ValueError("SkyChart FOV must be a positive finite number")
            return {"sky_chart_fov_arcmin": fov_arcmin}
        except FileNotFoundError:
            continue
        except (
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ):
            log_exception(logger, f"Could not load PDF settings from {candidate}")
    return DEFAULT_PDF_SETTINGS.copy()


def save_pdf_settings(settings: dict, path: str | None = None) -> None:
    """Validate and persist PDF settings."""
    fov_arcmin = settings.get("sky_chart_fov_arcmin")
    if isinstance(fov_arcmin, bool):
        raise ValueError("SkyChart FOV must be a positive number")
    try:
        fov_arcmin = float(fov_arcmin)
    except (TypeError, ValueError) as error:
        raise ValueError("SkyChart FOV must be a positive finite number") from error
    if not math.isfinite(fov_arcmin) or fov_arcmin <= 0:
        raise ValueError("SkyChart FOV must be a positive finite number")

    config_path = path or os.path.join(get_user_config_dir(), "pdf_settings.json")
    os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as file:
        json.dump({"sky_chart_fov_arcmin": fov_arcmin}, file, indent=2)


def _is_http_url(value: str) -> bool:
    """Return whether a value is an absolute HTTP(S) URL."""
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        port = parsed.port
        return port is None or 0 < port < 65536
    except ValueError:
        return False


def get_user_config_dir():
    """Return the user config directory for getsupernovae.

    Respects XDG on Linux, uses macOS Application Support, or APPDATA on Windows.
    """
    # Allow overriding config dir via env var (useful for tests)
    env = os.environ.get("GETSUPERNOVAE_CONFIG_DIR")
    if env:
        return env
    # When running under pytest, prefer a workspace-local test config dir to
    # avoid reading or mutating the real user's config during automated tests.
    # Checking for the `pytest` module in sys.modules catches the test runner
    # during import/collection time as well as per-test execution.
    if "pytest" in sys.modules or "PYTEST_CURRENT_TEST" in os.environ:
        return os.path.join(os.getcwd(), ".getsupernovae_test_config")
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return os.path.join(xdg, "getsupernovae")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/getsupernovae")
    appdata = os.environ.get("APPDATA")
    if appdata:
        return os.path.join(appdata, "getsupernovae")
    return os.path.expanduser("~/.config/getsupernovae")


def bootstrap_config():
    """Create user config dir and write default config files if missing."""
    cfg = get_user_config_dir()
    try:
        os.makedirs(cfg, exist_ok=True)
    except OSError:
        return

    sites_path = os.path.join(cfg, "sites.json")
    old_path = os.path.join(cfg, "old_supernovae.txt")

    # default sites
    default_sites = {"Sabadell": {"lat": 41.55, "lon": 2.09, "height": 224}}

    # default old list
    default_old = []

    try:
        if not os.path.exists(sites_path):
            with open(sites_path, "w", encoding="utf-8") as fh:
                json.dump(default_sites, fh, indent=2)
    except (OSError, IOError):
        pass

    try:
        if not os.path.exists(old_path):
            with open(old_path, "w", encoding="utf-8") as fh:
                for name in default_old:
                    fh.write(name + "\n")
    except (OSError, IOError):
        pass


def load_user_prefs():
    """Load persisted UI prefs from user config dir, return {} on error."""
    try:
        cfg = get_user_config_dir()
        os.makedirs(cfg, exist_ok=True)
        p = os.path.join(cfg, "prefs.json")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                if isinstance(data, dict):
                    return data
    except (OSError, IOError, json.JSONDecodeError, UnicodeDecodeError):
        pass
    # fallback: try package-local prefs file
    try:
        p = os.path.join(os.path.dirname(__file__), "prefs.json")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                if isinstance(data, dict):
                    return data
    except (OSError, IOError, json.JSONDecodeError, UnicodeDecodeError):
        pass
    return {}


def save_user_prefs(prefs: dict):
    """Save prefs dict to user config dir; best-effort, ignore failures."""
    try:
        cfg = get_user_config_dir()
        os.makedirs(cfg, exist_ok=True)
        p = os.path.join(cfg, "prefs.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(prefs, fh, indent=2)
        return
    except (OSError, IOError, TypeError):
        pass
    # last resort: write next to module
    try:
        p = os.path.join(os.path.dirname(__file__), "prefs.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(prefs, fh, indent=2)
    except (OSError, IOError, TypeError):
        pass

    # default visibility windows
    default_visibility = {
        "Default": {"min_alt": 0.0, "max_alt": 90.0, "min_az": 0.0, "max_az": 360.0}
    }
    vis_path = os.path.join(cfg, "visibility_windows.json")
    try:
        if not os.path.exists(vis_path):
            with open(vis_path, "w", encoding="utf-8") as fh:
                json.dump(default_visibility, fh, indent=2)
    except (OSError, IOError, TypeError):
        pass

    # Ensure a bundled font exists in package fonts/ for deterministic embedding on export
    try:
        package_fonts = os.path.join(os.path.dirname(__file__), "fonts")
        os.makedirs(package_fonts, exist_ok=True)
        bundled = os.path.join(package_fonts, "DejaVuSans.ttf")
        if not os.path.exists(bundled):
            for sc in SYSTEM_FONT_CANDIDATES:
                try:
                    if sc and os.path.exists(sc):
                        shutil.copyfile(sc, bundled)
                        break
                except (OSError, IOError, shutil.Error):
                    continue
    except (OSError, IOError):
        pass
