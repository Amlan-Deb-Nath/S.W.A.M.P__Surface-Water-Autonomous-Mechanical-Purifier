// ==========================================================
// SENSOR DATA HANDLING
// ==========================================================
extern bool tdsBufferReady;
extern DallasTemperature sensors;

void readAndSendSensors() {
  // 1. Read Temperature (DS18B20)
  float current_Temp = readTemperature();

  // 2. Read pH (calibrated with current temperature)
  float current_pH = readpH(current_Temp);

  // 3. Read TDS (calibrated with current temperature)
  float current_TDS = tdsBufferReady ? readTDS(current_Temp) : 0.0;

  // 4. Read Compass
  int heading = readCompassHeading();
  String compassDir = getDirectionStr(heading);
  String compassAngle = String(heading);

  // 5. Get GPS Data
  String latStr =
      gps.location.isValid() ? String(gps.location.lat(), 6) : "INVALID";
  String lonStr =
      gps.location.isValid() ? String(gps.location.lng(), 6) : "INVALID";
  String elevStr =
      gps.altitude.isValid() ? String(gps.altitude.meters(), 1) : "INVALID";

  // 6. Format and Send Data
  // Format: DATA:<Lat>,<Lon>,<mag direction>,<mag
  // angle>,<Elevation>,<pH>,<TDS>,<Temp>
  String dataString = "DATA:" + latStr + "," + lonStr + "," + compassDir + "," +
                      compassAngle + "," + elevStr + "," +
                      String(current_pH, 2) + "," + String(current_TDS, 0) +
                      "," + String(current_Temp, 1);

  espSerial.println(dataString);
  Serial.print("[Sensor Data Sent]: ");
  Serial.println(dataString);
}

String getDirectionStr(int azimuth) {
  if (azimuth < 22 || azimuth >= 337)
    return "N";
  if (azimuth < 67)
    return "NE";
  if (azimuth < 112)
    return "E";
  if (azimuth < 157)
    return "SE";
  if (azimuth < 202)
    return "S";
  if (azimuth < 247)
    return "SW";
  if (azimuth < 292)
    return "W";
  if (azimuth < 337)
    return "NW";
  return "N";
}

// DS18B20 Temperature reading
float readTemperature() {
  sensors.requestTemperatures();
  float temperatureC = sensors.getTempCByIndex(0);

  // Fallback to 25.0 C if sensor is disconnected (usually returns -127.0)
  if (temperatureC <= -100.0) {
    return 32.0;
  }
  return temperatureC;
}

float readpH(float temperature) {
  // Read the raw analog value (0 to 1023)
  int rawValue = analogRead(PH_PIN);

  // Convert to voltage (5V reference)
  float volt = rawValue * (5.00 / 1023.0);

  // Standard uncalibrated linear conversion (DFRobot Gravity formula).
  // Calibrate with pH 4.0 / 7.0 buffer solutions before quantitative use.
  // Archived Aug/Sep 2026 CSV logs were recorded before a temporary debug
  // offset was removed (and with the 17 Sep input pinned near 5 V), so their
  // pH columns are marked "pH (INVALID)".
  float ph_act = 7.0 + ((2.5 - volt) / 0.18);
  return ph_act;
}

float readTDS(float temperature) {
  for (int i = 0; i < SCOUNT; i++) {
    analogBufferTemp[i] = analogBuffer[i];
  }

  float averageVoltage =
      getMedianNum(analogBufferTemp, SCOUNT) * (float)VREF / ADC_RESOLUTION;
  float compensationCoefficient = 1.0 + 0.02 * (temperature - 25.0);
  float compensationVoltage = averageVoltage / compensationCoefficient;

  float tdsValue =
      (133.42 * pow(compensationVoltage, 3) -
       255.86 * pow(compensationVoltage, 2) + 857.39 * compensationVoltage) *
      0.5;

  return tdsValue;
}

int getMedianNum(int bArray[], int iFilterLen) {
  // Fixed-size buffer — safe on AVR stack, sized for SCOUNT
  int bTab[SCOUNT];
  int safeLen = (iFilterLen > SCOUNT) ? SCOUNT : iFilterLen;
  for (int i = 0; i < safeLen; i++) {
    bTab[i] = bArray[i];
  }
  int i, j, bTemp;
  for (j = 0; j < safeLen - 1; j++) {
    for (i = 0; i < safeLen - j - 1; i++) {
      if (bTab[i] > bTab[i + 1]) {
        bTemp = bTab[i];
        bTab[i] = bTab[i + 1];
        bTab[i + 1] = bTemp;
      }
    }
  }
  if ((safeLen & 1) > 0)
    bTemp = bTab[(safeLen - 1) / 2];
  else
    bTemp = (bTab[safeLen / 2] + bTab[safeLen / 2 - 1]) / 2;
  return bTemp;
}
