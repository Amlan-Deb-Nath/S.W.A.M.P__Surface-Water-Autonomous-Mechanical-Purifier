import tkinter as tk
from tkinter import ttk, messagebox
import csv
import sys
import os
import argparse
import numpy as np
import matplotlib
if "--export-dir" in sys.argv:
    matplotlib.use("Agg")
else:
    matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib import rcParams
from datetime import datetime

# ─── Global style ────────────────────────────────────────────────────────────
plt.style.use("default")
rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "black",
    "axes.labelcolor": "black",
    "xtick.color": "black",
    "ytick.color": "black",
    "grid.color": "black",
    "figure.facecolor": "#ffffff",
    "axes.facecolor": "#ffffff",
    "text.color": "black",
})

# ─── CLI argument: allow launcher or CLI to pass a custom CSV path ───────────
_DEFAULT_CSV = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw", "SWAMP_Telemetry_2026-09-17_run.csv")
)
_parser = argparse.ArgumentParser(description="S.W.A.M.P Sensor Data Plotter")
_parser.add_argument(
    "--csv",
    default=_DEFAULT_CSV,
    help="Path to the sensor CSV file to load",
)
_parser.add_argument(
    "--export-dir",
    default=None,
    help="Headless mode: save all plots as PNGs to this directory and exit",
)
_args, _ = _parser.parse_known_args()
CSV_PATH = _args.csv
EXPORT_DIR = _args.export_dir

# ─── Colour palette ──────────────────────────────────────────────────────────
ACCENT_BLUE   = "blue"
ACCENT_RED    = "red"
ACCENT_GREEN  = "green"
ACCENT_VIOLET = "violet"
ACCENT_ORANGE = "darkorange"


# ─── Data loader ─────────────────────────────────────────────────────────────
def load_data():
    times, lats, lons, mag_dirs, mag_angles, elevs, phs, tds_vals, temps, timestamps = \
        [], [], [], [], [], [], [], [], [], []
    with open(CSV_PATH, "r") as f:
        reader = csv.reader(f)
        next(reader)  # Skip header
        for row in reader:
            if len(row) >= 9:
                try:
                    time_val      = row[1]
                    timestamp_val = row[0]
                    mag_dir       = row[4]

                    def parse_float(val):
                        try:
                            return float(val)
                        except (ValueError, TypeError):
                            return None

                    lat       = parse_float(row[2])
                    lon       = parse_float(row[3])
                    mag_angle = parse_float(row[5])
                    elev      = parse_float(row[6])
                    ph        = parse_float(row[7])
                    tds       = parse_float(row[8])
                    temp      = parse_float(row[9]) if len(row) >= 10 else None

                    # Noise rejection filters
                    if lat is not None and lon is not None:
                        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180) or (lat == 0.0 and lon == 0.0):
                            lat = None
                            lon = None
                    if ph is not None:
                        if not (0 <= ph <= 14):
                            ph = None
                    if tds is not None:
                        if tds < 0:
                            tds = None
                    if temp is not None:
                        if not (-10 <= temp <= 100):   # sanity range for water temp
                            temp = None

                    times.append(time_val)
                    lats.append(lat)
                    lons.append(lon)
                    mag_dirs.append(mag_dir)
                    mag_angles.append(mag_angle)
                    elevs.append(elev)
                    phs.append(ph)
                    tds_vals.append(tds)
                    temps.append(temp)
                    timestamps.append(timestamp_val)
                except Exception:
                    pass
    return times, lats, lons, mag_dirs, mag_angles, elevs, phs, tds_vals, temps, timestamps


def times_to_seconds(times):
    """Convert HH:MM:SS strings to elapsed seconds from first entry."""
    t0 = None
    secs = []
    for t in times:
        dt = datetime.strptime(t, "%H:%M:%S")
        total = dt.hour * 3600 + dt.minute * 60 + dt.second
        if t0 is None:
            t0 = total
        secs.append(total - t0)
    return np.array(secs, dtype=float)


