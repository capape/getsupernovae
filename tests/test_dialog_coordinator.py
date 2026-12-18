import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock

# Ensure package imports work when this test is run directly.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.coordinators.dialog_coordinator import DialogCoordinator
from app.services.rochester_supernova import RochesterSupernova
from app.services.supernova_filter_service import SupernovaFilterService


def test_ignoring_supernova_updates_names_used_by_future_searches(tmp_path, monkeypatch):
    name = "SN 2026test"
    ignored_names = []
    selection_service = Mock()
    selection_service.select_and_sort_supernovae.return_value = []
    rochester = RochesterSupernova(
        old_supernovae=ignored_names,
        selection_service=selection_service,
    )
    visible_results = [SimpleNamespace(name=name)]
    filter_service = SupernovaFilterService()

    def refilter_results():
        visible_results[:] = filter_service.filter_by_exclusion_list(
            visible_results, rochester.old_supernovae
        )

    refilter = Mock(wraps=refilter_results)
    monkeypatch.setattr(
        "app.coordinators.dialog_coordinator.get_user_config_dir", lambda: str(tmp_path)
    )

    coordinator = DialogCoordinator(
        parent_window=Mock(),
        get_selected_supernova=lambda: SimpleNamespace(name=name),
        on_update_sites=Mock(),
        on_update_visibility_windows=Mock(),
        on_refilter=refilter,
        on_search_async=Mock(),
        on_show_info=Mock(),
        on_show_error=Mock(),
        on_get_current_site=Mock(),
        on_get_current_visibility_window=Mock(),
        get_combobox_site=Mock(),
        get_combobox_visibility=Mock(),
        old_supernovae=ignored_names,
    )

    coordinator.ignore_selected_supernova()
    rochester.select_and_sort_supernovae(
        SimpleNamespace(
            magnitude="20",
            observation_start=object(),
            observation_hours="1",
            from_date="2026-01-01",
            site=object(),
            min_latitude="0",
        ),
        [],
    )

    assert ignored_names == [name]
    assert visible_results == []
    refilter.assert_called_once_with()
    assert SupernovaFilterService().filter_by_exclusion_list(
        [SimpleNamespace(name=name)], rochester.old_supernovae
    ) == []
    assert selection_service.select_and_sort_supernovae.call_args.kwargs[
        "exclusion_list"
    ] is ignored_names
