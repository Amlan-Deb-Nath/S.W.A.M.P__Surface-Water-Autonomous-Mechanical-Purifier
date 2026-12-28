# Field & Bench Telemetry Datasets

All CSV logs are recorded by the ESP32 web dashboard ([s_w_a_m_p_frontend_v4.html](../src/esp32_cam/frontend/s_w_a_m_p_frontend_v4.html)) polling `GET /sensordata` at a nominal `1 Hz` (`SENSOR_INTERVAL = 1000 ms` on the Arduino Mega). Actual September median intervals are `1.00–1.02 s` with intermittent browser/Wi-Fi logging pauses.

> **Timezone note:** The `Timestamp` column is browser UTC (`toISOString()`), while `Time` is browser local wall-clock time (`toLocaleTimeString('en-GB')`, Bangladesh Standard Time, `UTC+06:00`).

---

## 1. Curated Raw Datasets (`data/raw/`)

Duplicate partial/prefix exports generated when clicking the dashboard's **Export** button mid-run (e.g., `sensor_data2.csv`, `sensor_data3.csv`, `sensor_data4a.csv`, and the 199-row prefix of the 17 Sep run) were excluded from `data/raw/` while keeping originals intact in the uncurated working folders.

| File | Date (Local) | Time Span (Local) | Records | Valid GPS Fixes | TDS Range (ppm) | Temp Range (°C) | `pH (INVALID)` Range | Field Context |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| [sensor_data_2026-09-10_run1.csv](raw/sensor_data_2026-09-10_run1.csv) | 2026-09-10 | `08:44:45–09:11:44` (27.0 min) | 1,405 | 1,366 | 102–109 | 30.4–31.2 | 8.07–8.44 | **Mixed manual + autonomous run** (mode transitions not logged), Jagannath Hall pond (`23.7292°N, 90.3936°E`) |
| [sensor_data_2026-09-10_run2.csv](raw/sensor_data_2026-09-10_run2.csv) | 2026-09-10 | `10:13:04–10:16:41` (3.6 min) | 180 | 180 | 113–115 | 31.3–31.6 | 8.50–8.66 | Mixed manual + autonomous follow-up run, Jagannath Hall pond; `2` trash items collected (unsatisfactory; followed by calibration & code updates) |
| [SWAMP_Telemetry_2026-09-17_stationary.csv](raw/SWAMP_Telemetry_2026-09-17_stationary.csv) | 2026-09-17 | `10:05:23–10:06:15` (0.9 min) | 50 | 50 | 124–126 | 31.1 | 7.65–8.30 | Stationary sensor check, Jagannath Hall pond |
| [SWAMP_Telemetry_2026-09-17_run.csv](raw/SWAMP_Telemetry_2026-09-17_run.csv) | 2026-09-17 | `12:18:52–12:22:39` (3.8 min) | 218 | 218 | 134–137 | 30.9–31.0 | 7.65–8.30 | **Fully autonomous moving run** (default dataset for `analysis/data_plotter.py`); `2` items collected (`3` more collected smoothly in a follow-up unlogged run after further calibration) |
| [sensor_data1234.csv](raw/sensor_data1234.csv) | 2026-08-27 | `14:42:37–14:51:57` | 281 | 281 | 140–149 | *(no Temp col)* | 6.40–7.09 | Earlier August float/telemetry test at Jagannath Hall pond |
| [sensor_data_on_obs_recording.csv](raw/sensor_data_on_obs_recording.csv) | 2026-08-27 | `14:57:27–15:01:09` | 111 | 98 | 141–149 | *(no Temp col)* | 3.70 | Earlier August UI/OBS recording session (13 `INVALID` GPS rows; pH flat at `3.70`) |
| [sensor_data (2).csv](<raw/sensor_data%20(2).csv>) | 2026-08-20 | `17:50:57–17:57:28` | 197 | 197 | 159–212 | *(no Temp col)* | 27.16–27.87 | Early bench/field test (`23.7250°N, 90.3921°E`, prior to pH offset adjustment) |
| [sensor_data (3).csv](<raw/sensor_data%20(3).csv>) | 2026-08-20 | `18:32:43–18:42:56` | 308 | 308 | 204–229 | *(no Temp col)* | 26.83–27.17 | Early pond test (`23.7292°N, 90.3932°E`, prior to pH offset adjustment) |
| [sensor_data.csv](raw/sensor_data.csv) | 2026-08-09 | `17:00:00–17:03:18` | 100 | 99 | -50–350 | *(no Temp col)* | 0.10–15.50 | Early sample/synthetic trajectory (`23.8103°N, 90.4125°E`, exact 2.000 s intervals; includes 1 out-of-range / `(0,0)` edge-case row) |

**September field totals (first four rows above):** `1,405 + 180 + 50 + 218 = 1,853` records (`1,366 + 180 + 50 + 218 = 1,814` with valid GPS fixes).

