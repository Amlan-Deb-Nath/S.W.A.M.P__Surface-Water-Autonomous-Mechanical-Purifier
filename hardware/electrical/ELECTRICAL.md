# Electrical Architecture & Verified Pinouts

![Verified Electrical Wiring Diagram](wiring_diagram.png)

*(Vector version: [wiring_diagram.svg](wiring_diagram.svg); generated reproducibly via [generate_wiring_diagram.py](generate_wiring_diagram.py). Note: an earlier AI-generated schematic image from the course working archive contained typographic artifacts and was replaced by this code-verified diagram.)*

---

## 1. Power Distribution

| Rail / Component | Source & Rating | Downstream Loads | Protection / Switching | Source |
| :--- | :--- | :--- | :--- | :--- |
| **Main Battery (Pond)** | `3S` `3300 mAh` LiPo pack (`11.1 V` nominal, `~12.6 V` full; referred to as `12 V` in project reports; CAD models `3300 mAh 3S 30C`) | Main switch + blade fuse | Inline SPST toggle switch; `10–20 A` inline blade fuse | Pond test setup; `Turnigy_3300mAh_3S_30C_Lipo_Pack.SLDPRT` (CAD) |
| **12 V Motor Rail** | Direct from fused `3S` LiPo | `2x` BTS7960 motor driver `VCC` (`6–27 V` rated) driving `2x` 12 V 300 RPM DC gear motors | Inline blade fuse | `SWAMP_Bot_Project_Report.md` |
| **5 V Regulated Rail (Main)** | `12 V -> 5 V` UBEC buck converter (`3 A` continuous rated) | Arduino Mega 2560, BTS7960 logic `VCC`, LLC HV side, pH sensor, TDS sensor, DS18B20 (+ `4.7 kOhm` pull-up) | Switching step-down regulation | Pond test setup; `SWAMP_Bot_Project_Report.md` |
| **ESP32-S3-EYE Power (Pond)** | Separate `10,000 mAh` `20 W` USB power bank (`5 V` output; onboard `3.3 V` LDO) | ESP32-S3-EYE module (isolated from motor-rail brownouts; shares common GND with Mega/LLC for UART) | Power bank internal protection | Pond test setup; `Power Bank.SLDPRT` (July CAD assembly) |
| **3.3 V Logic Rail** | Arduino Mega `3.3 V` pin / ESP32-S3 onboard LDO | GY-271 QMC5883L magnetometer, LLC LV side (`3.3 V`), GY-NEO-6M GPS (`3.3–5 V` tolerant) | BSS138 bidirectional LLC on `Serial1` | `swamp_electronics_and_circuit_prompt.md` |

---

## 2. Verified Pin Mapping

### Arduino Mega 2560 R3

Verified directly against [SWAMP_Master.ino](../../src/arduino_mega/SWAMP_Master/SWAMP_Master.ino):

| Mega Pin | Connected To | Signal / Protocol | Code Identifier |
| :--- | :--- | :--- | :--- |
| `D2` | Left BTS7960 `LPWM` | Reverse PWM (`0–255`) | `L_LPWM` |
| `D3` | Left BTS7960 `RPWM` | Forward PWM (`0–255`) | `L_RPWM` |
| `D4` | Right BTS7960 `LPWM` | Reverse PWM (`0–255`) | `R_LPWM` |
| `D5` | Right BTS7960 `RPWM` | Forward PWM (`0–255`) | `R_RPWM` |
| `D8` | DS18B20 `DATA` (+ `4.7 kOhm` pull-up to `5 V`) | 1-Wire digital temperature | `TEMP_PIN` |
| `D16 (TX2)` | GY-NEO-6M GPS `RX` | Hardware `Serial2` (`9600` baud) | `Serial2` |
| `D17 (RX2)` | GY-NEO-6M GPS `TX` | Hardware `Serial2` (`9600` baud NMEA) | `Serial2` |
| `D18 (TX1)` | LLC HV ↔ LV → ESP32-S3 `GPIO 47` | Hardware `Serial1` (`115200` baud) | `espSerial` |
| `D19 (RX1)` | LLC HV ↔ LV ← ESP32-S3 `GPIO 21` | Hardware `Serial1` (`115200` baud) | `espSerial` |
| `D20 (SDA)` | GY-271 QMC5883L `SDA` | I2C (`0x0D`) | `Adafruit_QMC5883P compass` |
| `D21 (SCL)` | GY-271 QMC5883L `SCL` | I2C (`0x0D`) | `Adafruit_QMC5883P compass` |
| `A0` | Analog pH sensor board `Po` | Analog voltage (`0–5 V`, 10-bit ADC) | `PH_PIN` |
| `A1` | TDS sensor board (RBD-1717 / Gravity V1.0) | Analog voltage (`0–2.3 V`, 20-sample median) | `TDS_PIN` |

