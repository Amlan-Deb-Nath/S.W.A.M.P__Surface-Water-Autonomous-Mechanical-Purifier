# GitHub Publishing & Licensing Checklist

This repository is published at `https://github.com/Amlan-Deb-Nath/S.W.A.M.P__Surface-Water-Autonomous-Mechanical-Purifier.git`. Working archives (`CAD/`, `Documents/`, `Master_File/`, `Software/`, `.venv/`, and local `.docx` drafts) are kept outside Git tracking.

## Status Summary

1. **Software, Hardware, and Documentation Licensing (Applied):**
   - Root [LICENSE](../LICENSE) and full SPDX texts in [LICENSES/](../LICENSES/) apply:
     - **Software (`src/`, `analysis/`):** `MIT` (with notice that `src/ai_brain/` depends on `ultralytics`, licensed under `AGPL-3.0`).
     - **Hardware CAD & Wiring (`hardware/`):** `CERN-OHL-P-2.0`.
     - **Documentation, Photos & Datasets (`README.md`, `docs/`, `data/`, `assets/`):** `CC-BY-4.0`.
2. **Large Binary Handling (`~42 MB` total curated binaries):**
   - Total size of `hardware/cad/exports/Swamp_Assem_5.0.step` (`18.4 MB`), `src/ai_brain/best.pt` (`6.25 MB`), STLs (`~6.7 MB`), and Pack-and-Go native files (`~13 MB`) is well below GitHub's `100 MB` per-file hard limit, so standard Git works out of the box. Enable Git LFS if you anticipate frequent CAD/model revisions.
3. **Wi-Fi Credentials in `ModifedWebServer.ino`:**
   - Uses default local hotspot credentials `SSID = "S.W.A.M.P_BOT"` and `password = "swampbot"` (documented prototype defaults, no cloud secrets).
4. **Remaining Reproducibility Items (Optional Follow-Up):**
   - Archive the `/content/Trash-2` YOLO dataset (`1,855` burst frames captured, `1,642` labeled in Roboflow, split `1,149 / 329 / 164` train/val/test; `4` faulty labels skipped), split manifest, and held-out test-set scores (not stored in this repository; checkpoint metadata is documented in [README.md](../README.md)).
   - Publish a complete itemized bill of materials (including items currently bundled in the `BDT 28,755` category ledger), a weighing/draft photo confirming the `7.2 kg` mass and in-water draft, and planned waypoints in future field logs.
   - Install wheel guards, a Wi-Fi/command-loss watchdog, and an independent emergency stop before further public trials.
