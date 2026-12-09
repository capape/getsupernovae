from unittest.mock import Mock, patch

from app.config.ui_constants import THEME_COLORS, UI_STRINGS
from app.coordinators.theme_coordinator import ThemeCoordinator


def test_apply_theme_updates_customtkinter_and_retained_tree_styles():
    dark_mode = {"enabled": True}
    tree = Mock()
    tree.get_children.return_value = []
    root = Mock()
    persist = Mock()
    coordinator = ThemeCoordinator(
        root_window=root,
        get_results_tree=lambda: tree,
        get_supernova_data=lambda: {},
        get_dark_mode=lambda: dark_mode["enabled"],
        on_persist_prefs=persist,
    )

    with patch("app.coordinators.theme_coordinator.ctk.set_appearance_mode") as set_appearance, patch(
        "app.coordinators.theme_coordinator.ttk.Style"
    ):
        coordinator.apply_theme()
        dark_mode["enabled"] = False
        coordinator.apply_theme()

    assert [call.args[0] for call in set_appearance.call_args_list] == ["dark", "light"]
    tree.tag_configure.assert_any_call(
        UI_STRINGS.TAG_EVEN_ROW,
        background=THEME_COLORS.DARK_EVEN_ROW,
        foreground=THEME_COLORS.DARK_FG,
    )
    tree.tag_configure.assert_any_call(
        UI_STRINGS.TAG_EVEN_ROW,
        background=THEME_COLORS.LIGHT_EVEN_ROW,
        foreground=THEME_COLORS.LIGHT_FG,
    )
    assert persist.call_count == 2
