# GetSupernovae

## Introduction

GetSupernovae is a desktop program that alerts you to recently discovered supernovae and tells you which ones you can observe from your observing location.

With it, you can:

- Download the latest supernova list and filter it by magnitude and date.
- Calculate when each supernova is visible from your observing locations.
- Search for galaxies suitable for an observing night based on date, location, duration, minimum altitude, magnitude, and size.
- Generate sky charts adapted to the field of view of your equipment.
- Export the results to a PDF file.

## Requirements and installation

You need a computer with Python 3.10 or later (3.11 recommended) and an internet connection to download the supernova list. Galaxy search works offline with the included catalog.

If you downloaded the [Windows executable](https://github.com/capape/getsupernovae/releases), simply open it and you can skip directly to “Getting started.” Otherwise, install the program as follows:

1. Download or clone the `https://github.com/capape/getsupernovae` repository and open a terminal inside the folder.
2. Create a virtual environment with `python -m venv .venv`.
3. Activate it. On Linux and macOS: `source .venv/bin/activate`. On Windows: `.venv\Scripts\activate`.
4. Install the dependencies with `pip install -r requirements.txt`.
5. Start the program with `python getsupernovae.py`. On Linux, you can also use `./getsupernovae.sh`.

The next time you want to use it, activate the virtual environment again (step 3) and run step 5.

On the first launch, the program creates its configuration files in your user folder (on Linux, `~/.config/getsupernovae/`). These include a default observing location, Sabadell.

## Getting started

When you open the program, you will see the **Discovery Space**, with three areas:

- **Filters** (on the left): define your observing night and search criteria here. They can be hidden with the “Hide filters” button.
- **Results** (in the center): the list of objects found.
- **Details** (on the right): data for the selected object, its visibility chart, and action buttons. The “Show details” button toggles between this view and the results list.

At the top, choose what to search for: **Supernovae** or **Galaxies**. The **Configuration** and **Dark mode** buttons are also available there.

![Main window](./img/supernova-home.png)

For your first search:

1. In “Observation setup,” click the date-and-time control to choose the **Observation date** and **Start time**, then set the **Observation hours**. The start time uses the 24-hour `HH:MM` format (for example, `22:30`), with minute choices in 5-minute increments.
2. Choose your **Site**. If your location is not listed, add it as explained below.
3. Choose the program **Language** (English, Spanish, or Catalan) if needed.
4. In “Supernova criteria,” enter the **Max. magnitude** and how many days back to search (**Search the previous n days**).
5. Click **Update search**.

The date-and-time control starts at the current local date and time each time the program launches. The list is populated with the supernovae found. Click one to view its data on the right.

## Feature guide

### Search for supernovae

1. Select **Supernovae** at the top.
2. Click the date-and-time control to set the date and start time in 24-hour `HH:MM` format. Adjust the observation duration in hours and choose the site.
3. Enter the **Max. magnitude** (only supernovae brighter than this value will be shown) and the previous days you want to query.
4. Optionally, enter the **Min. latitude** (minimum altitude above the horizon) and choose a **Visibility window**.
5. Click **Update search**.

![Supernova results](./img/supernova-results.png)

The program saves downloaded data. If you want the latest updates even if you already have recent data, click **Force download**. The list shows the date of the latest update.

Each results row shows the name, type, magnitude, date, observation time, host galaxy, constellation, and coordinates (RA and Dec). Click a column title to sort by that column.

### View supernova details

When you select a row, the panel on the right shows its type, magnitude, host galaxy, constellation, and coordinates. It also indicates whether it is visible during your observation and its maximum altitude, and draws its visibility chart.

![Supernova detail](./img/supernova-detail.png)

From that panel (**Actions** section), you can:

- **Open DSS image**: opens an image of the sky in that area in your browser.
- **Generate sky chart**: creates a star map around the supernova (see below).
- **Ignore selected SN**: adds it to the ignored-supernova list so it does not appear again.
- **Edit ignored SNe**: opens the ignored-supernova list for manual correction.

### Search for galaxies

1. Select **Galaxies** at the top. The date, time, site, duration, visibility, and minimum-altitude data are the same as those used for supernovae.
2. In “Galaxy criteria,” enter the minimum and maximum V magnitude, the minimum and maximum major axis (in arcminutes), and the **Morphology**: any, spiral, elliptical, or irregular.
3. Click **Search galaxies**.

![Galaxy home](./img/galaxy-home.png)

By default, the program uses the included OpenNGC catalog, which works offline. If you select **Search SIMBAD online**, the SIMBAD service is queried instead. Results from both sources are not mixed.

The results include magnitude, distance, size, morphology, Hubble type, constellation, altitude, and transit time (when the object is highest). You can sort by distance, transit, constellation, altitude, or name.

![Galaxy results](./img/galaxy-results.png)

### Add or change your observing location

1. Click the edit-icon button next to the **Site** dropdown.
2. Enter the site name, latitude and longitude in degrees, and altitude in meters. Latitude must be between -90 and 90, and longitude between -180 and 180.
3. Click **Add** or **Save**. To remove a site, select it and click **Delete**.

![Location edit](./img/location-edit.png)

### Visibility windows

A visibility window limits the region of the sky you are interested in, for example, the region not blocked by buildings on your terrace. It is defined by minimum and maximum altitude and minimum and maximum azimuth, all in degrees. To create one, click the edit button next to **Visibility window**. Each window has a name; if it already exists, the program asks whether you want to overwrite it.

![Visibility window edit](./img/visibility-window-edit.png)

### Sky charts

A sky chart is a star map centered on the object, sized to your equipment's field of view. To generate one:

1. Choose the **Equipment profile** (see the next section).
2. Select a result and click **Generate sky chart**.
3. In the chart window, zoom in or out with the **+** and **-** buttons, and return to the normal size with **100%**.

The chart uses stars from the Gaia catalog and requires an internet connection. If no stars are found for the object, the program tells you.

![Sky Chart](./img/skychart.png)

### Configuration and equipment profiles

The **Configuration** button opens a window with three tabs:

- **Equipment**: a profile combines a telescope and a camera. Enter the profile name, telescope name, aperture (mm), and focal length (mm), and the camera name, pixel size (µm), and sensor dimensions (in pixels). The program calculates and displays the field of view (FOV). Use **New**, **Add / Update profile**, and **Delete profile** to manage profiles.
- **PDF**: field size of the sky charts included in the PDF, in arcminutes (30 by default).
- **3rd Party APIs**: addresses of the external services queried by the program. Normally these do not need to be changed; the **Default** button restores the original value.

Click **Save** to save the changes or **Cancel** to discard them.

![Equipment profile configuration](./img/equipment-profile-configuration.png)

### Export results

The buttons at the bottom of the results list allow you to:

- **PDF**: generate a report with the results. If you select **With sky chart**, it includes a sky chart for each supernova. When finished, the program offers to open the file.
- **TXT**: export the results as text.
- **Visibility graph**: display the visibility of all supernovae in the list in a window.
- **Exit**: close the program.

#### PDF example

![Example pdf](./img/pdf-example.png)

You can download this [example generated PDF](./pdf-example.pdf).

#### Visibility graph example

![Visibility graph](./img/supernova-visibility.png)

### Language and dark mode

The **Language** dropdown changes the program language (English, Spanish, or Catalan). The **Dark mode** switch changes the interface colors, making it useful at night without losing night vision.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| The program does not open or fails at startup | Check that you are using Python 3.10 or later and that you have activated the virtual environment and installed the dependencies with `pip install -r requirements.txt`. The program requires a display, so it does not work on a server without a graphical environment. |
| “No results” appears | Increase the maximum magnitude, increase the previous days, reduce the minimum altitude, or choose a wider visibility window. Also check that the supernova is not in your ignored list. |
| “Search for supernovae first” appears | Click **Update search** before opening the visibility graph, PDF, or TXT. |
| The list does not show recent discoveries | Click **Force download** to obtain the data again. |
| Download or SSL certificate error | Check your internet connection. If the error continues, it may be due to the source server; try again later. |
| “The selected supernova has no coordinates” | This object cannot be shown in a DSS image or sky chart. Choose another one. |
| “No Gaia sources found for this supernova” | The sky chart for this object could not be drawn. Try another object or an equipment profile with a different field. |
| “No browser available” | Install or configure a web browser on your computer; the DSS image opens in it. |
| I cannot find my sites or ignored supernovae | The `sites.json` and `old_supernovae.txt` files are in the program configuration folder (on Linux, `~/.config/getsupernovae/`). If they are missing, the program recreates them with default values. |

If the problem is not listed here, open an issue on the project page: [github.com/capape/getsupernovae](https://github.com/capape/getsupernovae).

## Frequently asked questions

**Where do the supernova data come from?** They are downloaded from the Rochester Astronomy website (rochesterastronomy.org), which collects recent discoveries.

**Can I search for galaxies without internet?** Yes. The OpenNGC catalog is included with the program. You only need a connection if you enable SIMBAD search or generate sky charts.

**How is the distance to a galaxy calculated?** The measured catalog value is used when available. Otherwise, it is estimated from the redshift using a Hubble constant of 70 km/s/Mpc. The details panel indicates which case applies.

**What does it mean for a supernova to be “visible during this observation”?** It means that at the date, time, and duration you specified, the object is above the minimum altitude and within your visibility window.

**How do I stop seeing a supernova that does not interest me?** Select it and click **Ignore selected SN**. To undo this, use **Edit ignored SNe** and remove its name from the list.

**Can I use the program in another language?** Yes, from the **Language** dropdown: English, Spanish, or Catalan.

**What license does it use?** GetSupernovae is free software under the GPL-3.0 license. The OpenNGC catalog data are distributed under CC BY-SA 4.0.
