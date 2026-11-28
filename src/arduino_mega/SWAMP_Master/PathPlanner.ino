// ==========================================================
// COVERAGE PATH PLANNER (Boustrophedon / Lawnmower Pattern)
// ==========================================================
//
// Rectangular area defined by 4 GPS corners:
//
//   A -------- B       A = start corner
//   |          |       B = far end of first sweep line
//   |          |       C = far end of last sweep line
//   D -------- C       D = final destination
//
// The bot starts at A, sweeps to B (strip 0), then steps 2m
// along BC, sweeps back to AD side, steps 2m along AD, sweeps
// forward again... zigzagging until it reaches D and stops.
//
// Serial commands to set corners:
//   SET_A:lat,lon
//   SET_B:lat,lon
//   SET_C:lat,lon
//   SET_D:lat,lon
//
// Then send:  AUTO  (to generate path and begin navigation)
// ==========================================================

// Width of each coverage strip (meters)
const double STRIP_WIDTH_M = 2.0;

// ---------------------------------------------------------------------------
// Haversine distance in meters between two GPS coordinates
// ---------------------------------------------------------------------------
double haversineDistance(double lat1, double lon1, double lat2, double lon2) {
  const double R = 6371000.0;
  double phi1    = radians(lat1);
  double phi2    = radians(lat2);
  double dphi    = radians(lat2 - lat1);
  double dlambda = radians(lon2 - lon1);

  double a = sin(dphi    / 2.0) * sin(dphi    / 2.0) +
             cos(phi1) * cos(phi2) *
             sin(dlambda / 2.0) * sin(dlambda / 2.0);
  return R * 2.0 * atan2(sqrt(a), sqrt(1.0 - a));
}

// ---------------------------------------------------------------------------
// Linear interpolation between two GPS points
//   t = 0.0  → (lat1, lon1)
//   t = 1.0  → (lat2, lon2)
// ---------------------------------------------------------------------------
void interpolatePoint(double lat1, double lon1,
                      double lat2, double lon2,
                      double t,
                      double* latOut, double* lonOut) {
  *latOut = lat1 + t * (lat2 - lat1);
  *lonOut = lon1 + t * (lon2 - lon1);
}

// ---------------------------------------------------------------------------
// Returns true if all 4 corner coordinates have been set
// ---------------------------------------------------------------------------
bool allCornersSet() {
  for (int i = 0; i < 4; i++) {
    if (!cornerSet[i]) return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Generate boustrophedon (lawnmower) coverage waypoints from corners A-D.
// Results are stored in global wp_lat[], wp_lon[], totalWaypoints.
// ---------------------------------------------------------------------------
void generateCoveragePath() {
  totalWaypoints  = 0;
  current_waypoint = 0;

  double latA = corner_lat[0], lonA = corner_lon[0]; // A — start corner
  double latB = corner_lat[1], lonB = corner_lon[1]; // B — end of 1st sweep
  double latC = corner_lat[2], lonC = corner_lon[2]; // C — end of last sweep
  double latD = corner_lat[3], lonD = corner_lon[3]; // D — final destination

  // BC is the "progression" edge — its length determines how many strips fit
  double lenBC = haversineDistance(latB, lonB, latC, lonC);
  // AD should be the same length (rectangle), but we use BC as the reference
  double lenAD = haversineDistance(latA, lonA, latD, lonD);

  if (lenBC < 0.1) {
    Serial.println("[Path ERR] BC edge is too short to plan a path");
    espSerial.println("ERR:BC edge too short");
    return;
  }

  // Number of sweep strips (include the starting line AB and final line DC)
  int numStrips = (int)(lenBC / STRIP_WIDTH_M) + 1;

  Serial.print("[PathPlan] Strips: "); Serial.print(numStrips);
  Serial.print("  BC len: ");          Serial.print(lenBC, 1);
  Serial.print("m  AD len: ");         Serial.print(lenAD, 1); Serial.println("m");

  for (int i = 0; i < numStrips; i++) {
    if (totalWaypoints + 2 > MAX_WAYPOINTS) {
      Serial.println("[Path WRN] MAX_WAYPOINTS reached — path truncated");
      espSerial.println("WARN:Path truncated");
      break;
    }

    // Normalised position along BC (and AD) for strip i
    double t = (i * STRIP_WIDTH_M) / lenBC;
    if (t > 1.0) t = 1.0;

    double pAD_lat, pAD_lon; // point on the AD edge
    double pBC_lat, pBC_lon; // point on the BC edge

    interpolatePoint(latA, lonA, latD, lonD, t, &pAD_lat, &pAD_lon);
    interpolatePoint(latB, lonB, latC, lonC, t, &pBC_lat, &pBC_lon);

    if (i % 2 == 0) {
      // Even strips: sweep from AD side → BC side  (A→B direction)
      wp_lat[totalWaypoints] = pAD_lat;
      wp_lon[totalWaypoints] = pAD_lon;
      totalWaypoints++;
      wp_lat[totalWaypoints] = pBC_lat;
      wp_lon[totalWaypoints] = pBC_lon;
      totalWaypoints++;
    } else {
      // Odd strips: sweep from BC side → AD side  (B→A direction)
      wp_lat[totalWaypoints] = pBC_lat;
      wp_lon[totalWaypoints] = pBC_lon;
      totalWaypoints++;
      wp_lat[totalWaypoints] = pAD_lat;
      wp_lon[totalWaypoints] = pAD_lon;
      totalWaypoints++;
    }
  }

  // Safety: always make D the very last waypoint if it isn't already
  bool lastIsD = (totalWaypoints > 0 &&
                  fabs(wp_lat[totalWaypoints - 1] - latD) < 0.000010 &&
                  fabs(wp_lon[totalWaypoints - 1] - lonD) < 0.000010);

  if (!lastIsD && totalWaypoints < MAX_WAYPOINTS) {
    wp_lat[totalWaypoints] = latD;
    wp_lon[totalWaypoints] = lonD;
    totalWaypoints++;
    Serial.println("[PathPlan] Appended final waypoint D");
  }

  Serial.print("[PathPlan] Done — "); Serial.print(totalWaypoints);
  Serial.println(" waypoints generated");
  espSerial.print("PATH_READY:"); espSerial.println(totalWaypoints);
}
