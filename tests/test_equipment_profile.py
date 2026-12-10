"""Tests for equipment profile validation, FOV calculation, and persistence."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.config.snconfig import load_equipment_profiles, save_equipment_profiles
from app.models.equipment_profile import EquipmentProfile


class TestEquipmentProfile(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp_dir.name) / "equipment_profiles.json")
        self.config_dir = patch.dict(
            os.environ, {"GETSUPERNOVAE_CONFIG_DIR": self.temp_dir.name}
        )
        self.config_dir.start()

    def tearDown(self):
        self.config_dir.stop()
        self.temp_dir.cleanup()

    def test_field_of_view_uses_camera_sensor_and_telescope_focal_length(self):
        profile = EquipmentProfile(
            name="Imaging",
            telescope_name="Scope",
            aperture_mm=200,
            focal_length_mm=800,
            camera_name="Camera",
            pixel_size_um=3.76,
            sensor_width_px=6000,
            sensor_height_px=4000,
        )

        width, height = profile.field_of_view_degrees()

        self.assertAlmostEqual(width, 1.616, places=3)
        self.assertAlmostEqual(height, 1.077, places=3)

    def test_profile_requires_positive_optical_and_sensor_dimensions(self):
        with self.assertRaisesRegex(ValueError, "Focal length"):
            EquipmentProfile(
                name="Invalid",
                telescope_name="Scope",
                aperture_mm=200,
                focal_length_mm=0,
                camera_name="Camera",
                pixel_size_um=3.76,
                sensor_width_px=6000,
                sensor_height_px=4000,
            )

    def test_profiles_round_trip_through_user_configuration(self):
        profile = EquipmentProfile(
            name="Imaging",
            telescope_name="Scope",
            aperture_mm=200,
            focal_length_mm=800,
            camera_name="Camera",
            pixel_size_um=3.76,
            sensor_width_px=6000,
            sensor_height_px=4000,
        )

        save_equipment_profiles([profile], self.path)

        self.assertEqual(load_equipment_profiles(self.path), [profile])

    def test_save_rejects_case_insensitive_duplicate_profile_names(self):
        profile = EquipmentProfile(
            name="Imaging",
            telescope_name="Scope",
            aperture_mm=200,
            focal_length_mm=800,
            camera_name="Camera",
            pixel_size_um=3.76,
            sensor_width_px=6000,
            sensor_height_px=4000,
        )
        duplicate = EquipmentProfile(
            name="imaging",
            telescope_name="Scope 2",
            aperture_mm=300,
            focal_length_mm=1000,
            camera_name="Camera 2",
            pixel_size_um=3.8,
            sensor_width_px=4000,
            sensor_height_px=3000,
        )

        with self.assertRaisesRegex(ValueError, "unique"):
            save_equipment_profiles([profile, duplicate], self.path)


if __name__ == "__main__":
    unittest.main()
