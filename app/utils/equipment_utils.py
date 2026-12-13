"""Equipment calculatio utils"""

import numpy as np

def _calculate_limiting_magnitude(
    aperture_mm=30,
    focal_length_mm=160,
    pixel_size_um=2.9,
    sensor_x=2169,
    sensor_y=3840,
    exposure_time=60,
    seeing=3.0,
    sky_magnitude=20.0,
    qe=0.70,
    transmission=0.80,
    read_noise=2.0,
    dark_current=0.0,
    filter_band="V",
    target_snr=5.0,
    aperture_factor=1.5
):
    """
    Calculate the limiting magnitude of a telescope-camera system.
    SNR is calculated using aperture photometry.
    aperture_factor: photometric aperture radius / PSF FWHM.
    """
    # Zero-magnitude star photon flux
    # V band: approximately 880 photons/s/cm²
    zero_flux = {
        "V": 880.0,
        "B": 630.0,
        "R": 1100.0
    }
    if filter_band not in zero_flux:
        raise ValueError("Available filters: V, B or R")
    # Geometry
    collecting_area_cm2 = np.pi * (aperture_mm / 10)**2 / 4
    image_scale = 206.265 * pixel_size_um / focal_length_mm
    fov_x = image_scale * sensor_x / 3600
    fov_y = image_scale * sensor_y / 3600
    # Optical resolution: Rayleigh criterion at 550 nm
    rayleigh = 138 / aperture_mm
    # Approximate PSF FWHM
    # Combination of atmospheric seeing and diffraction.
    diffraction_fwhm = (
        1.03 * 206265 * 550e-9 / (aperture_mm / 1000)
    )
    fwhm = np.sqrt(seeing**2 + diffraction_fwhm**2)
    # Zero-magnitude star electron rate
    zero_rate = (
        zero_flux[filter_band]
        * collecting_area_cm2
        * transmission
        * qe
    )
    # Photometric aperture area
    aperture_radius_arcsec = aperture_factor * fwhm
    n_pixels = np.pi * (aperture_radius_arcsec / image_scale)**2
    # Sky background electrons per pixel
    # Sky brightness is expressed per square arcsecond.
    sky_rate = zero_rate * 10**(-0.4 * sky_magnitude)
    sky_electrons_per_pixel = (
        sky_rate * image_scale**2 * exposure_time
    )

    # Background noise variance
    background_variance = n_pixels * (
        sky_electrons_per_pixel
        + read_noise**2
        + dark_current * exposure_time
    )
    # Solve the SNR equation:
    # SNR = N_star / sqrt(N_star + background_variance)
    snr = target_snr
    required_star_electrons = (
        snr**2
        + np.sqrt(
            snr**4 + 4 * snr**2 * background_variance
        )
    ) / 2
    # Limiting magnitude
    limiting_magnitude = -2.5 * np.log10(
        required_star_electrons / (zero_rate * exposure_time)
    )

    # Results
    print("\n--- RESULTS ---")
    print(f"Focal ratio: f/{focal_length_mm/aperture_mm:.2f}")
    print(f"Image scale: {image_scale:.3f} arcsec/pixel")
    print(f"Horizontal field of view: {fov_x:.3f} degrees")
    print(f"Vertical field of view: {fov_y:.3f} degrees")
    print(f"Rayleigh resolution: {rayleigh:.2f} arcsec")
    print(f"Estimated FWHM: {fwhm:.2f} arcsec")
    print(f"Pixels in aperture: {n_pixels:.2f}")
    print(
        f"Sky background electrons: "
        f"{n_pixels * sky_electrons_per_pixel:.1f}"
    )
    print(f"Required star electrons: {required_star_electrons:.1f}")
    print(f"Target SNR: {snr:.1f}")
    print(f"\nLIMITING MAGNITUDE: {limiting_magnitude:.2f}")
    return limiting_magnitude
