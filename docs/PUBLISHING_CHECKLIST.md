# GitHub Publishing & Licensing Checklist (For Author Review)

All repository files are staged locally at the workspace root without modifying your original `CAD/`, `Documents/`, `Master_File/`, `Software/`, or root course documents (which are preserved locally and excluded from Git tracking via `.gitignore`).

## Pre-Push Decisions Awaiting Your Approval

1. **Software, Hardware, and Documentation Licensing (Applied):**
   - Root [LICENSE](../LICENSE) and full SPDX texts in [LICENSES/](../LICENSES/) apply:
     - **Software (`src/`, `analysis/`):** `MIT` (with notice that `src/ai_brain/` depends on `ultralytics`, licensed under `AGPL-3.0`).
     - **Hardware CAD & Wiring (`hardware/`):** `CERN-OHL-P-2.0`.
     - **Documentation, Photos & Datasets (`README.md`, `docs/`, `data/`, `assets/`):** `CC-BY-4.0`.
2. **Large Binary Handling (`~42 MB` total curated binaries):**
   - Total size of `hardware/cad/exports/Swamp_Assem_5.0.step` (`18.4 MB`), `src/ai_brain/best.pt` (`6.25 MB`), STLs (`~6.7 MB`), and Pack-and-Go native files (`~13 MB`) is well below GitHub's `100 MB` per-file hard limit, so standard Git works out of the box. Enable Git LFS if you anticipate frequent CAD/model revisions.
3. **Wi-Fi Credentials in `ModifedWebServer.ino`:**
   - Currently uses default local hotspot credentials `SSID = "S.W.A.M.P_BOT"` and `password = "swampbot"`. Confirm you are happy publishing these as documented default prototype credentials.
4. **Published Repository (Author Approved for Paper Citation):**
   - Live remote: `https://github.com/Amlan-Deb-Nath/S.W.A.M.P__Surface-Water-Autonomous-Mechanical-Purifier.git`
   - Author confirmed consent to include the GitHub repository link in the paper once final fixes are pushed.
