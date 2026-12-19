import os
import sys
from unittest.mock import Mock, call

# Ensure package imports work when this test is run directly.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.coordinators.language_coordinator import LanguageCoordinator


def create_coordinator():
    return LanguageCoordinator(
        root_window=Mock(),
        get_langvar=Mock(),
        get_filter_panel_manager=Mock(),
        get_results_panel_manager=Mock(),
        get_toolbar_manager=Mock(),
        get_widgets=Mock(),
        on_configure_tree_styling=Mock(),
        on_apply_theme=Mock(),
        on_update_visibility_ui=Mock(),
    )


def test_refresh_toolbar_button_labels_uses_configure():
    coordinator = create_coordinator()
    ignore_button = Mock(spec=["configure"])
    edit_button = Mock(spec=["configure"])

    coordinator._refresh_toolbar_button_labels(
        {
            "ignore_selected_button": ignore_button,
            "edit_old_button": edit_button,
        }
    )

    ignore_button.configure.assert_called_once_with(text="Ignore selected SN")
    edit_button.configure.assert_called_once_with(text="Edit Ignored SN")


def test_refresh_action_button_labels_uses_configure():
    coordinator = create_coordinator()
    buttons = {
        key: Mock(spec=["configure"])
        for key in ("pdfButton", "txtButton", "searchButton", "exit_button")
    }

    coordinator._refresh_action_button_labels(buttons)

    assert buttons["pdfButton"].configure.call_args_list == [call(text="PDF")]
    assert buttons["txtButton"].configure.call_args_list == [call(text="TXT")]
    assert buttons["searchButton"].configure.call_args_list == [call(text="Refresh Search")]
    assert buttons["exit_button"].configure.call_args_list == [call(text="Exit")]