def remove_outliers_zscore(x, y, threshold=2.0):
    """Remove data points where y is more than 'threshold' standard deviations from the mean."""
    x = np.array(x)
    y = np.array(y)
    if len(y) < 3:
        return x, y
    mean_y = np.mean(y)
    std_y  = np.std(y)
    if std_y == 0:
        return x, y
    mask = np.abs((y - mean_y) / std_y) < threshold
    return x[mask], y[mask]


# ─── Plot helpers ─────────────────────────────────────────────────────────────
def style_axes(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=15, fontweight="bold", color="black", pad=14)
    ax.set_xlabel(xlabel, fontsize=11, color="black", labelpad=8)
    ax.set_ylabel(ylabel, fontsize=11, color="black", labelpad=8)
    ax.grid(True, linestyle="-", linewidth=1.0, color="black", alpha=0.2)
    ax.tick_params(colors="black", labelsize=9)
    for spine in ax.spines.values():
        spine.set_edgecolor("black")


def add_average_line(ax, x_num, y_arr, color):
    mean_val = np.mean(y_arr)
    std_val  = np.std(y_arr)
    label    = f"Average: y = {mean_val:.2f} +/- {std_val:.2f}"
    ax.axhline(mean_val, color=color, linewidth=2.2, linestyle="--", zorder=5, label=label)
    ax.fill_between(x_num, mean_val - std_val, mean_val + std_val,
                    color=color, alpha=0.15, zorder=1, label="+/-1 Std Dev")


def make_x_ticks(ax, x_num, times, max_ticks=10):
    span = x_num[-1] - x_num[0]
    step = max(1, int(np.ceil(span / max_ticks)))
    tick_vals   = np.arange(x_num[0], x_num[-1] + 1, step)
    tick_labels = []
    for tv in tick_vals:
        idx = int(np.searchsorted(x_num, tv))
        idx = min(idx, len(times) - 1)
        tick_labels.append(times[idx])
    ax.set_xticks(tick_vals)
    ax.set_xticklabels(tick_labels, rotation=35, ha="right", fontsize=8)


