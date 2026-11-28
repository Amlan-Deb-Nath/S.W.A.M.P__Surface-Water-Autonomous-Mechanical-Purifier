"""Generate headline field-trial figures for S.W.A.M.P. from raw telemetry CSVs.

Reads:
  - data/raw/sensor_data_2026-09-10_run1.csv (1,405 records, Jagannath Hall pond)
  - data/raw/SWAMP_Telemetry_2026-09-17_run.csv (218 records, Jagannath Hall pond)

Outputs:
  - assets/results_field_survey.png
"""

import csv
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CSV_SEP10 = os.path.join(ROOT, "data", "raw", "sensor_data_2026-09-10_run1.csv")
CSV_SEP17 = os.path.join(ROOT, "data", "raw", "SWAMP_Telemetry_2026-09-17_run.csv")
OUT_PATH = os.path.join(ROOT, "assets", "results_field_survey.png")

# Survey area corners recorded on the control dashboard (A01_Poster_S.W.A.M.P.pdf / S.W.A.M.P.pptx slide 12)
CORNERS = {
    "A": (23.729380, 90.393669),
    "B": (23.729368, 90.393272),
    "C": (23.728973, 90.393655),
    "D": (23.728983, 90.393311),
}

EARTH_R = 6371000.0


def to_local_meters(lat, lon, lat0, lon0):
    dlat = math.radians(lat - lat0)
    dlon = math.radians(lon - lon0)
    east = dlon * math.cos(math.radians(lat0)) * EARTH_R
    north = dlat * EARTH_R
    return east, north


def load_csv(path):
    lats, lons, tds, temps, mags = [], [], [], [], []
    with open(path, "r", encoding="utf-8") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            try:
                lat = float(row[2])
                lon = float(row[3])
                if lat == 0.0 and lon == 0.0:
                    continue
                mag = float(row[5])
                td = float(row[8])
                tp = float(row[9]) if len(row) > 9 else np.nan
                lats.append(lat)
                lons.append(lon)
                mags.append(mag)
                tds.append(td)
                temps.append(tp)
            except (ValueError, IndexError):
                continue
    return np.array(lats), np.array(lons), np.array(tds), np.array(temps), np.array(mags)


def main():
    lat0, lon0 = CORNERS["A"]
    lats10, lons10, tds10, _, _ = load_csv(CSV_SEP10)
    e10, n10 = zip(*[to_local_meters(la, lo, lat0, lon0) for la, lo in zip(lats10, lons10)])
    e10, n10 = np.array(e10), np.array(n10)

    lats17, lons17, tds17, temps17, mags17 = load_csv(CSV_SEP17)
    e17, n17 = zip(*[to_local_meters(la, lo, lat0, lon0) for la, lo in zip(lats17, lons17)])
    e17, n17 = np.array(e17), np.array(n17)

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.6), constrained_layout=True)
    fig.patch.set_facecolor("white")

    # Panel A: 10 Sep mixed autonomous/field run inside A-B-C-D boundary
    ax = axes[0]
    poly_keys = ["A", "B", "D", "C", "A"]
    pe, pn = zip(*[to_local_meters(*CORNERS[k], lat0, lon0) for k in poly_keys])
    ax.plot(pe, pn, "k--", linewidth=1.3, label="Survey Zone (A-B-C-D)")
    offsets = {
        "A": (1.2, 1.2),
        "B": (-3.2, 1.2),
        "C": (1.2, -2.5),
        "D": (1.2, 1.4),
    }
    for k, (la, lo) in CORNERS.items():
        ce, cn = to_local_meters(la, lo, lat0, lon0)
        dx, dy = offsets[k]
        ax.text(ce + dx, cn + dy, k, fontsize=10, fontweight="bold")

    sc1 = ax.scatter(e10, n10, c=tds10, cmap="viridis", s=16, alpha=0.88, vmin=102, vmax=109)
    cb1 = fig.colorbar(sc1, ax=ax, pad=0.02)
    cb1.set_label("TDS (ppm)", fontsize=10)
    ax.set_title("10 Sep 2026 Run 1: GPS Track & TDS (n = 1,366 valid fixes)", fontsize=11, fontweight="bold")
    ax.set_xlabel("East of Corner A (m)", fontsize=10)
    ax.set_ylabel("North of Corner A (m)", fontsize=10)
    ax.set_xlim(-46, 10)
    ax.set_ylim(-53, 7)
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="lower left", fontsize=8.5)

    # Panel B: 17 Sep run trajectory, heading vectors, and TDS
    ax2 = axes[1]
    ax2.plot(pe, pn, "k--", linewidth=1.1, alpha=0.45, label="Survey Zone (A-B-C-D)")
    ax2.plot(e17, n17, color="#777777", linestyle="-", linewidth=0.9, alpha=0.7, label="GPS Track")
    sc2 = ax2.scatter(e17, n17, c=tds17, cmap="cividis", s=26, edgecolors="#222", linewidths=0.35, zorder=3)
    step = 6
    ang = np.radians(90.0 - mags17[::step])
    ax2.quiver(e17[::step], n17[::step], np.cos(ang), np.sin(ang),
               color="#1f4e78", scale=28, width=0.004, zorder=4, label="Compass Heading (1/6)")
    ax2.scatter(e17[0], n17[0], color="green", marker="s", s=70, edgecolor="black", zorder=5, label="Start")
    ax2.scatter(e17[-1], n17[-1], color="red", marker="s", s=70, edgecolor="black", zorder=5, label="End")
    cb2 = fig.colorbar(sc2, ax=ax2, pad=0.02)
    cb2.set_label("TDS (ppm)", fontsize=10)
    ax2.set_title("17 Sep 2026 Run: Track, Heading & TDS (n = 218 valid fixes)", fontsize=11, fontweight="bold")
    ax2.set_xlabel("East of Corner A (m)", fontsize=10)
    ax2.set_ylabel("North of Corner A (m)", fontsize=10)
    ax2.set_xlim(-46, 25)
    ax2.set_ylim(-53, 14)
    ax2.set_aspect("equal", adjustable="box")
    ax2.grid(True, alpha=0.25)
    ax2.legend(loc="lower left", fontsize=8.5)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    fig.savefig(OUT_PATH, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Generated {OUT_PATH}")


if __name__ == "__main__":
    main()