### Verified Timestamp Intervals & TDS Summary (September Runs)

Durations in the table above are **first-to-last CSV timestamp elapsed times**. Logging gaps account for the difference between elapsed time and record count at `1 Hz`:

| File | Elapsed (s / min) | Excess >1 Hz (s) | Median `dt` (s) | Mean `dt` (s) | Max gap (s) | Gaps `> 1.5 s` / `> 2.5 s` | TDS Mean ± SD (Range, ppm) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `sensor_data_2026-09-10_run1.csv` | `1,618.5 s` / `26.97 min` | `214.5 s` | `1.01` | `1.15` | `52.68` | `142` / `5` | `104.32 ± 1.20` (`7.00`) |
| `sensor_data_2026-09-10_run2.csv` | `217.8 s` / `3.63 min` | `38.8 s` | `1.01` | `1.22` | `35.85` | `3` / `1` | `114.42 ± 0.66` (`2.00`) |
| `SWAMP_Telemetry_2026-09-17_stationary.csv` | `51.5 s` / `0.86 min` | `2.5 s` | `1.02` | `1.05` | `2.49` | `1` / `0` | `125.04 ± 0.77` (`2.00`) |
| `SWAMP_Telemetry_2026-09-17_run.csv` | `227.7 s` / `3.80 min` | `10.7 s` | `1.00` | `1.05` | `9.72` | `3` / `1` | `134.94 ± 0.68` (`3.00`) |

> *Capture notes:* An `8 Sep` filmed run captured one bottle, `10 Sep run 2` collected `2` items (unsatisfactory), `17 Sep` first moving run collected `2` items, and a follow-up unlogged post-calibration run collected `3` items smoothly. Field notes separately describe four bottle captures as vision-guided autonomous events; event-level records do not establish whether these overlap with the other run tallies or the `8 Sep` filmed event, and manual totals and capture rate were not logged. No unique capture total is claimed.

---

## 2. Schema & Units

September CSVs (`SWAMP_Telemetry_2026-09-17_*.csv` and `sensor_data_2026-09-10_*.csv`) contain 10 columns:

| Column Index | Header (`09-17` / `09-10`) | Unit | Source | Notes |
| :---: | :--- | :--- | :--- | :--- |
| 0 | `Timestamp` | ISO-8601 UTC | Browser clock | Generated on receipt |
| 1 | `Time` | `HH:MM:SS` (`UTC+06:00`) | Browser clock | Local time |
| 2 | `Latitude` | Decimal degrees | u-blox NEO-6M | `"INVALID"` when no fix |
| 3 | `Longitude` | Decimal degrees | u-blox NEO-6M | `"INVALID"` when no fix |
| 4 | `Mag.Dir` / `Mag. Direction` | Cardinal (`N..NW`) | QMC5883L | Derived from `Mag.Angle` |
| 5 | `Mag.Angle` / `Mag. Angle` | Degrees (`0–359`) | QMC5883L | No hard-iron calibration |
| 6 | `Elev` / `Elevation` | Meters (`m`) | u-blox NEO-6M | `"INVALID"` when no fix |
| 7 | `pH (INVALID)` | pH (`0–14` nominal) | Analog pH probe (`A0`) | **INVALID** — raw values preserved for provenance, header renamed from `pH` to `pH (INVALID)`; recorded before the temporary debug offset was removed from `Sensor.ino` (and with the 17 Sep input pinned near `5 V`) |
| 8 | `TDS` | `ppm` | RBD-1717 / Gravity TDS (`A1`) | Temp-compensated cubic polynomial; uncalibrated against standard solution |
| 9 | `Temp` / `Temp (C)` | `°C` | DS18B20 (`D8`) | Falls back to `32.0 °C` if disconnected |

---

## 3. Reproducing the Plots

From the repository root:

```bash
# Headless export of all 10 standard diagnostic plots for the 17 Sep run:
python analysis/data_plotter.py --csv data/raw/SWAMP_Telemetry_2026-09-17_run.csv --export-dir assets/plots

# Interactive Tkinter GUI plotter:
python analysis/data_plotter.py
```

`analysis/data_plotter.py` filters out invalid GPS coordinates (`INVALID` or `(0.0, 0.0)`), out-of-range pH (`<0` or `>14`), negative TDS, and temperature outside `[-10, 100] °C`. Time-series plots (`Time vs pH`, `Time vs TDS`, `Time vs Temperature`) additionally apply a `|z| < 2.0` Z-score outlier filter before computing the plotted mean and `±1` standard deviation band.

> **Note on `assets/plots/`:** The two pH plots (`gps_vs_ph.png` and `time_vs_ph.png`) were removed from `assets/plots/` because the September pH values are **not valid measurements** (recorded before the temporary debug offset + random jitter was removed from `Sensor.ino`, and with the 17 Sep input pinned near `5 V`). All CSV headers in `data/raw/` have been renamed from `pH` to `pH (INVALID)` while preserving the raw logged values.
