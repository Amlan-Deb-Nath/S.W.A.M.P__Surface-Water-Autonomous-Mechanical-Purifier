"""Generate verified electrical wiring diagram from firmware pinouts.

Sources verified against:
  - src/arduino_mega/SWAMP_Master/SWAMP_Master.ino
  - src/esp32_cam/ModifedWebServer/ModifedWebServer.ino
  - src/esp32_cam/ModifedWebServer/camera_pins.h
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def draw_box(ax, x, y, w, h, title, lines, fc="#f8fafc", ec="#334155", title_fc="#1e293b", step=1.9):
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=0.8",
                         facecolor=fc, edgecolor=ec, linewidth=1.6, zorder=2)
    ax.add_patch(box)
    hdr = FancyBboxPatch((x, y + h - 3.4), w, 3.4, boxstyle="round,pad=0.3,rounding_size=0.6",
                         facecolor=title_fc, edgecolor=ec, linewidth=1.2, zorder=3)
    ax.add_patch(hdr)
    ax.text(x + w / 2, y + h - 1.7, title, color="white", fontsize=9.3, fontweight="bold",
            ha="center", va="center", zorder=4)
    ty = y + h - 4.7
    for ln in lines:
        ax.text(x + 0.9, ty, ln, color="#1e293b", fontsize=7.6, va="top", family="monospace", zorder=4)
        ty -= step


def wire(ax, pts, color, label=None, label_pos=None, lw=1.8, ls="-"):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, linewidth=lw, linestyle=ls, zorder=1)
    ax.annotate("", xy=pts[-1], xytext=pts[-2],
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw), zorder=1)
    if label and label_pos:
        ax.text(label_pos[0], label_pos[1], label, fontsize=7.2, fontweight="bold",
                color=color, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=color, lw=0.6, alpha=0.95), zorder=5)


def main():
    fig, ax = plt.subplots(figsize=(16, 9.6), dpi=180)
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 68)
    ax.axis("off")

    ax.text(50, 65.8, "S.W.A.M.P. Prototype — Verified Electrical & Signal Wiring Diagram",
            fontsize=14, fontweight="bold", ha="center", va="center", color="#0f172a")
    ax.text(50, 63.4, "Pinouts verified against SWAMP_Master.ino (Mega 2560) & ModifedWebServer.ino (ESP32-S3-EYE); pond power setup confirmed",
            fontsize=9, ha="center", va="center", color="#475569")

    # Left column — dedicated power bank above ESP32-S3-EYE
    draw_box(ax, 2.5, 53.5, 24.5, 8.2, "10,000 mAh 20 W Power Bank",
             ["5 V USB (separate ESP32 supply)", "Shares Common GND w/ Mega"],
             fc="#fef3c7", ec="#b45309", title_fc="#92400e", step=2.1)

    draw_box(ax, 2.5, 36.5, 20.5, 13.5, "ESP32-S3-EYE (3.3 V LDO)",
             ["WiFi AP: S.W.A.M.P_BOT", "IP: 192.168.4.1 (:80/:81)",
              "GPIO 21: TX1 (to LLC)", "GPIO 47: RX1 (from LLC)",
              "OV2640 DVP: GPIO 4..18"],
             fc="#eff6ff", ec="#1d4ed8", title_fc="#1e40af", step=1.95)

    draw_box(ax, 27.5, 38.5, 11.5, 11.5, "LLC 3.3V<->5V",
             ["LV: 3.3 V", "HV: 5.0 V", "UART Ch1/Ch2"],
             fc="#fefce8", ec="#a16207", title_fc="#854d0e", step=2.1)

    draw_box(ax, 2.5, 19.5, 23, 14.0, "Navigation Sensors",
             ["GY-NEO-6M GPS (UART 9600)", "  TX->D17, RX->D16, 3.3-5V",
              "GY-271 QMC5883L (I2C 0x0D)", "  SDA->D20, SCL->D21, 3.3V"],
             fc="#f5f3ff", ec="#6d28d9", title_fc="#5b21b6", step=2.1)

    draw_box(ax, 2.5, 4.5, 34, 12.5, "Water Quality Sensors (Bow Probes)",
             ["DS18B20 Waterproof Temp (1-Wire): Pin D8 + 4.7k Ohm to 5V",
              "Analog pH Probe Kit (0-5V): Signal -> A0, 5V, GND",
              "TDS Meter V1.0 (RBD-1717): Signal -> A1, 5V, GND"],
             fc="#ecfeff", ec="#0e7490", title_fc="#155e75", step=2.2)

    # Center column
    draw_box(ax, 43, 27, 23, 29.5, "Arduino Mega 2560 R3 (5 V)",
             ["D2  -> Left BTS7960 LPWM", "D3  -> Left BTS7960 RPWM",
              "D4  -> Right BTS7960 LPWM", "D5  -> Right BTS7960 RPWM",
              "D8  <- DS18B20 (4.7k pullup)", "D16 (TX2) -> NEO-6M RX",
              "D17 (RX2) <- NEO-6M TX", "D18 (TX1) -> LLC -> ESP32",
              "D19 (RX1) <- LLC <- ESP32", "D20/D21: I2C SDA/SCL",
              "A0 <- pH Analog Out", "A1 <- TDS Analog Out"],
             fc="#f0fdf4", ec="#15803d", title_fc="#166534", step=1.95)

    draw_box(ax, 42, 4.5, 26, 14.5, "BTS7960 H-Bridge Drivers (x2)",
             ["Left Driver:  LPWM=D2, RPWM=D3", "Right Driver: LPWM=D4, RPWM=D5",
              "Logic VCC: 5V | Motor VCC: 12V", "Outputs -> Left/Right Gear Motors"],
             fc="#fff1f2", ec="#be123c", title_fc="#9f1239", step=2.2)

    # Right column
    draw_box(ax, 71, 45, 26.5, 11.5, "3S LiPo 11.1V (12V) + Switch + Fuse",
             ["3S 3300 mAh LiPo (CAD: 2200 mAh)", "-> Switch -> Fuse -> 12V Rail",
              "-> UBEC Step-Down (12V -> 5V, 3A)"],
             fc="#fff7ed", ec="#c2410c", title_fc="#9a3412", step=2.1)

    draw_box(ax, 71, 30, 26.5, 12.0, "UBEC 5 V Regulator + Common GND",
             ["5 V Bus -> Mega, BTS7960 Logic,", "  LLC HV, pH, TDS, DS18B20",
              "3.3 V (Mega) -> QMC5883L, LLC LV"],
             fc="#fef2f2", ec="#b91c1c", title_fc="#991b1b", step=2.1)

    draw_box(ax, 73, 5.0, 24.5, 13.5, "12V 300 RPM DC Motors (x2)",
             ["Left Paddle Wheel Gear Motor", "Right Paddle Wheel Gear Motor",
              "Differential PWM Drive"],
             fc="#f8fafc", ec="#334155", title_fc="#1e293b", step=2.2)

    # Wires
    wire(ax, [(12.75, 53.5), (12.75, 50.0)], "#b45309", "5V USB", (17.2, 51.8))
    wire(ax, [(23, 45.5), (27.5, 45.5)], "#2563eb", "3.3V", (25.25, 47.4))
    wire(ax, [(39, 45.5), (43, 45.5)], "#2563eb", "5V UART\n115200", (41.0, 52.0))
    wire(ax, [(43, 41.5), (39, 41.5)], "#16a34a")
    wire(ax, [(27.5, 41.5), (23, 41.5)], "#16a34a")

    wire(ax, [(25.5, 28.0), (43, 35.5)], "#7c3aed", "UART2 9600 / I2C", (34.2, 34.0))
    wire(ax, [(22, 17.0), (43, 30.0)], "#0891b2", "D8, A0, A1", (33.5, 21.8))

    wire(ax, [(55, 27), (55, 19)], "#d97706", "PWM D2..D5", (50.2, 23.0))
    wire(ax, [(68, 11.5), (73, 11.5)], "#ea580c", "12V", (70.5, 13.5))

    wire(ax, [(84.2, 45), (84.2, 42)], "#ea580c")
    wire(ax, [(71, 36.0), (66, 36.0)], "#dc2626", "5V Bus", (68.5, 38.2))
    wire(ax, [(84.2, 30), (84.2, 23), (62, 23), (62, 19)], "#ea580c", "12V Motor Rail", (75, 24.8))

    ax.text(2.5, 1.4, "Rails:  Orange = 12V LiPo  |  Red = 5V UBEC  |  Amber-Brown = 5V USB Power Bank (ESP32)  |  Blue/Green = 115200 UART (LLC)  |  Purple/Teal = Sensors  |  Amber = PWM",
            fontsize=7.6, color="#334155", fontweight="bold")

    png_path = os.path.join(OUT_DIR, "wiring_diagram.png")
    svg_path = os.path.join(OUT_DIR, "wiring_diagram.svg")
    fig.savefig(png_path, dpi=180, bbox_inches="tight")
    fig.savefig(svg_path, bbox_inches="tight")
    plt.close(fig)
    print("Regenerated", png_path, "and", svg_path)


if __name__ == "__main__":
    main()
