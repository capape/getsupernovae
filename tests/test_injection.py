import os
import sys

# Ensure package imports work when running this test standalone
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.coordinators.search_coordinator import AsyncRochesterDownload
from app.services.rochester_supernova import RochesterSupernova
from getsupernovae import SupernovaCallBackData, sites


class DummyProvider:
    last_instance = None

    def __init__(self, timeout=None):
        DummyProvider.last_instance = self

    def fetch(self):
        # record that fetch was called and return empty parsed list
        return []


class ForceAwareProvider:
    last_instance = None

    def __init__(self, timeout=None, force_download=False):
        ForceAwareProvider.last_instance = self
        self.force_download = force_download

    def fetch(self):
        return []


class DummyReporter:
    pass


def test_async_uses_injected_provider():
    # minimal valid callback data
    e = SupernovaCallBackData(
        magnitude="20",
        observation_date="2025-01-01",
        observation_time="00:00",
        observation_hours="1",
        days_to_search="1",
        site=sites[list(sites.keys())[0]],
        min_latitude="0",
    )

    # Create RochesterSupernova for the async downloader
    rochester = RochesterSupernova(
        old_supernovae=set(),
        visibility_windows={},
        visibility_factory=None,
        provider_factory=DummyProvider,
        reporter=None,
    )

    # run downloader with dummy provider factory
    downloader = AsyncRochesterDownload(
        search_criteria=e,
        rochester_supernova=rochester,
        visibility_factory=None,
        provider_factory=DummyProvider,
        reporter=None,
        force_download=True,
    )
    # call run directly to avoid threading in tests
    downloader.run()

    assert DummyProvider.last_instance is not None
    # result should be list (empty) and raw_rows should be set to rows (also empty list)
    assert isinstance(downloader.result, list)
    assert hasattr(downloader, "dto_list")


def test_reporter_propagation_to_rochester():
    dr = DummyReporter()
    rs = RochesterSupernova(
        old_supernovae=set(),
        visibility_windows={},
        visibility_factory=None,
        provider_factory=None,
        reporter=dr,
    )
    assert getattr(rs, "reporter", None) is dr


def test_async_passes_force_download_to_provider_factory():
    e = SupernovaCallBackData(
        magnitude="20",
        observation_date="2025-01-01",
        observation_time="00:00",
        observation_hours="1",
        days_to_search="1",
        site=sites[list(sites.keys())[0]],
        min_latitude="0",
    )
    rochester = RochesterSupernova(
        old_supernovae=set(),
        visibility_windows={},
        visibility_factory=None,
        provider_factory=ForceAwareProvider,
        reporter=None,
    )
    downloader = AsyncRochesterDownload(
        search_criteria=e,
        rochester_supernova=rochester,
        provider_factory=ForceAwareProvider,
        force_download=True,
    )

    downloader.run()

    assert ForceAwareProvider.last_instance is not None
    assert ForceAwareProvider.last_instance.force_download is True
    assert downloader.result is not None
