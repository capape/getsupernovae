# getSupernovae

A small scientific utility and GUI to fetch and inspect recent supernova (SN) reports from the Rochester listings, compute basic visibility for configured observing sites, and export results (PDF). This repository contains a CustomTkinter GUI front-end (`getsupernovae.py`) and a shell wrapper (`getsupernovae.sh`).


**Purpose**
- Download the most recent supernova list, parse entries, and filter by magnitude/date.
- Compute visibility windows for configured sites using Astropy.
- Provide a lightweight GUI to inspect and export results.

**Requirements**
- Python 3.10+ (3.11 recommended)
- See `requirements.txt` for the Python packages used by the project.

Typical dependencies (listed in `requirements.txt`):
- beautifulsoup4
- lxml
- astropy
- reportlab
- customtkinter

Installation (recommended, inside a virtualenv):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the app (GUI):

```bash
python getsupernovae.py
# or use the included shell wrapper (ensure it is executable)
./getsupernovae.sh
```

To launch the script as an executable (including through a symlink on your `PATH`),
activate the virtualenv first so its Python interpreter and installed dependencies are used:

```bash
source .venv/bin/activate
getsupernovae.py
```

Galaxy search
- Select **Galaxies** in the discovery workspace to search galaxy catalogs using the shared observation date, start time, site, duration, visibility window, and minimum altitude.
- Filter by V-band apparent magnitude, major angular size, and broad morphology (spiral, elliptical, or irregular).
- The default source is the bundled OpenNGC catalog, so searches work offline. Enable **Search SIMBAD** to switch to the configured SIMBAD server or mirror; results are not merged across sources.
- OpenNGC host-galaxy lookup recognizes Messier designations for galaxies in the catalog, including `M33` and `Messier 33`.
- Galaxy results include magnitude, distance (Mpc), angular size, morphology, Hubble type, constellation, altitude, and transit time. The selected-galaxy inspector also shows million light-years and whether the distance came from a catalog measurement or a redshift estimate. Positive-redshift estimates use Hubble's law with H0 = 70 km/s/Mpc. Distance is sortable along with transit, constellation, altitude, and name.
- OpenNGC data is distributed under CC BY-SA 4.0; its attribution and license are included under `assets/data/openngc/`.

SkyChart
- On-demand SkyCharts use the selected equipment profile's FOV. The radius is half the rectangular frame's diagonal, and the Gaia magnitude limit is 21 through 15 arcmin, 19 through 30, 16.5 through 60, 16 through 90, and 15 above 90 arcmin. Exact boundaries use the limit for the lower FOV range.
- The SkyChart window has `+` and `-` zoom controls plus a `100%` reset button. Zoom uses the in-memory raster for responsiveness; resizing rerenders at the current zoom level.

Usage (CLI / quick checks)
- Running the script without a display will fail because it opens a Tk GUI. Use a system with an X server or run with a virtual frame buffer (e.g. `xvfb`) for headless testing.

Configuration
- The application loads two user-editable configuration files from your user config directory:
  - `sites.json` — defines observing sites and their coordinates/metadata.
  - `old_supernovae.txt` — newline-separated list of previously-known / ignored SN names.

- On Linux these files live in: `~/.config/getsupernovae/`.
- On macOS or Windows the application uses platform-appropriate user config directories (the code falls back to package defaults if missing).

Bootstrapping
- On first run the app will copy package-default configuration files into your user config directory if they do not exist. The default site included is `Sabadell`.

Editing configuration
- To add or modify observing sites, edit `~/.config/getsupernovae/sites.json`.
- To ignore or mark SN as old, edit `~/.config/getsupernovae/old_supernovae.txt` (one name per line).

Examples
- Quick example to install deps and run the GUI:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python getsupernovae.py
```

Testing
- Unit tests are provided under `tests/` and use `pytest`.

```bash
# from the package directory
pip install -r requirements.txt
pip install pytest
pytest -q
```

Test isolation note
- When running tests or CI, avoid letting test runs read/write the real user config (`~/.config/getsupernovae`). Two safe options:
  - **Set `GETSUPERNOVAE_CONFIG_DIR` in CI**: point this environment variable to a temporary directory so the application uses that path for config files during tests. Example in a CI job:

    ```bash
    export GETSUPERNOVAE_CONFIG_DIR="$CI_PROJECT_DIR/.getsupernovae_test_config"
    pytest -q
    ```

  - **Pass an explicit `path` to `SitesDialog` in tests**: the `SitesDialog` constructor accepts a `path` parameter so tests can provide a temporary `sites.json` file and avoid touching user config. Example in a pytest test:

    ```python
    from app.ui.sites_dialog import SitesDialog

    dlg = SitesDialog(root, sites={}, path=str(tmp_path / 'sites.json'))
    ```

Either approach ensures test runs are hermetic and do not overwrite or depend on a developer's real configuration.

Troubleshooting & Notes
- SSL: the current downloader uses the standard library; historically SSL verification was relaxed for some servers. If you see SSL errors, consider replacing the downloader with `requests` and enabling retries and proper certificate verification.
- GUI errors: if you get Tkinter callback errors, check that you are running the script with a supported Python version and that required packages are installed.
- Windows executable under Wine: an error such as `unimplemented function ucrtbase.dll.crealf` means the Wine-provided Universal C Runtime does not implement a function the executable needs. This is a Wine compatibility issue, not evidence that the executable is missing a bundled Python module. Try a newer Wine version or a Wine prefix configured with Microsoft's Visual C++ runtime (for example, using `winetricks vcrun2022`); compatibility is not guaranteed. For supported Windows execution, run the executable on Windows.
- If the app fails to find `sites.json` or `old_supernovae.txt`, it will create defaults in your user config directory. Inspect `~/.config/getsupernovae/` to see the generated files.

Contributing
- Bug reports and pull requests are welcome. Keep changes focused and add tests for parsing or visibility logic.

License
This project is licensed under the GNU General Public License v3.0.

Contact
- For questions about usage or to request features, open an issue in the repository.
