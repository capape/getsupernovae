"""Asynchronous orchestration for galaxy catalog searches."""

from threading import Thread
from typing import Callable, List, Optional

from app.models.galaxy import Galaxy, GalaxySearchCriteria
from app.services.galaxy_search_service import GalaxySearchService
from app.utils.logger import get_logger, log_exception

logger = get_logger(__name__)


class GalaxySearchCoordinator:
    """Run galaxy searches off the UI thread and report results on the UI thread."""

    def __init__(
        self,
        service: GalaxySearchService,
        on_results_updated: Callable[[Optional[List[Galaxy]], str], None],
        on_progress_start: Callable[[], None],
        on_progress_end: Callable[[], None],
        on_search_state_change: Callable[[bool], None],
        after_callback: Callable[[int, Callable], object],
    ) -> None:
        self.service = service
        self.on_results_updated = on_results_updated
        self.on_progress_start = on_progress_start
        self.on_progress_end = on_progress_end
        self.on_search_state_change = on_search_state_change
        self.after_callback = after_callback
        self._thread: Optional[Thread] = None
        self._results: Optional[List[Galaxy]] = None
        self._error_text = ""

    def search_async(self, criteria: GalaxySearchCriteria) -> bool:
        """Start a search unless a previous galaxy request is still running."""
        if self._thread is not None and self._thread.is_alive():
            return False

        self.on_progress_start()
        self.on_search_state_change(True)
        self._results = None
        self._error_text = ""
        self._thread = Thread(target=self._run_search, args=(criteria,), daemon=True)
        try:
            self._thread.start()
        except RuntimeError as error:
            log_exception(logger, f"Failed to start galaxy search: {error}")
            self.on_progress_end()
            self.on_search_state_change(False)
            self.on_results_updated(None, str(error))
            return False
        self._monitor_thread()
        return True

    def _run_search(self, criteria: GalaxySearchCriteria) -> None:
        try:
            self._results = self.service.search(criteria)
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError) as error:
            log_exception(logger, f"Galaxy search failed: {error}")
            self._error_text = str(error)

    def _monitor_thread(self) -> None:
        """Poll completion from the UI thread, matching Tk's thread-safety needs."""
        thread = self._thread
        if thread is None:
            return
        if thread.is_alive():
            self.after_callback(100, self._monitor_thread)
            return
        self._finish_search(self._results, self._error_text)

    def _finish_search(self, results: Optional[List[Galaxy]], error_text: str) -> None:
        try:
            self.on_results_updated(results, error_text)
        finally:
            self.on_progress_end()
            self.on_search_state_change(False)