### ESP32-S3-EYE

Verified directly against [ModifedWebServer.ino](../../src/esp32_cam/ModifedWebServer/ModifedWebServer.ino), [board_config.h](../../src/esp32_cam/ModifedWebServer/board_config.h), and [camera_pins.h](../../src/esp32_cam/ModifedWebServer/camera_pins.h):

| ESP32-S3 GPIO | Connected To | Signal |
| :--- | :--- | :--- |
| `GPIO 21` | LLC LV ↔ HV → Mega `D19 (RX1)` | `Serial1` `TX1_PIN` (`115200` baud) |
| `GPIO 47` | LLC LV ↔ HV ← Mega `D18 (TX1)` | `Serial1` `RX1_PIN` (`115200` baud) |
| `GPIO 4` / `5` | Camera SCCB `SIOD` / `SIOC` | I2C camera control |
| `GPIO 6` / `7` / `13` / `15` | Camera `VSYNC` / `HREF` / `PCLK` / `XCLK` | Parallel DVP timing |
| `GPIO 11, 9, 8, 10, 12, 18, 17, 16` | Camera `Y2..Y9` (`D0..D7`) | 8-bit parallel pixel bus |

---

## 3. Sensor Conditioning & Firmware Anomalies

1. **TDS (`readTDS()` in [Sensor.ino](../../src/arduino_mega/SWAMP_Master/Sensor.ino)):** Samples `A1` every `40 ms` into a `20`-element circular buffer, takes the median via `getMedianNum()`, converts to voltage (`VREF = 5.0`, `ADC_RESOLUTION = 1023.0`), compensates by `1.0 + 0.02 * (temperature - 25.0)`, and evaluates the DFRobot cubic polynomial `0.5 * (133.42*V^3 - 255.86*V^2 + 857.39*V)`. Note: the probe was not calibrated against a standard conductivity solution prior to the September field runs.
2. **pH (`readpH()` in [Sensor.ino](../../src/arduino_mega/SWAMP_Master/Sensor.ino)):** Uses the uncalibrated DFRobot Gravity linear formula `ph_act = 7.0 + ((2.5 - volt) / 0.18)` (`ph_calibration_value = 21.34` in `SWAMP_Master.ino` is currently unused). A temporary debug offset (`rand_ph_2 * rand_ph`, `~14.5–15.2` pH units + random jitter) that was present during the August/September 2026 trials **has now been removed from `Sensor.ino`**. In addition, during the 17 September runs the pH analog channel sat near its `5 V` limit. **All archived CSV pH columns are therefore renamed `pH (INVALID)` and must not be treated as valid measurements.**
3. **Temperature (`readTemperature()` in [Sensor.ino](../../src/arduino_mega/SWAMP_Master/Sensor.ino)):** Reads DS18B20 via `DallasTemperature`; if `temperatureC <= -100.0` (sensor disconnected), it returns `32.0` °C (despite the comment stating `25.0 C`).
4. **Magnetometer (`readCompassHeading()` in [Autonomous.ino](../../src/arduino_mega/SWAMP_Master/Autonomous.ino)):** Uses `Adafruit_QMC5883P` (`MODE_NORMAL`, `ODR_50HZ`, `OSR_4`, `DSR_2`, `RANGE_2G`, `SETRESET_ON`) with a 5-sample circular mean (`sin`/`cos`). No hard-iron / soft-iron calibration offset is implemented in firmware.
5. **No Wi-Fi / command-timeout watchdog:** Neither `SWAMP_Master.ino` nor `ModifedWebServer.ino` stops the motors on Wi-Fi disconnect or command timeout. **If Wi-Fi drops in manual mode or vision mode, the boat keeps executing its last motor command indefinitely.** (In `app_httpd.cpp`, `manual_override` also does not block `ai_*` commands; mode isolation relies on the shore laptop's `localhost:5051/pause` server.)
