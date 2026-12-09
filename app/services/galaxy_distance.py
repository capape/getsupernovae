"""Distance conversions and redshift estimates for galaxy catalog entries."""

from math import isfinite
from typing import Optional, Tuple

SPEED_OF_LIGHT_KM_S = 299792.458
HUBBLE_CONSTANT_KM_S_MPC = 70.0
MPC_TO_MLY = 3.2615637771674337


def catalog_distance_to_mpc(
    distance: Optional[float], unit: Optional[str]
) -> Optional[float]:
    """Convert supported SIMBAD distance units to Mpc, rejecting invalid values."""
    if distance is None or not isfinite(distance) or distance <= 0 or not unit:
        return None
    scale_to_mpc = {
        "pc": 1e-6,
        "kpc": 1e-3,
        "mpc": 1.0,
    }.get(unit.strip().lower())
    if scale_to_mpc is None:
        return None
    return distance * scale_to_mpc


def redshift_distance_mpc(redshift: Optional[float]) -> Optional[float]:
    """Estimate low-redshift distance with Hubble's law (H0 = 70 km/s/Mpc)."""
    if redshift is None or not isfinite(redshift) or redshift <= 0:
        return None
    return redshift * SPEED_OF_LIGHT_KM_S / HUBBLE_CONSTANT_KM_S_MPC


def resolve_distance_mpc(
    catalog_distance: Optional[float],
    catalog_unit: Optional[str],
    redshift: Optional[float],
) -> Tuple[Optional[float], Optional[str]]:
    """Prefer a valid catalog measurement, then estimate from positive redshift."""
    distance_mpc = catalog_distance_to_mpc(catalog_distance, catalog_unit)
    if distance_mpc is not None:
        return distance_mpc, "catalog"
    distance_mpc = redshift_distance_mpc(redshift)
    if distance_mpc is not None:
        return distance_mpc, "redshift"
    return None, None


def distance_mpc_to_mly(distance_mpc: float) -> float:
    """Convert megaparsecs to million light-years."""
    return distance_mpc * MPC_TO_MLY
