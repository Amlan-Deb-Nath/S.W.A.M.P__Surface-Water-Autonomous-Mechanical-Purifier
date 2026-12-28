# Build, Flash, and First-Run Replication Guide

This guide documents how to fabricate, assemble, wire, flash, calibrate, and perform a first functional check on the tested **S.W.A.M.P. v5.0** prototype.

---

## 1. Required Tools & Software Versions

| Category | Tool / Dependency | Verified Version / Requirement |
| :--- | :--- | :--- |
| **CAD** | SolidWorks (to open `.SLDASM`/`.SLDPRT`) or any CAD tool supporting STEP AP214 | SolidWorks 2025 SP1.2 (`33.1.2`) verified |
| **Mechanical Fabrication** | CNC router (hull templates), laser cutter (`3 mm` acrylic & plywood), 3D printer (PLA/PETG), guitar-string hot-wire cutter, epoxy + fiberglass layup tools, drill, zip ties | Templates in [hardware/cad/drawings/](../hardware/cad/drawings/) |
| **Embedded Toolchain** | Arduino IDE or `arduino-cli` | Verified with `arduino-cli` (`arduino:avr:mega` & `esp32:esp32:esp32s3`) |
| **Arduino Mega Libraries** | `TinyGPSPlus` (`1.0.3`), `Adafruit_QMC5883P`, `OneWire` (`2.3.7`), `DallasTemperature` (`3.9.0`) | Included via Arduino Library Manager |
| **Ground-Station Python** | Python `>= 3.12` (tested on `3.12.8` & `3.14.5`) + packages in [requirements.txt](../src/ai_brain/requirements.txt) | `ultralytics`, `opencv-python`, `numpy`, `requests`, `Flask`, `flask-cors`, `matplotlib`, `torch` |

---

## 2. Mechanical Fabrication & Assembly

1. **Catamaran Hulls (`2x`):**
   - Cut plywood profile templates from [Catamaran_Hull_Templates_Merged.pdf](../hardware/cad/drawings/Catamaran_Hull_Templates_Merged.pdf) (`650 x 147 x 130 mm` nominal hull profile).
   - Hot-wire cut EPS Styrofoam blocks using the templates (the prototype used a steel guitar string powered from a LiPo pack via a buck converter).
   - Coat with epoxy, wrap in one layer of fiberglass cloth, and apply a second epoxy seal coat. *Observable check:* hull skin cures rigid and watertight; each empty hull floats level in a test tub.
2. **Propulsion Paddle Wheels (`2x`):**
   - 3D print `2x` [new_wheel.STL](../hardware/cad/exports/stl/new_wheel.STL) hubs (import units: **mm**).
   - Laser cut `4x` side rings (`260 mm` dia., `130 mm` radius) and `20x` blades (`103 mm` axial width × `76 mm` radial height) from `3 mm` clear acrylic using [laser_cut.pdf](../hardware/cad/drawings/laser_cut.pdf).
   - Assemble each wheel (`10` blades between `2` discs) onto the hub with M3 fasteners and apply threadlocker / locking nuts. *Observable check:* wheel spins concentrically on the `12 V` 300 RPM gear motor shaft without rubbing the hull side; at the CAD-predicted `82 mm` waterline (`7.2 kg` measured mass), the axle sits `29 mm` above water (`~101 mm` outer blade tip and `~25 mm` inner blade edge submerged at bottom dead center).
3. **Frame, Enclosure & Passive Collection Bin:**
   - 3D print `4x` [Bar_Corner.STL](../hardware/cad/exports/stl/Bar_Corner.STL) brackets, `2x` [Motor_Clamp.STL](../hardware/cad/exports/stl/Motor_Clamp.STL), and camera housing parts ([camera_box_esp.STL](../hardware/cad/exports/stl/camera_box_esp.STL), [cover_camera.STL](../hardware/cad/exports/stl/cover_camera.STL), [case_cam.STL](../hardware/cad/exports/stl/case_cam.STL)) in **mm**.
   - Cut `2x` aluminum crossbars (`614 mm` span) to space the hulls `490 mm` center-to-center.
   - Build the central plywood electronics box (`~320 x 300 x 168 mm`) and mount it atop the crossbars.
   - Assemble the `458 x 203 x 333 mm` (`~31 L`) mesh capture bin from coated wire-mesh frames using heavy zip ties, suspend it on cabinet drawer slides (`Fix Part`) in the `343 mm` channel between the hulls, and zip-tie two angled wire-mesh guide fences onto the bows.
   - *Observable check:* bin floor sits `~150 mm` below the `82 mm` waterline (`7.2 kg` measured mass) when floated; drawer slider pulls smoothly for emptying.

---

## 3. Electrical Assembly

Follow [ELECTRICAL.md](../hardware/electrical/ELECTRICAL.md) and [wiring_diagram.png](../hardware/electrical/wiring_diagram.png):

1. Wire the `3S` `3300 mAh` LiPo battery (`11.1 V` nominal, `~36.6 Wh`; see [ELECTRICAL.md](../hardware/electrical/ELECTRICAL.md)) through the main SPST toggle switch and `10–20 A` inline blade fuse to:
   - Both BTS7960 `VCC`/`GND` motor power terminals (`12 V` rail).
   - The `12 V -> 5 V` UBEC buck converter input.
