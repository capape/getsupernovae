"""Profile supernova service tests and repeated constellation conversion."""

from __future__ import annotations

import argparse
import cProfile
import pstats
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Tuple

from astropy.coordinates import SkyCoord

ROOT = Path(__file__).resolve().parents[4]

sys.path.insert(0, str(ROOT))

from app.models.dto import SupernovaDTO
from app.models.snmodels import Visibility
from app.services.constellation_cache import ConstellationCache
from app.services.supernova_filter_service import SupernovaFilterService


def build_catalog(size: int) -> List[Tuple[SupernovaDTO, Visibility]]:
    """Create a deterministic catalog for repeated domain-model conversion."""
    catalog = []
    visibility = Visibility(visible=True)

    for index in range(size):
        ra = (index * 13.37) % 360
        dec = ((index * 7.31) % 160) - 80
        coordinates = SkyCoord(ra=ra, dec=dec, unit=("deg", "deg"), frame="icrs")
        catalog.append(
            (
                SupernovaDTO(name=f"SN{index:05d}", coordinates=coordinates),
                visibility,
            )
        )

    return catalog


def convert_repeatedly(
    service: SupernovaFilterService,
    catalog: List[Tuple[SupernovaDTO, Visibility]],
    iterations: int,
) -> None:
    for _ in range(iterations):
        service.convert_to_domain_models(catalog)


def save_and_report(
    profile: cProfile.Profile | None, output_path: Path, title: str
) -> None:
    if profile is not None:
        profile.dump_stats(str(output_path))
    stats = pstats.Stats(str(output_path))
    function_profiles = stats.get_stats_profile().func_profiles
    print(f"\n{title}: {output_path}")
    stats.sort_stats("cumulative").print_stats(
        r"/app/services/supernova_(filter|selection)_service\.py"
    )

    constellation_calls = sum(
        int(function_profile.ncalls.split("/")[-1])
        for name, function_profile in function_profiles.items()
        if name == "get_constellation"
        and function_profile.file_name.endswith("sky_coordinate.py")
    )
    print(f"SkyCoord.get_constellation calls: {constellation_calls}")


def profile_tests(output_dir: Path) -> None:
    profile_path = output_dir / "service-tests.prof"
    command = [
        sys.executable,
        "-m",
        "cProfile",
        "-o",
        str(profile_path),
        "-m",
        "pytest",
        "-q",
        "tests/test_supernova_selection_service.py",
        "tests/test_supernova_filter_service.py",
    ]
    subprocess.run(command, cwd=ROOT, check=True)
    save_and_report(None, profile_path, "Focused service test profile")


def profile_conversion_workload(
    output_dir: Path, catalog_size: int, warm_iterations: int
) -> None:
    catalog = build_catalog(catalog_size)
    with tempfile.TemporaryDirectory(prefix="getsupernovae-profilerun-") as cache_dir:
        cache = ConstellationCache(Path(cache_dir) / "constellation_cache.json")
        service = SupernovaFilterService(constellation_cache=cache)

        cold_profile = cProfile.Profile()
        cold_profile.runcall(service.convert_to_domain_models, catalog)
        save_and_report(
            cold_profile, output_dir / "constellation-cold.prof", "Cold conversion"
        )

        warm_profile = cProfile.Profile()
        warm_profile.runcall(convert_repeatedly, service, catalog, warm_iterations)
        save_and_report(
            warm_profile,
            output_dir / "constellation-warm.prof",
            f"Warm conversion ({warm_iterations} iterations)",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/tmp/getsupernovae-profilerun"),
        help="Directory for cProfile artifacts (default: /tmp/getsupernovae-profilerun)",
    )
    parser.add_argument("--catalog-size", type=int, default=30)
    parser.add_argument("--warm-iterations", type=int, default=3)
    args = parser.parse_args()

    if args.catalog_size < 1 or args.warm_iterations < 1:
        parser.error("--catalog-size and --warm-iterations must be positive")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    profile_tests(args.output_dir)
    profile_conversion_workload(args.output_dir, args.catalog_size, args.warm_iterations)


if __name__ == "__main__":
    main()
