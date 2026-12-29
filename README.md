# S.W.A.M.P. — Surface Water Autonomous Mechanical Purifier

**S.W.A.M.P.** is a low-cost, twin-hull autonomous surface catamaran built to skim floating solid debris from calm urban ponds while logging georeferenced water-parameter telemetry. Built in Dhaka for **BDT 25,860 (USD 209) for the boat, excluding the laptop** (**BDT 28,755 / USD 232** including transport, printing, and meals) using hot-wire-cut Styrofoam hulls sheathed in fiberglass epoxy, laser-cut acrylic paddle wheels, an Arduino Mega 2560 navigation controller, an ESP32-S3-EYE Wi-Fi camera hub, and a shore-laptop YOLOv8n detector, the tested prototype logged **1,853** field records across four September 2026 trials on Jagannath Hall pond and demonstrated vision-guided steering plus floating-trash captures (one filmed bottle capture, and field notes reporting four autonomous-mode captures; overlap unrecorded, no unique total or capture rate claimed).

![S.W.A.M.P. v5.0 prototype operating on Jagannath Hall pond](assets/swamp_prototype_pond.jpg)
*S.W.A.M.P. v5.0 field prototype on Jagannath Hall pond (University of Dhaka, September 2026), showing the fiberglass-coated catamaran hulls, laser-cut acrylic paddle wheels, fixed wire-mesh bow guide fences, submerged collection bin, plywood electronics enclosure, and top-mounted camera shroud.*

---

## Background, Purpose, and Scope

Urban lakes and ponds in Dhaka accumulate floating plastics, polythene, and organic litter persistently while leaving no continuous spatial record of water condition (see [DATA_README.md](data/DATA_README.md) and [BUILD_AND_OPERATION.md](docs/BUILD_AND_OPERATION.md)). Commercial examples can be substantially more expensive (e.g., the vendor website listed the remote-controlled RanMarine WasteShark from EUR 23,500 as of Nov. 7, 2026), well beyond typical local budgets.

In this project, **"purifier"** refers strictly to **mechanical removal of macroscopic floating solid debris** into a passive `~31 L` submerged wire-mesh hopper (`458 x 203 x 333 mm`), paired with **georeferenced surface-water sensing** (`TDS`, `temperature`, and uncalibrated `pH`). **This prototype does not perform chemical filtration, dissolved-pollutant removal, pathogen disinfection, or drinking-water treatment.** It is designed for calm, shallow inland ponds (`>= 0.25 m` water depth) within `2.4 GHz` Wi-Fi range of a shore laptop.

---

## System at a Glance