2. Connect the UBEC `5 V` output to the Arduino Mega `5 V`/barrel-jack rail, BTS7960 logic `VCC`, LLC HV side, pH board, TDS board, and DS18B20 (+ `4.7 kOhm` pull-up).
3. Power the **ESP32-S3-EYE** separately from the **`10,000 mAh` `20 W` USB power bank**, tying its GND to the common ground bus so `Serial1` UART shares a reference with the Mega and LLC.
4. Wire the bidirectional `3.3 V <-> 5 V` LLC between Mega `Serial1` (`D18 TX1` / `D19 RX1`) and ESP32-S3 `GPIO 47 (RX1)` / `GPIO 21 (TX1)`.
5. Wire GPS (`D16/D17`), QMC5883L (`D20/D21` at `3.3 V`), DS18B20 (`D8`), pH (`A0`), and TDS (`A1`) probes, routing the water probes cleanly to the bow behind/beside the capture channel.
6. **Pre-power bench check (physical hardware required):** Measure continuity and verify `5.0 V` at UBEC output and `3.3 V` on LLC LV side *before* plugging in the QMC5883L and connecting the powered ESP32-S3-EYE to the LLC.

---

## 4. Firmware Compilation & Flashing

### Arduino Mega 2560

Using `arduino-cli` (or Arduino IDE with board **Arduino Mega or Mega 2560**):

```bash
arduino-cli compile --fqbn arduino:avr:mega src/arduino_mega/SWAMP_Master
arduino-cli upload -p <COM_PORT> --fqbn arduino:avr:mega src/arduino_mega/SWAMP_Master
```

*Observable result:* `Serial` (`115200` baud) prints `Arduino Mega SWAMP Bot Ready!`. If QMC5883L is absent or miswired, it prints `Failed to find QMC5883P chip!`.

### ESP32-S3-EYE

Using `arduino-cli` (board settings matching `ci.yml` — OPI PSRAM, custom `partitions.csv`, QIO flash):

```bash
arduino-cli compile --fqbn "esp32:esp32:esp32s3:PSRAM=opi,PartitionScheme=custom,FlashMode=qio" src/esp32_cam/ModifedWebServer
arduino-cli upload -p <COM_PORT> --fqbn "esp32:esp32:esp32s3:PSRAM=opi,PartitionScheme=custom,FlashMode=qio" src/esp32_cam/ModifedWebServer
```

> **Note on the web frontend:** `camera_index.h` is compiled from the gzipped UI stored in `src/esp32_cam/frontend/decoded.html`. If you edit `src/esp32_cam/frontend/s_w_a_m_p_frontend_v4.html`, run `python src/esp32_cam/frontend/Encoder_decoder.py` (option `2`) and replace `camera_index.h` before re-flashing.

*Observable result:* `Serial` (`115200` baud) prints `Wi-Fi Host Hotspot Active! SSID: S.W.A.M.P_BOT` and `Web UI IP: http://192.168.4.1`.

---

## 5. Ground-Station Software Setup

```bash
cd src/ai_brain
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Verify the YOLO model loads before field deployment:

```bash
python -c "from ultralytics import YOLO; m = YOLO('best.pt'); print(m.names)"
# Expected output: {0: 'Trash'}
```

---

## 6. Calibration & First Functional Check (Physical Hardware Required)

1. **Bench Dry Check (Motors Unloaded / Out of Water):**
   - Power on the boat, connect a laptop to Wi-Fi SSID `S.W.A.M.P_BOT` (password `swampbot`), and open `http://192.168.4.1/`.
   - *Observable result:* Top status pill turns green (`ESP32 — Connected`); clicking **Start Stream** displays live QVGA video.
   - Toggle **Manual Override** ON, set speed slider to `50` PWM, and press `FWD` / `LEFT` / `RIGHT` / `REV` / `STOP`.
   - *Observable result:* Both paddle wheels spin forward on `FWD`, counter-rotate on `LEFT`/`RIGHT`, and ramp down smoothly over `320 ms` on `STOP`.
   - Toggle **Live Sensor Fetch** ON. *Observable result:* Telemetry rows append every `1 s` with valid DS18B20 temperature and TDS readings (GPS populates once outdoors with sky view).
2. **Required Pre-Deployment Calibration (recommended before quantitative water surveys):**
   - Calibrate the pH probe with `pH 4.0` / `7.0` buffer solutions (the temporary debug offset previously in `Sensor.ino` `readpH()` has now been removed; verify the hardware input is not pinned near `5 V`).
   - Calibrate the TDS probe against a known conductivity standard.
   - Measure `FULL_ROTATION_S` in water at `TURN_SPEED = 20` PWM and update `src/ai_brain/swamp_brain.py` accordingly.
3. **AI Vision + Launcher Check:**
   - Start `python src/ai_brain/launcher.py` (listening on `http://localhost:5050`), then click **Initialize** in the **Intelligence** tab of the web UI (or run `python src/ai_brain/swamp_brain.py` directly).
   - *Observable result:* `Swamp Bot Brain Feed` OpenCV window opens showing the 5 vertical zone lines (`17%`, `34%`, `66%`, `83%`) and green detection boxes around floating trash targets.
4. **Shallow-Water Float & Trim Check:**
   - Place the boat in calm shallow water (`>= 0.25 m` depth so the `333 mm` deep bin clears the bottom) and confirm waterline sits near `82 mm` draft (`7.2 kg` measured mass) with `~48 mm` freeboard and zero list.
5. **GPS Corner Order & Wi-Fi Loss Safety Note:**
   - Enter corners in `PathPlanner.ino`'s cyclic rectangular order (`A–B` top edge, `B–C` side/progression edge, `C–D` bottom edge, `D–A` return side). Swapping `C` and `D` causes the planner to step diagonally across the pond instead of sweeping parallel strips.
   - **No Wi-Fi-disconnect watchdog, independent emergency stop, or paddle-wheel guards were installed during the reported trials:** if Wi-Fi drops during manual or vision mode, the boat keeps executing its last motor command until reconnected or powered off. Keep a recovery tether attached during testing, and install wheel guards, a command-loss watchdog, and an independent e-stop before operation near people.
