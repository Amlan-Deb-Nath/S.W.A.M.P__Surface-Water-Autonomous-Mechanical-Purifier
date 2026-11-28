"""
SWAMP Bot - ESP32-CAM Stream Viewer
=====================================
Simple, reliable live feed from the ESP32-CAM.
Fetches JPEG frames from /capture in a loop — same approach
used in eyes.py which is proven to work smoothly.

Usage:
    1. Connect your PC to the 'S.W.A.M.P_BOT' Wi-Fi hotspot.
    2. Run:  python stream_test.py
    3. Press 'q' to quit.
"""

import cv2
import urllib.request
import numpy as np

# ===========================================================
# CONFIGURATION — adjust URL if your firmware differs
# ===========================================================
URL = "http://192.168.4.1/capture"
# Other endpoints you can try if /capture doesn't work:
#   "http://192.168.4.1/cam-hi.jpg"
#   "http://192.168.4.1/cam-lo.jpg"
#   "http://192.168.4.1/cam.bmp"

# ===========================================================
# MAIN
# ===========================================================
cv2.namedWindow("SWAMP Bot | ESP32-CAM Feed  [q to quit]", cv2.WINDOW_AUTOSIZE)
print("Stream started. Press 'q' in the video window to quit.")

while True:
    try:
        img_resp = urllib.request.urlopen(URL)
        imgnp    = np.array(bytearray(img_resp.read()), dtype=np.uint8)
        frame    = cv2.imdecode(imgnp, -1)

        if frame is not None:
            cv2.imshow("SWAMP Bot | ESP32-CAM Feed  [q to quit]", frame)

    except Exception as e:
        print(f"[WARN] Frame error: {e} — retrying...")

    if cv2.waitKey(5) & 0xFF == ord("q"):
        break

cv2.destroyAllWindows()
print("Stream closed.")
