"""Tests for application filter initialization."""

import os
import sys
import tkinter as tk
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ui.initialization_builder import InitializationBuilder


class TestInitializationBuilder(unittest.TestCase):
    """Verify observation date/time defaults at startup."""

    def test_observation_date_time_use_current_local_datetime(self):
        interpreter = tk.Tcl()
        variables = {
            name: tk.StringVar(master=interpreter)
            for name in (
                "magnitude",
                "days_to_search",
                "observation_date",
                "observation_time",
                "observation_duration",
                "min_latitud",
                "site",
                "visibility_window",
                "results",
            )
        }
        app = SimpleNamespace(**variables)
        filters = SimpleNamespace(
            magnitude="17.5",
            days_to_search="30",
            observation_date=datetime(2000, 1, 1).date(),
            observation_time="01:00",
            observation_hours="6",
            min_latitude="",
            site="Sabadell",
            visibility_window_name=None,
        )
        current_local_time = datetime.now().astimezone().replace(
            year=2026, month=12, day=19, hour=22, minute=30, second=0, microsecond=0
        )

        with patch(
            "app.ui.initialization_builder.datetime"
        ) as datetime_mock, patch(
            "app.config.snconfig.load_visibility_windows", return_value={}
        ):
            datetime_mock.now.return_value = current_local_time
            InitializationBuilder(app, filters).set_initial_filter_values()

        self.assertEqual(
            app.observation_date.get(), current_local_time.strftime("%Y-%m-%d")
        )
        self.assertEqual(app.observation_time.get(), "22:30")


if __name__ == "__main__":
    unittest.main()
