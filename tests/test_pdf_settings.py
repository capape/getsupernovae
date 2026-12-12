import pytest

from app.config import snconfig


def test_pdf_skychart_fov_defaults_and_persists(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    monkeypatch.setattr(snconfig, "get_user_config_dir", lambda: str(config_dir))

    assert snconfig.load_pdf_settings() == {"sky_chart_fov_arcmin": 30.0}

    snconfig.save_pdf_settings({"sky_chart_fov_arcmin": 45.0})

    assert snconfig.load_pdf_settings() == {"sky_chart_fov_arcmin": 45.0}


@pytest.mark.parametrize("fov_arcmin", [0, -1, float("nan"), float("inf")])
def test_pdf_skychart_fov_rejects_non_positive_or_non_finite_values(
    fov_arcmin, tmp_path
):
    with pytest.raises(ValueError):
        snconfig.save_pdf_settings(
            {"sky_chart_fov_arcmin": fov_arcmin},
            path=str(tmp_path / "pdf_settings.json"),
        )
