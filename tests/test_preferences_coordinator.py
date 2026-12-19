"""Tests for preferences application to search filters."""

import os
import sys
import tkinter as tk
import unittest
from unittest.mock import Mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.coordinators.preferences_coordinator import PreferencesCoordinator
from app.state.app_state import AppState, SearchState


class TestPreferencesCoordinator(unittest.TestCase):
    """Verify startup preserves current observation date/time defaults."""

    def test_saved_date_time_are_not_restored_but_duration_is(self):
        interpreter = tk.Tcl()
        variables = {
            "observation_date": tk.StringVar(
                master=interpreter, value="2026-12-19"
            ),
            "observation_time": tk.StringVar(master=interpreter, value="22:30"),
            "observation_duration": tk.StringVar(master=interpreter, value="6"),
        }
        state = AppState(
            search=SearchState(
                observation_date="2000-01-01",
                observation_time="01:00",
                observation_duration="8",
            )
        )
        coordinator = PreferencesCoordinator(
            state_manager=Mock(),
            preferences_manager=Mock(),
            get_initializing_flag=Mock(return_value=True),
            get_tk_variables=lambda: variables,
            get_sites=Mock(return_value={}),
            get_visibility_windows=Mock(return_value={}),
            get_filter_panel_manager=Mock(return_value=None),
            get_language_coordinator=Mock(return_value=None),
            get_theme_coordinator=Mock(return_value=None),
        )

        coordinator._apply_search_state(state)

        self.assertEqual(variables["observation_date"].get(), "2026-12-19")
        self.assertEqual(variables["observation_time"].get(), "22:30")
        self.assertEqual(state.search.observation_date, "2026-12-19")
        self.assertEqual(state.search.observation_time, "22:30")
        self.assertEqual(variables["observation_duration"].get(), "8")


if __name__ == "__main__":
    unittest.main()
