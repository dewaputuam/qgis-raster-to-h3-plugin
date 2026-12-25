# Raster to H3 Converter — QGIS Plugin

Convert raster data into **Uber H3 hexagonal grids** directly inside QGIS, with an optimized engine, real-time logging, and multi-resolution hierarchy aggregation.

![Version](https://img.shields.io/badge/version-1.9-blue)
![QGIS](https://img.shields.io/badge/QGIS-3.x-green)
![Python](https://img.shields.io/badge/Python-3.x-yellow)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## Features

### Core Conversion
- Convert any raster layer loaded in QGIS into H3 hexagonal polygons
- Select H3 resolution level (0–15) with a slider
- Choose output type: **Geometry** (full hexagon polygon) or **Centroid** (point)
- NoData pixels are automatically skipped — only valid data cells are processed
- Export output as **GeoJSON**, **CSV**, or directly to **PostgreSQL**

### Optimized Engine (v1.3)
- **5-stage chunked-vectorized pipeline** with per-stage timing in the log
- NumPy-based NoData pre-filtering before the H3 loop — significantly reduces computation on sparse rasters
- Vectorized CSV export using pandas (replaces slow row-by-row iteration)
- Progress feedback at every processing stage — no more "stuck at 100%" ambiguity

### Hazard Package for the SIK Dashboard (v1.4)
- Turns a hazard raster into **one small file** (`.sik-h3.gz`) that the SIK dashboard imports
- Each cell gets the class (Rendah / Sedang / Tinggi) that covers **most of it**; a tie goes to the higher class
- Large cells where the class is uniform, small cells along class borders
- Carries its source, date, class bounds and the SHA-256 of the raster

### Results of the SIK Dashboard (v1.5)
- Opens a result file (`.sik-hasil.gz`) of Analisis Detail or Analisis gabungan with the colours and legend of the dashboard
- All layers go into **one GeoPackage** beside the file; sources, method and caveats are kept in the metadata of every layer
- Nothing is sent or fetched: the plugin only reads the file you downloaded

### Look (v1.6)
- All windows share the look of the SIK dashboard (`tampilan_sik.py`)
- **Light and dark mode**: they follow the theme of QGIS until you press the moon/sun button in the header; the choice is remembered (v1.7)
- **Indonesian and English**: the ID | EN buttons in the header change every window and the menu at once; the choice is remembered (v1.7). The texts are in `bahasa.py`; layer names and method texts from the dashboard stay as they are
- One **SIK button in the toolbar** opens the same functions as the *Plugins › Raster to H3* menu
- Typeface: Inter, SIL Open Font License (`gambar/LICENSE-Inter-OFL.txt`)

### Hierarchy Builder
- Aggregate child-level H3 hexagons up to any parent resolution
- Supported statistics: `mean`, `median`, `sum`, `min`, `max`, `std`, `count`, `skewness`, `majority`
- Stores child H3 indices and values per parent for traceability
- Outputs result as GeoJSON with parent-level hexagons

### UI & Usability
- Built-in **Help Panel** with full H3 resolution reference table (level 0–15) including approximate cell area
- **Dynamic time estimation** — updates as you move the H3 level slider, based on valid pixel count
- Valid pixel count and NoData summary shown in metadata panel
- Auto-naming of output files based on input raster name and H3 level
- All activity logged to `~/h3_conversion.log`
- Automatic dependency installation via `pip` on first run

---

## H3 Resolution Reference

| Level | Avg Cell Area | Typical Use |
|-------|--------------|-------------|
| 0 | ~4,357,449 km² | Global/continental |
| 3 | ~12,393 km² | Country-level |
| 5 | ~252 km² | Regional |
| 7 | ~5.16 km² | City district |
| 8 | ~0.74 km² | Neighborhood ✓ |
| 9 | ~0.10 km² | Block level ✓ |
| 10 | ~0.015 km² | Building level ✓ |
| 11 | ~0.002 km² | Parcel level |
| 15 | ~0.0000009 km² | Ultra fine |

> Levels 8–10 are recommended for most geospatial analysis use cases.

---

## Installation

### Option 1 — Manual (copy to QGIS plugins folder)

**macOS:**
```bash
git clone https://github.com/dewaputuam/qgis-raster-to-h3-plugin.git
cp -r qgis-raster-to-h3-plugin ~/Library/Application\ Support/QGIS/QGIS3/profiles/default/python/plugins/raster_to_h3_plugin
```

**Windows:**
```
git clone https://github.com/dewaputuam/qgis-raster-to-h3-plugin.git
xcopy qgis-raster-to-h3-plugin %APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\raster_to_h3_plugin /E /I
```

**Linux:**
```bash
git clone https://github.com/dewaputuam/qgis-raster-to-h3-plugin.git
cp -r qgis-raster-to-h3-plugin ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/raster_to_h3_plugin
```

### Option 2 — QGIS Plugin Manager
1. Open QGIS → **Plugins** → **Manage and Install Plugins**
2. Go to **Install from ZIP** tab
3. Download the ZIP from this repository and install

After installing, enable the plugin from the Plugins menu — it will appear in the toolbar.

---

## Dependencies

The plugin will attempt to auto-install missing dependencies on first run via `pip`. You can also install them manually:

```bash
pip install h3 geopandas rasterio shapely pyproj pandas requests scipy psycopg2
```

Both h3 version 3 and version 4 work.

---

## Usage

### Basic Conversion
1. Load a raster layer into QGIS
2. Open the plugin from **Plugins → Raster to H3 Converter**
3. Select your raster layer and output folder
4. Set H3 resolution level using the slider (refer to the Help Panel on the right)
5. Choose output format: GeoJSON or CSV
6. Click **Convert** — the result will be added to QGIS canvas automatically

### PostgreSQL Export
1. Check **Export to PostgreSQL** in the dialog
2. Fill in host, port, database, user, password, and table name
3. The plugin uses upsert — safe to re-run without duplicating data

### Hierarchy Builder
1. After conversion, click **Open Hierarchy Builder**
2. Select the output GeoJSON as input
3. Choose target parent resolution and aggregation method
4. Run — the aggregated layer will be saved and added to canvas

### Hazard Package (SIK)
1. Open **Paket Bahaya SIK (H3)** from the plugin menu
2. Choose the raster and band, the hazard type, and a name, source and date for the model
3. Set the class rules: which values are not exposed, and where Sedang and Tinggi begin
4. Keep the suggested resolutions unless there is a reason to change them, and choose where to save the file
5. Run. The window lists the hectares per class in the grid and in the raster side by side
6. In the dashboard: **Kelola Data › Sumber Data › Model Data Bahaya › Atur › Impor paket H3** (needs a "bidang" account)

Good to know:
- The raster must have a coordinate system. If it comes in several tiles, build a virtual raster first (**Raster › Miscellaneous › Build Virtual Raster**).
- On smooth rasters the class areas barely change; on very noisy ones the majority rule can shift them by a few per cent. Check the two columns of hectares.
- Thin gaps between large and small cells on the map are only in the drawing; no point falls between cells.

### Opening Dashboard Results (SIK)
1. In the dashboard, log in and open **Analisis Detail** or **Analisis gabungan**
2. Open a download window (for example **Demografi Terdampak › Unduh** or **Kapasitas › PKD › Indeks prioritas › Unduh**) and choose **Hasil lengkap untuk QGIS**
3. In QGIS: **Plugins › Raster to H3 › Buka Hasil SIK…** and choose the `.sik-hasil.gz` file
4. A layer group appears, with the priority index (or the exposed population) switched on. Turn the other layers on as needed

Good to know:
- The GeoPackage is a normal file: it opens in other GIS software and keeps its colours in QGIS. An existing GeoPackage is never overwritten; the next one gets a number.
- The priority index is **not** the official KRB risk index. It uses the PKD score of the desa as capacity, because the dashboard has no IKD or IKM.
- Population figures are estimates from building footprints.

### Tests
```bash
python -m unittest discover -s test
```
The tests that need QGIS are skipped when it is not installed.

---

## Changelog

### v1.9 (2026-12-25)
- Hazard packages of the 0-1 index of BNPB InaRISK: the value 0 is outside the hazard zone, no longer class Low (same rule as the dashboard)

### v1.8 (2026-12-22)
- Fixed: a hazard package named "1.4" as the version that made it; it now names the installed version

### v1.7 (2026-12-22)
- Two languages, Indonesian and English, with ID | EN buttons in the header of every window
- Light/dark button in the header of every window; the choice is remembered
- Fixed: rasters in degrees showed a pixel size of 0.00 m and always got level 15 as advice; pixel size and cell area are now measured on the ground
- Fixed: the colour palette of the hierarchy window was ignored, and more than 5 classes repeated the first colours

### v1.6 (2026-12-22)
- Every window has the look of the SIK dashboard: logo, colours, cards, Inter typeface; dark when QGIS is dark
- SIK icon in the Plugins menu, the plugin manager and on one toolbar button with all functions
- Windows scroll on small screens; the wheel no longer changes values by accident

### v1.5 (2026-12-22)
- New menu **Buka Hasil SIK…**: opens a result file of the SIK dashboard as coloured layers in one GeoPackage

### v1.4 (2026-12-22)
- New window **Paket Bahaya SIK (H3)**: hazard raster to a package for the SIK dashboard
- Works with h3 version 4 as well as version 3; v1.3 failed with version 4, which `pip` installs today
- New hierarchy method `majority` (a tie goes to the higher value)
- The plugin loads even when a library is missing, so it can offer to install it

### v1.3 (2025-02-12)
- Optimized chunked-vectorized engine with 5-stage pipeline and per-stage timing
- NoData-aware processing using NumPy pre-filtering
- PostgreSQL export with upsert support
- Help panel with full H3 resolution reference table (level 0–15)
- Dynamic time estimation based on valid pixel count and H3 level
- Progress feedback at every stage — no more ambiguous "stuck at 100%"
- Vectorized CSV export (replaced slow iterrows loop)
- Cleaned up duplicate imports and global variable risks

### v1.2
- Hierarchy builder for aggregating child H3 values to parent resolution
- Added statistical methods: mean, median, sum, min, max, std, count, skewness
- Child H3 index/value tracking per parent hexagon

### v1.0
- Initial release
- Real-time progress tracking and logging
- Toggle between geometry (polygon) and centroid output
- Auto-naming based on input raster and H3 level
- Automated pip-based dependency installation

---

## Credits

Developed by **Dewa Putu Adikarma Mandala**
AI-assisted by **ChatGPT (GPT-4o)** and **Claude (Anthropic)**

---

## License

MIT License — free to use, modify, and distribute with attribution.