def _finish_figure(fig, filename):
    if EXPORT_DIR:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        out_path = os.path.join(EXPORT_DIR, filename)
        fig.savefig(out_path, dpi=180, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {out_path}")
    else:
        plt.show()


# ─── Individual plot functions ────────────────────────────────────────────────
def plot_scatter(lons, lats, c_vals, title, clabel, cmap="plasma", out_name="scatter.png"):
    fig, ax = plt.subplots(figsize=(9, 6.5))
    sc = ax.scatter(lons, lats, c=c_vals, cmap=cmap,
                    s=110, edgecolors="#222", linewidths=0.6, alpha=0.92, zorder=3)
    cbar = fig.colorbar(sc, ax=ax, pad=0.02)
    cbar.set_label(clabel, fontsize=10, color="black")
    cbar.ax.yaxis.set_tick_params(color="black")
    plt.setp(cbar.ax.yaxis.get_ticklabels(), color="black")
    x_m = (max(lons) - min(lons)) * 0.12 if max(lons) != min(lons) else 0.001
    y_m = (max(lats) - min(lats)) * 0.12 if max(lats) != min(lats) else 0.001
    ax.set_xlim(min(lons) - x_m, max(lons) + x_m)
    ax.set_ylim(min(lats) - y_m, max(lats) + y_m)
    style_axes(ax, title, "Longitude", "Latitude")
    fig.tight_layout()
    _finish_figure(fig, out_name)


def plot_trajectory(lons, lats, mag_angles, title, out_name="trajectory_heading.png"):
    fig, ax = plt.subplots(figsize=(9, 6.5))
    ax.plot(lons, lats, color="gray", linestyle="--", zorder=1, label="Path")
    math_angles = np.radians(90 - np.array(mag_angles))
    u = np.cos(math_angles)
    v = np.sin(math_angles)
    ax.quiver(lons, lats, u, v, color="blue", pivot="mid", zorder=4,
              scale=36, width=0.0033, label="Heading")
    ax.scatter(lons, lats, color="red", s=30, zorder=3,
               edgecolors="black", linewidths=0.5, label="Waypoint")
    for i, (lon, lat) in enumerate(zip(lons, lats)):
        ax.annotate(str(i + 1), (lon, lat), textcoords="offset points",
                    xytext=(4, 4), fontsize=8, color="darkred", zorder=4)
    ax.scatter(lons[0],  lats[0],  color="green", s=100, marker="s", zorder=5,
               edgecolors="black", label="Start")
    ax.scatter(lons[-1], lats[-1], color="red",   s=100, marker="s", zorder=5,
               edgecolors="black", label="End")
    x_m = (max(lons) - min(lons)) * 0.12 if max(lons) != min(lons) else 0.001
    y_m = (max(lats) - min(lats)) * 0.12 if max(lats) != min(lats) else 0.001
    ax.set_xlim(min(lons) - x_m, max(lons) + x_m)
    ax.set_ylim(min(lats) - y_m, max(lats) + y_m)
    style_axes(ax, title, "Longitude", "Latitude")
    ax.legend(fontsize=9, facecolor="#ffffff", edgecolor="black", labelcolor="black", loc="best")
    fig.tight_layout()
    _finish_figure(fig, out_name)


def plot_time_series_with_average(times, y_vals, title, ylabel, data_color, avg_color, filter_outliers=True, out_name="timeseries.png"):
    x_full = times_to_seconds(times)
    if filter_outliers:
        x_num, y_arr = remove_outliers_zscore(x_full, y_vals, threshold=2.0)
        title += " (Z-Score Filtered)"
    else:
        x_num = x_full
        y_arr = np.array(y_vals)
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.plot(x_num, y_arr, color=data_color, linewidth=1.5, alpha=0.55, zorder=2, label="Filtered Data")
    ax.scatter(x_num, y_arr, color=data_color, s=55, zorder=3,
               edgecolors="#111", linewidths=0.5, alpha=0.95)
    add_average_line(ax, x_num, y_arr, avg_color)
    if len(x_num) > 0:
        ax.set_xlim(x_num[0] - 0.5, x_num[-1] + 0.5)
    make_x_ticks(ax, x_full, times)
    style_axes(ax, title, "Time (HH:MM:SS)", ylabel)
    ax.legend(fontsize=9, facecolor="#ffffff", edgecolor="black", labelcolor="black", loc="best")
    fig.tight_layout()
    _finish_figure(fig, out_name)


def plot_line_generic(times, y_vals, title, ylabel, line_label, color=ACCENT_GREEN, filter_outliers=False, out_name="line.png"):
    x_full = times_to_seconds(times)
    if filter_outliers:
        x_num, y_arr = remove_outliers_zscore(x_full, y_vals, threshold=2.5)
        title += " (Z-Score Filtered)"
    else:
        x_num = x_full
        y_arr = np.array(y_vals)
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.fill_between(x_num, y_arr, alpha=0.22, color=color)
    ax.plot(x_num, y_arr, color=color, linewidth=2, zorder=3, label=line_label)
    ax.scatter(x_num, y_arr, color=color, s=50, zorder=4,
               edgecolors="black", linewidths=0.5)
    make_x_ticks(ax, x_full, times)
    style_axes(ax, title, "Time (HH:MM:SS)", ylabel)
    ax.legend(fontsize=9, facecolor="#ffffff", edgecolor="black", labelcolor="black")
    fig.tight_layout()
    _finish_figure(fig, out_name)


# ─── Button callback ──────────────────────────────────────────────────────────
def get_valid_data(*arrays):
    valid_rows = []
    for i in range(len(arrays[0])):
        if all(arr[i] is not None for arr in arrays):
            valid_rows.append(i)
    return tuple([arr[i] for i in valid_rows] for arr in arrays)


def run_plot(choice):
    times, lats, lons, mag_dirs, mag_angles, elevs, phs, tds_vals, temps, _ = load_data()
    if not times:
        if EXPORT_DIR:
            raise RuntimeError(f"No valid data found in: {CSV_PATH}")
        messagebox.showerror("Error", f"No valid data found in:\n{CSV_PATH}")
        return

    if choice == "Bot Trajectory & Heading":
        v_lons, v_lats, v_mags = get_valid_data(lons, lats, mag_angles)
        if v_lons:
            plot_trajectory(v_lons, v_lats, v_mags, "Bot Trajectory & Heading (GPS + Magnetometer)",
                            out_name="trajectory_heading.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid trajectory data to plot.")
    elif choice == "GPS vs pH":
        v_lons, v_lats, v_phs = get_valid_data(lons, lats, phs)
        if v_lons:
            plot_scatter(v_lons, v_lats, v_phs, "GPS Coordinates - pH Level", "pH Level",
                         cmap="plasma", out_name="gps_vs_ph.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid GPS and pH data to plot.")
    elif choice == "GPS vs TDS":
        v_lons, v_lats, v_tds = get_valid_data(lons, lats, tds_vals)
        if v_lons:
            plot_scatter(v_lons, v_lats, v_tds, "GPS Coordinates - TDS", "TDS (ppm)",
                         cmap="cividis", out_name="gps_vs_tds.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid GPS and TDS data to plot.")
    elif choice == "GPS vs Elevation":
        v_lons, v_lats, v_elevs = get_valid_data(lons, lats, elevs)
        if v_lons:
            plot_scatter(v_lons, v_lats, v_elevs, "GPS Coordinates - Elevation", "Elevation (m)",
                         cmap="viridis", out_name="gps_vs_elevation.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid GPS and Elevation data to plot.")
    elif choice == "GPS vs Temperature":
        v_lons, v_lats, v_temps = get_valid_data(lons, lats, temps)
        if v_lons:
            plot_scatter(v_lons, v_lats, v_temps, "GPS Coordinates - Temperature", "Temp (C)",
                         cmap="inferno", out_name="gps_vs_temperature.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid GPS and Temperature data to plot.")
    elif choice == "Time vs pH":
        v_times, v_phs = get_valid_data(times, phs)
        if v_times:
            plot_time_series_with_average(
                v_times, v_phs, "pH vs Time (Average Model)", "pH Level",
                ACCENT_GREEN, ACCENT_VIOLET, out_name="time_vs_ph.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid Time and pH data to plot.")
    elif choice == "Time vs TDS":
        v_times, v_tds = get_valid_data(times, tds_vals)
        if v_times:
            plot_time_series_with_average(
                v_times, v_tds, "TDS vs Time (Average Model)", "TDS (ppm)",
                ACCENT_BLUE, ACCENT_RED, out_name="time_vs_tds.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid Time and TDS data to plot.")
    elif choice == "Time vs Temperature":
        v_times, v_temps = get_valid_data(times, temps)
        if v_times:
            plot_time_series_with_average(
                v_times, v_temps, "Temperature vs Time (Average Model)", "Temp (C)",
                ACCENT_ORANGE, ACCENT_RED, out_name="time_vs_temperature.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid Time and Temperature data to plot.")
    elif choice == "Time vs Elevation":
        v_times, v_elevs = get_valid_data(times, elevs)
        if v_times:
            plot_line_generic(v_times, v_elevs, "Time vs Elevation", "Elevation (m)",
                              "Elevation", ACCENT_GREEN, out_name="time_vs_elevation.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid Time and Elevation data to plot.")
    elif choice == "Time vs Mag. Angle":
        v_times, v_mags = get_valid_data(times, mag_angles)
        if v_times:
            plot_line_generic(v_times, v_mags, "Time vs Magnetometer Angle", "Angle (deg)",
                              "Mag. Angle", ACCENT_BLUE, out_name="time_vs_mag_angle.png")
        elif not EXPORT_DIR:
            messagebox.showinfo("No Data", "No valid Time and Mag. Angle data to plot.")


def on_plot_click():
    run_plot(combo.get())


_ALL_CHOICES = [
    "Bot Trajectory & Heading",
    "GPS vs pH",
    "GPS vs TDS",
    "GPS vs Elevation",
    "GPS vs Temperature",
    "Time vs pH",
    "Time vs TDS",
    "Time vs Temperature",
    "Time vs Elevation",
    "Time vs Mag. Angle",
]

if EXPORT_DIR:
    for _ch in _ALL_CHOICES:
        run_plot(_ch)
    sys.exit(0)


# ─── GUI ──────────────────────────────────────────────────────────────────────
BG_DARK   = "#f5f5f5"
BG_PANEL  = "#e0e0e0"
BG_CARD   = "#ffffff"
FG_TEXT   = "black"
FG_MUTED  = "#333333"
BTN_BG    = "blue"
BTN_FG    = "white"
BTN_HOVER = "darkblue"

root = tk.Tk()
root.title("Sensor Data Plotter")
root.geometry("480x360")
root.resizable(False, False)
root.configure(bg=BG_DARK)
root.eval("tk::PlaceWindow . center")

# Header bar
header = tk.Frame(root, bg=BG_PANEL, height=56)
header.pack(fill="x")
header.pack_propagate(False)
tk.Label(header, text="\u29c6", font=("Segoe UI", 20), bg=BG_PANEL,
         fg=BTN_BG).pack(side="left", padx=(18, 6), pady=8)
tk.Label(header, text="Sensor Data Plotter",
         font=("Segoe UI", 14, "bold"), bg=BG_PANEL, fg=FG_TEXT).pack(side="left", pady=8)
tk.Label(header, text="v4.0", font=("Segoe UI", 9),
         bg=BG_PANEL, fg=FG_MUTED).pack(side="left", padx=6, pady=8)

# Accent divider
tk.Frame(root, bg=BTN_BG, height=2).pack(fill="x")

# CSV path indicator — shows which file will be loaded
csv_lbl = tk.Label(root, text=f"CSV: {os.path.basename(CSV_PATH)}",
                   font=("Segoe UI", 8), bg=BG_DARK, fg=FG_MUTED, anchor="w", padx=36)
csv_lbl.pack(fill="x", pady=(6, 0))

# Body
body = tk.Frame(root, bg=BG_DARK, padx=36, pady=16)
body.pack(fill="both", expand=True)

tk.Label(body, text="Select a visualisation",
         font=("Segoe UI", 11, "bold"), bg=BG_DARK, fg=FG_TEXT).pack(anchor="w")
tk.Label(body, text="Trajectory \u2022 Magnetometer \u2022 Temperature \u2022 Z-Score Outlier Filter",
         font=("Segoe UI", 8), bg=BG_DARK, fg=FG_MUTED).pack(anchor="w", pady=(2, 12))

# Styled combobox
s = ttk.Style()
s.theme_use("clam")
s.configure("Modern.TCombobox",
             fieldbackground=BG_CARD, background=BG_CARD,
             foreground=FG_TEXT, selectbackground=BG_CARD,
             selectforeground=FG_TEXT, arrowcolor=BTN_BG,
             bordercolor="#444", relief="flat", padding=(8, 6))
s.map("Modern.TCombobox",
      fieldbackground=[("readonly", BG_CARD)],
      foreground=[("readonly", FG_TEXT)],
      background=[("active", BG_CARD)])

options = [
    "Bot Trajectory & Heading",
    "GPS vs pH",
    "GPS vs TDS",
    "GPS vs Elevation",
    "GPS vs Temperature",
    "Time vs pH",
    "Time vs TDS",
    "Time vs Temperature",
    "Time vs Elevation",
    "Time vs Mag. Angle",
]
combo = ttk.Combobox(body, values=options, state="readonly",
                     width=34, font=("Segoe UI", 10), style="Modern.TCombobox")
combo.set("Bot Trajectory & Heading")
combo.pack(fill="x", pady=(0, 20))

# Button
btn = tk.Button(body, text="  \u25b6   Generate Plot  ",
                command=on_plot_click,
                font=("Segoe UI", 11, "bold"),
                bg=BTN_BG, fg=BTN_FG,
                activebackground=BTN_HOVER, activeforeground=BTN_FG,
                relief="flat", bd=0, cursor="hand2",
                padx=14, pady=9)
btn.pack(fill="x")
btn.bind("<Enter>", lambda e: btn.config(bg=BTN_HOVER))
btn.bind("<Leave>", lambda e: btn.config(bg=BTN_BG))

root.mainloop()