| Parameter | Value and Unit | Basis | Source |
| :--- | :--- | :--- | :--- |
| **Overall envelope (`L x H x W`)** | `937.6 x 487.6 x 808.5 mm` (STEP collapsed); `907 x 491 x 807 mm` (paper Fig. 2 drawing) | Verified STEP export (`Swamp_Assem_5.0.step`, collapsed) vs. open-wing orthographic view | [CAD_INDEX.md](hardware/cad/CAD_INDEX.md) |
| **Hull dimensions (each)** | `650 x 147 x 130 mm` (profile); `490 mm` center spacing | CAD hull profile / layout | [CAD_INDEX.md](hardware/cad/CAD_INDEX.md) |
| **Collection bin envelope** | `458 x 203 x 333 mm` (`~31 L`), floor `~150 mm` below WL | CAD `trash_box.SLDPRT` & hydrostatic layout (`7.2 kg`) | [CAD_INDEX.md](hardware/cad/CAD_INDEX.md) |
| **Measured mass & draft** | `7.2 kg` measured mass; `82 mm` draft, `48 mm` freeboard (`49%` immersed) | CAD-predicted hydrostatics (in-water draft check pending) | SolidWorks hull-section integration |
| **Max buoyancy & payload margin** | `14.6 kg` full immersion; `~2.8 kg` payload (`2.78 kg` unrounded; `~2.7 kg` from rounded `48 mm` / `6.7 mm/kg`) to `30 mm` freeboard | CAD-predicted (`6.7 → 6.5 mm/kg` sinkage taper) | SolidWorks hull-section integration |
| **Hydrostatic stability (model)** | `KB = 53 mm`, `I_T/V = 1.27 m`, `I_L/V = 0.56 m`; `GM_T >= 0.93 m` (`KG <= 0.39 m`); `~15°` one-hull lift heel (`99%` immersed) | CAD-predicted under conservative `KG` bound & independent-float heel | SolidWorks hull-section integration |
| **Propulsion** | `2x` `12 V` `300 RPM` DC gear motors; `260 mm` dia. `10`-blade wheels (`103 mm` width × `76 mm` radial height); axle `29 mm` above WL (`~101 mm` tip, `~25 mm` inner edge submerged) | Component rating & CAD layout at `7.2 kg` WL | [CAD_INDEX.md](hardware/cad/CAD_INDEX.md), [ELECTRICAL.md](hardware/electrical/ELECTRICAL.md) |
| **Power supply** | `3S` `3300 mAh` LiPo (`11.1 V` nom. / `12.6 V` full, `~36.6 Wh`) + `12 V -> 5 V` `3 A` UBEC; separate `10,000 mAh` `20 W` power bank (ESP32) | Pond setup (`3300 mAh 3S 30C` pack in [ELECTRICAL.md](hardware/electrical/ELECTRICAL.md)) | [ELECTRICAL.md](hardware/electrical/ELECTRICAL.md) |
| **Controllers & radio** | Arduino Mega 2560 R3 + ESP32-S3-EYE (`Wi-Fi AP 192.168.4.1`) | Firmware verified (`115200` baud `Serial1` via LLC) | [SWAMP_Master.ino](src/arduino_mega/SWAMP_Master/SWAMP_Master.ino), [ModifedWebServer.ino](src/esp32_cam/ModifedWebServer/ModifedWebServer.ino) |
| **Navigation & water sensors** | u-blox NEO-6M GPS (`2.5 m` CEP rating), QMC5883L (`0x0D`), DS18B20 (`±0.5 °C`), analog TDS (`0–1000 ppm`) & pH (`0–14`) | Component ratings & firmware config | [ELECTRICAL.md](hardware/electrical/ELECTRICAL.md) |
| **Median trial ground speed** | `0.18 m/s` (moving records, 10 Sep run 1) | Measured from field GPS log (`Froude ~ 0.07`) | [sensor_data_2026-09-10_run1.csv](data/raw/sensor_data_2026-09-10_run1.csv) |
| **Field telemetry logged** | `1,853` records (`1,814` valid GPS fixes) across 4 Sep runs | Measured CSV logs | [DATA_README.md](data/DATA_README.md) |
| **Build cost (boat) / full ledger** | `25,860 BDT` (`USD 209` for the boat, excl. laptop); `28,755 BDT` (`USD 232` incl. transport, printing & meals) | Project expense ledger (`124 BDT/USD`, excl. labor) | [Cost & Affordability](#cost-and-affordability) |

---

## How One Operating Cycle Works

```mermaid
flowchart LR
    UI["Web Browser UI\n(192.168.4.1)"] <-->|"HTTP GET /action, /sensordata\nMJPEG :81/stream"| ESP["ESP32-S3-EYE\nWi-Fi AP: S.W.A.M.P_BOT\nModifedWebServer.ino"]
    AI["Shore Laptop AI Brain\nYOLOv8n (best.pt)\nswamp_brain.py"] <-->|"HTTP GET /capture & /action\nPOST localhost:5051/pause"| ESP
    ESP <-->|"UART Serial1 @ 115200 baud\nvia 3.3V<->5V BSS138 LLC"| MEGA["Arduino Mega 2560\nSWAMP_Master.ino"]
    GPS["GY-NEO-6M GPS\n(Serial2 9600)"] --> MEGA
    COMP["QMC5883L Compass\n(I2C 0x0D)"] --> MEGA
    WQ["DS18B20 (D8), pH (A0), TDS (A1)"] --> MEGA
    MEGA -->|"PWM D2..D5"| DRV["2x BTS7960 H-Bridges\n(12V Motor Rail)"]
    DRV --> MOT["2x 12V 300RPM Motors\nOutboard Paddle Wheels"]
```

### Material, Power, and Control Paths

1. **Material path (debris & water):** As the catamaran moves forward, floating debris enters between the angled bow wire-mesh fences (`fixed` on the built prototype; modeled as servo wings in CAD), passes through the `343 mm` inter-hull channel beneath the electronics enclosure, and settles inside the submerged `31 L` wire-mesh bin (`trash_box`). Water drains freely through the mesh while submerged probes (`DS18B20`, `pH`, `TDS`) continuously contact water at the bow. At the end of a sortie, the operator lifts or pulls the bin along its drawer-slide rails (`Fix Part`) to empty collected waste manually.
2. **Power path:** At the pond, switching the **manual** SPST main toggle closes the `3S` `3300 mAh` LiPo circuit through an inline `10–20 A` blade fuse. Unregulated `~12 V` feeds the `VCC` rails of both BTS7960 motor drivers directly, while a `12 V -> 5 V` (`3 A`) UBEC supplies regulated `5 V` to the Arduino Mega 2560, BTS7960 logic, LLC HV rail, and water probes. The Mega's `3.3 V` pin supplies the QMC5883L magnetometer and LLC LV rail. The **ESP32-S3-EYE** is powered separately by a **`10,000 mAh` `20 W` USB power bank** (sharing a common ground with the Mega/LLC for UART).
3. **Control path (autonomous, timed, remotely commanded, and manual):**
   - **Startup (manual):** Power on the boat, place it in the pond, connect the shore laptop to `S.W.A.M.P_BOT`, and open `http://192.168.4.1/`.
   - **Coverage setup (remotely commanded):** Operator enters four GPS corners (`A`, `B`, `C`, `D`) in the browser UI (`SET_A:lat,lon` ... `SET_D:lat,lon`) and toggles **Autonomous Hover** (`AUTO`) and **Live Sensor Fetch** (`start_sensor`).
   - **Autonomous GPS sweep (autonomous + timed):** `PathPlanner.ino` generates a boustrophedon (lawnmower) grid at `2.0 m` strip spacing (`STRIP_WIDTH_M = 2.0`, max `200` waypoints). `Autonomous.ino` compares Haversine bearing against a 5-sample circular-mean compass reading. If heading error `> ±10°`, it drives a timed turn burst (`80`, `150`, or `220 ms` at `35` PWM), stops for a `180 ms` motor-off magnetic settle (`ROTATE_SETTLE_MS`), and re-reads the compass; otherwise it drives forward at `50` PWM until within `2.0 m` (`WAYPOINT_RADIUS_METERS`) of the waypoint.
   - **Vision-guided waste approach (autonomous + timed):** When `swamp_brain.py` detects class `0` (`Trash`, `conf >= 0.40`) on the `320 px` inference stream, commands are chosen over the last three frames: a stop needs two votes, but a movement needs only one if it leads. When vision commits, it sends `PAUSE_AUTO` (preserving `current_waypoint`), sets `SPEED:20` for turns or `SPEED:40` for center approach, executes a physics-timed turn (`t = (angle/360) * 3.0 * 0.50`, min `0.05 s`), and clears the vote buffer. When `3` consecutive frames have no target, it sends `RESUME_AUTO`.
   - **Manual override & stop (remotely commanded + timed):** Toggling **Manual Override** in the browser sends `POST http://localhost:5051/pause` to silence `swamp_brain.py` and sends `MANUAL` to halt autonomy. Pressing `STOP` triggers an `8`-step non-blocking `320 ms` PWM ramp-down (`initSmoothStop()` / `tickSmoothStop()`).

| ![Paddle wheel and hull detail on pond](assets/swamp_paddle_wheel_detail.jpg) | ![SolidWorks Swamp Assem 5.0 isometric view](assets/cad_assembly_iso.png) |
| :---: | :---: |
| *Outboard 260 mm laser-cut acrylic paddle wheel, printed hub, fiberglass hull skin, and bow water probes.* | *SolidWorks 2025 assembly (`Swamp Assem 5.0 .SLDASM`, wings open; collapsed envelope `937.6 x 487.6 x 808.5 mm`).* |

![Exploded CAD view of Swamp Assem 5.0 with component key](assets/cad_exploded_keyed.png)
*Exploded SolidWorks 2025 view (`Swamp Assem 5.0 .SLDASM`) mapping all 10 major structural and mechanical subassemblies; note that item 1 (`Guide Assem`) is modeled with MG995 servos in CAD whereas the tested prototype used fixed wire-mesh fences.*

---

## Mechanical, Electrical, and Software Design

- **Mechanical (`hardware/cad/`):** Styrofoam blocks hot-wire cut from CNC plywood templates and laminated with fiberglass epoxy replaced a quoted `BDT 14,000` 3D-printed shell. Outboard paddle wheels (3D-printed hub + laser-cut `3 mm` acrylic discs/blades) avoid propeller entanglement in floating plastic film and weeds. A passive `31 L` ornament-display wire-mesh bin on cabinet drawer slides eliminates conveyor complexity. See [CAD_INDEX.md](hardware/cad/CAD_INDEX.md) for all native files, verified STEP (`Swamp_Assem_5.0.step`), STLs, and PDF drawings.
- **Electrical (`hardware/electrical/`):** Dual BTS7960 H-bridges handle motor current while keeping logic isolated at `5 V`; a BSS138 bidirectional logic-level converter bridges the `5 V` Mega `Serial1` (`D18/D19`) and `3.3 V` ESP32-S3 (`GPIO 21/47`) at `115200` baud. See [ELECTRICAL.md](hardware/electrical/ELECTRICAL.md) and [wiring_diagram.png](hardware/electrical/wiring_diagram.png).
- **Software (`src/`):**
  - **Arduino Mega firmware** ([SWAMP_Master.ino](src/arduino_mega/SWAMP_Master/SWAMP_Master.ino), [Motorcontrol.ino](src/arduino_mega/SWAMP_Master/Motorcontrol.ino), [Autonomous.ino](src/arduino_mega/SWAMP_Master/Autonomous.ino), [PathPlanner.ino](src/arduino_mega/SWAMP_Master/PathPlanner.ino), [Sensor.ino](src/arduino_mega/SWAMP_Master/Sensor.ino)).
  - **ESP32-S3-EYE web server & stream** ([ModifedWebServer.ino](src/esp32_cam/ModifedWebServer/ModifedWebServer.ino), [app_httpd.cpp](src/esp32_cam/ModifedWebServer/app_httpd.cpp), [s_w_a_m_p_frontend_v4.html](src/esp32_cam/frontend/s_w_a_m_p_frontend_v4.html)). Note: `camera_index.h` contains the gzipped UI from [decoded.html](src/esp32_cam/frontend/decoded.html); `s_w_a_m_p_frontend_v4.html` is the formatted standalone source.
  - **Shore-laptop AI & launcher** ([swamp_brain.py](src/ai_brain/swamp_brain.py), [launcher.py](src/ai_brain/launcher.py), custom weights [best.pt](src/ai_brain/best.pt)).

### Hardware–Software Interface

| Input or Trigger | Code Location | Output or Actuator | Physical Result |
| :--- | :--- | :--- | :--- |
| Browser D-pad (`FWD`/`REV`/`LEFT`/`RIGHT`) + slider (`20–80`) | `app_httpd.cpp` `action_handler()` → `SWAMP_Master.ino` `loop()` → `Motorcontrol.ino` | `L_LPWM/L_RPWM` (`D2/D3`), `R_LPWM/R_RPWM` (`D4/D5`) | Differential rotation of left/right 12 V paddle wheels at `motorSpeed` PWM |
| Browser `STOP` button | `SWAMP_Master.ino` (`cmd == "STOP"`) → `initSmoothStop()` / `tickSmoothStop()` | 8-step PWM ramp (`SMOOTH_STEPS=8`, `40 ms`/step) | `320 ms` non-blocking deceleration to zero without blocking `Serial2` GPS |
| 4 GPS corners (`SET_A..D:lat,lon`) + `AUTO` | `PathPlanner.ino` `generateCoveragePath()` → `Autonomous.ino` `runAutonomousStep()` | Waypoints `wp_lat[]`/`wp_lon[]`; `turnLeft/Right()` (`35` PWM) or `moveForward()` (`50` PWM) | Lawnmower sweeps (`2.0 m` strips, `2.0 m` arrival radius, `±10°` heading band) |
| ESP32 OV2640 frame (`320x240` QVGA) + YOLOv8 `best.pt` (`conf >= 0.40`) | `swamp_brain.py` `FrameGrabber` → `ZONE_PARAMS` (`17%/34%/66%/83%`) → `action_handler` | `PAUSE_AUTO`/`RESUME_AUTO`, `SPEED:20` or `40`, `ai_left`/`ai_right`/`ai_fwd`/`ai_stop` | Steers catamaran toward floating trash centroid; pauses and resumes GPS grid |
| `Live Sensor Fetch` toggle (`START_SENSOR`) | `SWAMP_Master.ino` (`SENSOR_INTERVAL = 1000 ms`) → `Sensor.ino` `readAndSendSensors()` | `DATA:lat,lon,dir,angle,elev,pH,TDS,temp` → `/sensordata` | Logs `1 Hz` telemetry row to browser table and CSV export |

### Implemented Fault Behavior & Calibration Notes

- **Wi-Fi loss in manual or vision mode (`SWAMP_Master.ino` / `Motorcontrol.ino` / `ModifedWebServer.ino`):** Neither the Arduino Mega nor the ESP32-S3 implements a Wi-Fi-disconnect or command-timeout watchdog. **If Wi-Fi drops during manual driving (`FORWARD`/`BACKWARD`/`LEFT`/`RIGHT`) or vision mode (`ai_fwd`/`ai_left`/`ai_right`, before `ai_stop` arrives), the boat keeps executing its last motor command indefinitely.** Use a tether or stay well within reliable `2.4 GHz` Wi-Fi range during testing.
- **Stale/missing GPS (`Autonomous.ino`):** If `!gps.location.isValid() || gps.location.age() > 2000UL`, `runAutonomousStep()` calls `stopMotors()` and skips navigation until a fresh fix arrives (this guard applies only to GPS autonomous mode, not Wi-Fi loss in manual/vision mode).
- **Magnetometer failure (`Autonomous.ino`):** `readCompassHeading()` averages `5` samples (`500 us` apart) via `sin`/`cos`; if all fail, it returns `lastValidHeading` instead of snapping to `0°`.
- **Serial buffer protection (`SWAMP_Master.ino` / `ModifedWebServer.ino`):** Fixed-length `char` buffers (`100` / `150` chars) discard overflows cleanly to avoid AVR heap fragmentation.
- **Sensor calibration caveats (`Sensor.ino`):** `readTDS()` uses a `20`-sample median filter (`40 ms` spacing) with temperature compensation (`1.0 + 0.02*(T - 25)`), but no conductivity standard calibration factor was applied. `readTemperature()` returns `32.0 °C` if DS18B20 reports `<= -100.0 °C`. **`readpH()` previously added a temporary debug offset (`rand_ph_2 * rand_ph`, `~14.5–15.2` pH units + jitter) to `7 + (2.5 - volt)/0.18`; that offset has now been removed from `Sensor.ino`.** Because the archived August/September 2026 CSV logs were recorded before removal (and the 17 Sep hardware input was pinned near `5 V`), every CSV's pH column is marked **`pH (INVALID)`**.

---

## Performance and Testing

Field trials were conducted on **Jagannath Hall pond** (University of Dhaka, `23.729°N, 90.393°E`) in August–September 2026 (see [DATA_README.md](data/DATA_README.md)). The `~1,661 m²` survey boundary at the pond uses four GPS corners in `PathPlanner.ino`'s cyclic `A–B–C–D` order (`A` NE `23.729380, 90.393669`, `B` NW `23.729368, 90.393272`, `C` SW `23.728983, 90.393311`, `D` SE `23.728973, 90.393655`), which at `2.0 m` strip spacing (`STRIP_WIDTH_M = 2.0`) produces `22` strips, **`44` waypoints**, and a total path length of **`874 m` (about `870 m`)**. At the median moving speed (`0.18 m/s`), the `870 m` path takes about `80 min`, requiring an ideal full-capacity upper-bound current below `~2.5 A` from the `3300 mAh` LiPo (`3.3 A` for `1 h`; actual run time is lower due to usable capacity, voltage sag, motor peaks, and losses, so one charge may not cover it). *(Note: corners `C` and `D` were inadvertently swapped in the earlier poster / `SWAMP Final Presentation.pptx` Slide 12 entry, which treated the diagonal `BC` as the progression edge and produced `60` waypoints over `642 m`.)*

| Session | CSV Dataset | Duration (min) | Records | Valid GPS | TDS (ppm) | Temp (°C) | Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **10 Sep, Run 1** | [sensor_data_2026-09-10_run1.csv](data/raw/sensor_data_2026-09-10_run1.csv) | `27.0` | `1,405` | `1,366` | `102–109` | `30.4–31.2` | Mixed manual + autonomous run (`0.18 m/s` median moving speed) |
| **10 Sep, Run 2** | [sensor_data_2026-09-10_run2.csv](data/raw/sensor_data_2026-09-10_run2.csv) | `3.6` | `180` | `180` | `113–115` | `31.3–31.6` | Mixed manual + autonomous run; `2` items collected (unsatisfactory; followed by calibration & code updates) |
| **17 Sep, Stationary** | [SWAMP_Telemetry_2026-09-17_stationary.csv](data/raw/SWAMP_Telemetry_2026-09-17_stationary.csv) | `0.9` | `50` | `50` | `124–126` | `31.1` | Stationary sensor test |
| **17 Sep, Moving** | [SWAMP_Telemetry_2026-09-17_run.csv](data/raw/SWAMP_Telemetry_2026-09-17_run.csv) | `3.8` | `218` | `218` | `134–137` | `30.9–31.0` | Fully autonomous moving run (default for `data_plotter.py`); `2` items collected (`3` more collected smoothly after further calibration) |
| **Total (September)** | — | `35.3` | **`1,853`** | **`1,814`** | `102–137` | `30.4–31.6` | Earlier August logs also in [data/raw/](data/raw/) |

*Durations are first-to-last CSV timestamps (`1,618.5`, `217.8`, `51.5`, and `227.7 s`; nominal `1 Hz`, median interval `1.00–1.02 s`, mean `1.15`, `1.22`, `1.05`, and `1.05 s`). Intermittent gaps (`>1.5 s`: `142`, `3`, `1`, and `3`; max `52.7`, `35.9`, `2.5`, and `9.7 s`) add `214.5`, `38.8`, `2.5`, and `10.7 s` above `1 Hz` record spacing.*

![Jagannath Hall pond GPS tracks and TDS spatial distribution](assets/results_field_survey.png)
*Field survey results generated from [sensor_data_2026-09-10_run1.csv](data/raw/sensor_data_2026-09-10_run1.csv) and [SWAMP_Telemetry_2026-09-17_run.csv](data/raw/SWAMP_Telemetry_2026-09-17_run.csv). Columns plotted: `Latitude`, `Longitude` (decimal degrees), `Mag.Angle` (deg), and `TDS` (ppm), filtering `INVALID` / `(0,0)` GPS entries.*
*The paper's Fig. 5 shows the `10 Sep` track with the originally entered `C`/`D` boundary.*

| ![Web UI and YOLOv8 live detection window](assets/ui_and_yolo_detection.png) | ![17 Sep TDS time series with Z-score filter](assets/plots/time_vs_tds.png) |
| :---: | :---: |
| *Control hub UI ([s_w_a_m_p_frontend_v4.html](src/esp32_cam/frontend/s_w_a_m_p_frontend_v4.html)) alongside `swamp_brain.py` detecting floating trash (`conf = 0.92`, `ZONE: center`, `ACT: ai_fwd`).* | *17 Sep TDS time series generated by [data_plotter.py](analysis/data_plotter.py) (`|z| < 2.0` filter; mean `134.79 ± 0.41 ppm`).* |

### Experimental Limitations & Caveats

1. **Waste capture rate is not yet quantified:** On 8 September, a filmed pond run demonstrated end-to-end vision tracking, alignment, bow passage, and retention of a floating plastic bottle in the mesh bin. In field trial notes, `10 Sep run 2` collected **2 trash items** (unsatisfactory collection, prompting calibration and code updates), the **first `17 Sep` run** collected **2 items**, and—after further calibration—a follow-up run collected **3 items** smoothly. Field notes separately describe four bottle captures as vision-guided autonomous events; event-level records do not establish whether these overlap with the other run tallies or the `8 Sep` filmed event, and manual totals and capture rate were not logged. No unique capture total is claimed. Counted multi-trial capture efficiency (`captured / released` across varied bearings and ranges) was not measured.
2. **Optimistic offline vision metrics & missing test-split report:** An initial model trained on `191` images (including phone/stock photos) reached final validation `mAP@0.50:0.95 = 0.958` (`0.86` mid-training; `mAP@0.50 = 0.995`) but performed poorly on the boat's camera. `best.pt` (`YOLOv8n`, `1` class `Trash`, trained with **Ultralytics `8.4.138`**, `seed=0`, `optimizer=auto`) was then trained for `60` epochs at `640 px` (`batch=16`) on **`1,855` captured burst frames (`1,642` hand-labeled in Roboflow, split `1,149 / 329 / 164` train/val/test; `4` faulty labels skipped during training)**, yielding saved validation metrics `precision = 0.997`, `recall = 0.976`, `mAP@0.50 = 0.993`, `mAP@0.50:0.95 = 0.925`. The split manifest and `/content/Trash-2` dataset archive are not stored in this repository, so held-out test-set scores are not archived. Because burst frames have near-duplicate neighbors and live inference runs at `320 px` (`QVGA` JPEG), real-world field detection rate and FPS remain unmeasured.

   | `best.pt` Metadata Field (read from checkpoint) | Recorded Value |
   | :--- | :--- |
   | Trained date / library | `2026-09-03T07:52:23Z` / Ultralytics `8.4.138` |
   | Base model / dataset path | `yolov8n.pt` (`nc=1`, `Trash`) / `/content/Trash-2/data.yaml` (Colab, not archived here) |
   | Key hyperparameters | `epochs=60`, `batch=16`, `imgsz=640`, `patience=100`, `optimizer=auto`, `seed=0`, `deterministic=True`, `lr0=0.01`, `lrf=0.01` |
   | Augmentation | `mosaic=1.0`, `mixup=0.0`, `fliplr=0.5`, `flipud=0.0`, `scale=0.5`, `translate=0.1`, `hsv_h/s/v = 0.015 / 0.7 / 0.4` |
   | Saved validation metrics & losses | `P=0.99664`, `R=0.97626`, `mAP@0.5=0.99283`, `mAP@0.5:0.95=0.92534`; `box=0.41158`, `cls=0.25734`, `dfl=0.85317` |

3. **GPS & compass precision limits:** In the `27.0`-minute `10 Sep` log (a mixed manual + autonomous session because autonomous-only transitions were not logged), `65%` of `1,366` **valid logged positions** fell inside `A–B–C–D` (not a measure of areal coverage), `45%` of consecutive coordinate pairs repeated unchanged, and `17` steps jumped `> 3 m` (max `12.6 m`). The `2.0 m` strip width and waypoint arrival radius are smaller than the NEO-6M's `2.5 m` static CEP datasheet specification (not a guaranteed moving-boat bound) and require field validation; separately, the `2 s` stale-GPS halt in `Autonomous.ino` is a software freshness timeout, not a positional-accuracy threshold. Uncalibrated compass headings and GPS course-over-ground (COG) disagreed by a median of `47°` across `864` ten-second windows—not an isolated compass error, since at `0.18 m/s` the boat moves only `~1.8 m` per `10 s` (below the `2.5 m` receiver scale)—and may also be affected by missing hard-iron calibration and motor-on straight-leg reads.
4. **Water-quality calibration:** Uncalibrated TDS readings spanned a `2–7 ppm` range (`max − min`) per run (`102–109 ppm`, SD `1.20` in `10 Sep run 1`; `2–3 ppm` in shorter runs). The `~104 → ~135 ppm` week-over-week shift cannot be separated from uncalibrated probe drift. As noted above, archived `pH` logs are invalid (marked `pH (INVALID)` in every CSV; earlier debug offset has now been removed from `Sensor.ino`), and the two pH plots (`gps_vs_ph.png`, `time_vs_ph.png`) were removed from `assets/plots/`.

---

## Cost and Affordability

Converted at **BDT 124 / USD** (November 2026 accounting rate), the **boat build cost alone is BDT 25,860 (USD 209), excluding the shore laptop, student labor, shared workshop CNC/laser tools, and scrap aluminum**. Adding transport, printing, and meals (`BDT 2,895 / USD 23`) brings the complete historical project expense ledger to **BDT 28,755 (USD 232)**. This figure is intentionally conservative (a repeat build should cost less): it includes a replacement paddle-wheel rebuild (after a loose screw lost one wheel during a trial) and multiple magnetometer purchases while settling on the QMC5883L.

### Project Ledger Summary (Complete Prototype Expenditure)

| Ledger Category | Amount (BDT) | Amount (USD @ 124) | Included Scope |
| :--- | :---: | :---: | :--- |
| Electronics and sensors | `13,765` | `$111` | Microcontrollers, drivers, motors, battery, buck, GPS, magnetometers (multiple tested), pH, TDS, DS18B20, wiring |
| Wheels, printed & laser-cut parts | `7,070` | `$57` | 3D-printed hubs/brackets/shroud, `3 mm` acrylic laser-cut discs/blades (including spare wheel rebuild) |
| Hull foam, fiberglass & adhesives | `2,560` | `$21` | EPS foam blocks, epoxy resin, fiberglass cloth, plywood templates, water-based adhesive |
| Frame, mesh bin & fasteners | `1,490` | `$12` | Aluminum window-frame crossbars, wire-mesh display frames (`< BDT 400`), cabinet drawer slide, zip ties, M3 hardware |
| Other small items | `975` | `$8` | Consumables & miscellaneous hardware |
| **Subtotal — Boat Only (excl. laptop)** | **`25,860`** | **`$209`** | **Hardware build cost (`$209` rounded; excl. shore laptop & team labor)** |
| Transport, printing & meals | `2,895` | `$23` | Local market travel, poster/report printing, field-day meals |
| **Total Project Ledger** | **`28,755`** | **`$232`** | **Verified sum of all 6 categories (`$232` rounded; excl. shore laptop & team labor)** |

### Documented Component Unit Prices (Partial Itemized Subtotal)

Where individual unit prices were recorded in project slides (`S.W.A.M.P.pptx` Slide 5) or team expense notes, they are listed below separately from unitemized/lump-sum ledger items. *(Note: `S.W.A.M.P.pptx` Slide 5 was an earlier mid-semester electronics budget that listed `BMM350` at `1,450 BDT` and `DHT11` at `1,800 BDT` before switching to `QMC5883L` and `DS18B20`, and recorded `50 BDT` for `37MM 300RPM DC Motor` with a slide sum of `13,250 BDT` vs `12,480 BDT` line sum.)*

| Component | Specification | Qty | Unit Price (BDT) | Line Total (BDT) | Status / Price Source |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Arduino Mega 2560 | Official / R3 | 1 | `3,500` | `3,500` | Purchased — `S.W.A.M.P.pptx` Slide 5 |
| ESP32-S3-EYE Camera | Wi-Fi + OV2640 | 1 | `1,600` | `1,600` | Purchased — `S.W.A.M.P.pptx` Slide 5 |
| Analog pH Sensor Kit | Gravity-style BNC | 1 | `1,800` | `1,800` | Purchased — `S.W.A.M.P.pptx` Slide 5 |
| GY-NEO-6M GPS + SMA | u-blox NEO-6M + connector | 1 | `450` (+`390` SMA) | `840` | Purchased — `S.W.A.M.P.pptx` Slide 5 |
| TDS Sensor | RBD-1717 / Gravity V1.0 | 1 | `450` | `450` | Purchased — `S.W.A.M.P.pptx` Slide 5 |
| Buck Converters + Relay + Tester | XL4015 (`230`), 5V (`120`), relay (`90`), LiPo tester (`100`) | 1 ea | — | `540` | Purchased — `S.W.A.M.P.pptx` Slide 5 |
| Wire-Mesh Frames (Bin & Wings) | Ornament-display mesh | 2+ | `160` | `< 400` | Purchased — team expense notes |
| **Subtotal (Itemized Documented Parts Only)** | — | — | — | **`~9,050–9,130`** | **Incomplete subtotal — excludes motors, BTS7960 x2, 3S LiPo, QMC5883L, DS18B20, LLC, hull/frame/printing receipts bundled in `28,755 BDT` ledger** |
| Shore Laptop (Ground Station) | Runs browser UI + YOLOv8n | 1 | `0` (reused) | `0` | Existing equipment — excluded from `28,755 BDT` |
| Student Labor & Workshop CNC/Cutter Access | Fabrication & assembly | — | `0` | `0` | University course resources — excluded |

Compared against open-source USVs of similar small-boat scale, **iDroneboat** (water-quality monitoring only, no debris collection or vision) reports **USD 1,557** (`~7.5x` S.W.A.M.P.'s `USD 209` boat cost, or `~6.7x` the `USD 232` full ledger).

---

## Replication and First Run

1. **Fabricate & Assemble Mechanics:** Cut hull templates from [Catamaran_Hull_Templates_Merged.pdf](hardware/cad/drawings/Catamaran_Hull_Templates_Merged.pdf), hot-wire Styrofoam and coat with fiberglass/epoxy; 3D print STLs from [hardware/cad/exports/stl/](hardware/cad/exports/stl/) in **mm**; laser-cut `3 mm` acrylic wheels from [laser_cut.pdf](hardware/cad/drawings/laser_cut.pdf); mount crossbars, enclosure, and drawer-slide mesh bin. *Check:* assembled prototype (`7.2 kg` measured) floats level with `~48 mm` freeboard (`~82 mm` draft).
2. **Wire Electronics:** Follow [wiring_diagram.png](hardware/electrical/wiring_diagram.png) and [ELECTRICAL.md](hardware/electrical/ELECTRICAL.md). Power the ESP32-S3-EYE separately from its `10,000 mAh` `20 W` power bank (sharing common ground with the Mega/LLC). *Check:* verify `5.0 V` UBEC output and `3.3 V` LLC LV rail with a multimeter before connecting the LLC LV side and QMC5883L.
3. **Flash Firmware (`arduino-cli` verified):**
   - Mega: `arduino-cli compile --fqbn arduino:avr:mega src/arduino_mega/SWAMP_Master` (and `upload`). *Check:* Serial Monitor (`115200` baud) prints `Arduino Mega SWAMP Bot Ready!`.
   - ESP32-S3: `arduino-cli compile --fqbn "esp32:esp32:esp32s3:PSRAM=opi,PartitionScheme=custom,FlashMode=qio" src/esp32_cam/ModifedWebServer` (and `upload`). *Check:* Serial prints `Wi-Fi Host Hotspot Active! SSID: S.W.A.M.P_BOT`.
4. **Install Ground Station & Run Dry Bench Test (physical hardware required):**
   - `pip install -r src/ai_brain/requirements.txt`
   - Connect laptop to `S.W.A.M.P_BOT` (`swampbot`), open `http://192.168.4.1/`, verify **Start Stream**, **Manual Override** D-pad motor response, and **Live Sensor Fetch** telemetry rows.
   - Start `python src/ai_brain/launcher.py` (`localhost:5050`) and test YOLOv8 detection via `best.pt`.

Full step-by-step instructions and pre-deployment calibration steps are in [docs/BUILD_AND_OPERATION.md](docs/BUILD_AND_OPERATION.md).

---

## Repository Guide, Limitations, and Credits

```text
.
├── README.md                          # Project overview, specs, results, cost, replication
├── .gitignore / .gitattributes        # Excludes raw working archives/venvs; tracks curated deliverables
├── assets/                            # Prototype photos, CAD renders, survey figures, diagnostic plots
├── analysis/                          # data_plotter.py (GUI + headless CLI)
├── data/                              # DATA_README.md + deduplicated raw field telemetry CSVs (data/raw/)
├── docs/                              # BUILD_AND_OPERATION.md & PUBLISHING_CHECKLIST.md
├── hardware/
│   ├── cad/                           # CAD_INDEX.md, Pack-and-Go native assembly, STEP, STLs, PDF drawings
│   └── electrical/                    # ELECTRICAL.md, verified wiring_diagram.png/.svg, generator script
└── src/
    ├── arduino_mega/SWAMP_Master/     # Arduino Mega 2560 navigation, motor, path planner & sensor firmware
    ├── esp32_cam/ModifedWebServer/    # ESP32-S3-EYE Wi-Fi AP, MJPEG stream & HTTP-to-UART relay
    ├── esp32_cam/frontend/            # Web dashboard HTML sources & gzip hex encoder/decoder
    └── ai_brain/                      # YOLOv8n swamp_brain.py, launcher.py, best.pt, requirements.txt
```

### Current Limitations vs. Proposed Future Work

- **Implemented & tested:** Twin-hull fiberglass-Styrofoam chassis, passive `31 L` capture bin, differential paddle wheels, ESP32-S3-EYE Wi-Fi/video hub, Arduino Mega programmed for boustrophedon GPS coverage (autonomous coverage not yet verified with logged waypoints), non-blocking `320 ms` smooth stop, shore-laptop YOLOv8n 5-zone steering with 3-frame vote (2 to stop, 1 to move if leading) and pause server, `1 Hz` CSV telemetry export.
- **Known limitations:** No Wi-Fi-disconnect/command-timeout watchdog or independent emergency stop (keeps last motor command if Wi-Fi drops in manual or vision mode), unguarded paddle wheels during reported trials (guards, watchdog, and e-stop are required before use near people), uncalibrated TDS/pH probes (archived CSV pH columns marked `pH (INVALID)`; earlier debug offset removed from `Sensor.ino`), uncalibrated QMC5883L compass (`47°` median heading/COG disagreement), `2.5 m` NEO-6M static CEP spec vs `2.0 m` strips, held-out YOLO test-split results and exact split counts not archived, shore-laptop Wi-Fi dependency, no onboard SD logging, and unmeasured multi-trial capture rate / battery run time.
- **Proposed future improvements (not yet built):** Counted capture-rate field trials, draft check against predicted `82 mm` waterline (`7.2 kg` measured mass), pH/TDS/hard-iron calibration, onboard SD card logging, M8N/M10 or RTK GPS, turbidity sensor (`A2`), solar charging, PID heading loop, and onboard edge inference.

### License

This repository uses a split open-source license ([LICENSE](LICENSE)):

- **Software & analysis scripts** (`src/`, `analysis/`, `hardware/electrical/generate_wiring_diagram.py`): [MIT](LICENSES/MIT.txt)
- **Hardware CAD, drawings & electrical designs** (`hardware/`): [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt)
- **Documentation, datasets & visual assets** (`README.md`, `docs/`, `data/`, `assets/`): [CC-BY-4.0](LICENSES/CC-BY-4.0.txt)

> **Third-party dependency notice:** `src/ai_brain/` imports `ultralytics` (YOLOv8), which is licensed under **AGPL-3.0** unless paired with an Ultralytics enterprise license. Firmware libraries remain under their respective upstream open-source licenses.

### Credits

- **Team Fararam (Department of Mechanical Engineering, BUET — ME 366):** Amlan Deb Nath (`2210006`), Md. Arafat Farhan (`2210038`), Abdur Rakib (`2210040`), Md. Shariar Morshed Khan (`2210042`).
- **Course Supervision:** Dr. Kazi Arafat Rahman, Md. Moyeenul Hossain Ratul, Rafiul Haq, Dilshad Jahan Ritu (Department of Mechanical Engineering, BUET).
- **Third-Party Libraries & Models:** [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics), [TinyGPSPlus](https://github.com/mikalhart/TinyGPSPlus), [Adafruit_QMC5883P](https://github.com/adafruit/Adafruit_QMC5883P) / Adafruit BusIO, [OneWire](https://github.com/PaulStoffregen/OneWire), [DallasTemperature](https://github.com/milesburton/Arduino-Temperature-Control-Library), [esp32-camera](https://github.com/espressif/esp32-camera) / [arduino-esp32](https://github.com/espressif/arduino-esp32).
