"""
Real-Time Fire Detection System
================================
Uses OpenCV HSV color detection to identify fire in webcam feed.
Sends Telegram alerts AND HTTP POST to Crisis Connect backend.

Setup:
    pip install opencv-python numpy requests python-dotenv

Configuration:
    Copy .env.example → .env and fill in your values.

Usage:
    python fire_detection.py

Controls:
    Q  — quit
    S  — toggle sensitivity (high / normal)
    P  — pause / resume detection
    M  — toggle mask view
"""

import cv2
import numpy as np
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import time
import threading
import os
import base64
from datetime import datetime
from collections import deque

# ─────────────────────────────────────────────
#  CONFIGURATION  –  edit .env or export env vars
# ─────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "")

# ── Crisis Connect Backend ────────────────────
BACKEND_URL     = os.getenv("BACKEND_URL", "http://localhost:5000")
AI_SERVICE_KEY  = os.getenv("AI_SERVICE_API_KEY", "crisis_ai_internal_key_2024")
CAMERA_LOCATION = os.getenv("CAMERA_LOCATION", "Main Camera / Front Entrance")

ALERT_COOLDOWN_SECONDS = 30
MIN_FIRE_AREA          = 800
FIRE_FRAME_THRESHOLD   = 3
CAMERA_INDEX           = int(os.getenv("CAMERA_INDEX", "0"))
TARGET_FPS             = 30

# ─────────────────────────────────────────────
#  HSV FIRE COLOUR RANGES
# ─────────────────────────────────────────────
FIRE_HSV_RANGES = [
    (np.array([0,   120, 150], np.uint8), np.array([15,  255, 255], np.uint8)),
    (np.array([165, 120, 150], np.uint8), np.array([180, 255, 255], np.uint8)),
    (np.array([15,  120, 150], np.uint8), np.array([30,  255, 255], np.uint8)),
    (np.array([20,   80, 200], np.uint8), np.array([35,  255, 255], np.uint8)),
]


# ══════════════════════════════════════════════
#  BACKEND NOTIFIER  (Crisis Connect API)
# ══════════════════════════════════════════════
class BackendNotifier:
    """
    Sends HTTP POST to Crisis Connect backend when fire is detected.
    Backend stores the emergency and broadcasts a WebSocket event to all
    connected frontend clients in real-time.
    """

    def __init__(self, base_url: str, api_key: str, location: str):
        self.base_url = base_url.rstrip("/")
        self.api_key  = api_key
        self.location = location
        self.endpoint = f"{self.base_url}/api/fire-alert"
        
        self.session = requests.Session()
        retries = Retry(total=3, backoff_factor=1, status_forcelist=[ 500, 502, 503, 504 ])
        self.session.mount('http://', HTTPAdapter(max_retries=retries))
        self.session.mount('https://', HTTPAdapter(max_retries=retries))
        
        self._check_connectivity()

    def _check_connectivity(self):
        try:
            r = requests.get(f"{self.base_url}/api/health", timeout=3)
            if r.status_code == 200:
                print(f"[Backend] ✅  Connected to Crisis Connect API at {self.base_url}")
            else:
                print(f"[Backend] ⚠️  API responded with status {r.status_code}")
        except Exception:
            print(f"[Backend] ⚠️  Cannot reach backend at {self.base_url} — will retry on alerts.")

    def trigger_emergency(self, frame: np.ndarray, severity: str = "high") -> bool:
        """
        POST /api/emergency/trigger with fire event payload.
        Encodes the camera frame as a base64 JPEG snapshot.
        """
        try:
            # Encode frame as base64 JPEG for the alert snapshot
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            snapshot_b64 = None
            if ok:
                snapshot_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()

            payload = {
                "status": "fire_detected",
                "timestamp": datetime.now().isoformat(),
                "confidence": 0.92,
                "image": snapshot_b64
            }

            headers = {
                "Content-Type": "application/json",
                "x-api-key":    self.api_key,
            }

            r = self.session.post(self.endpoint, json=payload, headers=headers, timeout=8)

            if r.status_code in (200, 201):
                data = r.json()
                eid  = data.get("alert", {}).get("id", "?")
                print(f"[Backend] ✅  Fire alert triggered → id={eid}")
                return True
            else:
                print(f"[Backend] ❌  Trigger failed: {r.status_code} {r.text[:200]}")
                return False

        except requests.exceptions.ConnectionError:
            print("[Backend] ❌  Connection refused — is the backend running?")
            return False
        except Exception as e:
            print(f"[Backend] ❌  Unexpected error: {e}")
            return False


# ══════════════════════════════════════════════
#  TELEGRAM NOTIFIER
# ══════════════════════════════════════════════
class TelegramNotifier:
    def __init__(self, token: str, chat_id: str):
        self.token   = token
        self.chat_id = chat_id
        self.base    = f"https://api.telegram.org/bot{token}"
        self.enabled = (
            bool(token) and bool(chat_id) and
            token   != "YOUR_BOT_TOKEN_HERE" and
            chat_id != "YOUR_CHAT_ID_HERE"
        )
        if not self.enabled:
            print("[Telegram] ⚠  No credentials set — Telegram alerts disabled.")

    def send_message(self, text: str) -> bool:
        if not self.enabled:
            print(f"[Telegram-MOCK] {text}")
            return True
        try:
            r = requests.post(
                f"{self.base}/sendMessage",
                json={"chat_id": self.chat_id, "text": text, "parse_mode": "HTML"},
                timeout=5,
            )
            return r.status_code == 200
        except Exception as e:
            print(f"[Telegram] send_message failed: {e}")
            return False

    def send_photo(self, frame: np.ndarray, caption: str = "") -> bool:
        if not self.enabled:
            return True
        try:
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if not ok:
                return False
            r = requests.post(
                f"{self.base}/sendPhoto",
                data={"chat_id": self.chat_id, "caption": caption},
                files={"photo": ("alert.jpg", buf.tobytes(), "image/jpeg")},
                timeout=10,
            )
            return r.status_code == 200
        except Exception as e:
            print(f"[Telegram] send_photo failed: {e}")
            return False


# ══════════════════════════════════════════════
#  FIRE DETECTOR
# ══════════════════════════════════════════════
class FireDetector:
    def __init__(self, hsv_ranges, min_area=MIN_FIRE_AREA, high_sensitivity=False):
        self.hsv_ranges       = hsv_ranges
        self.min_area         = min_area
        self.high_sensitivity = high_sensitivity
        self.kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        self.kernel_open  = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    def detect(self, frame: np.ndarray):
        blurred = cv2.GaussianBlur(frame, (7, 7), 0)
        hsv     = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

        combined = np.zeros(frame.shape[:2], dtype=np.uint8)
        for lo, hi in self.hsv_ranges:
            combined = cv2.bitwise_or(combined, cv2.inRange(hsv, lo, hi))

        mask = cv2.morphologyEx(combined, cv2.MORPH_OPEN,  self.kernel_open)
        mask = cv2.morphologyEx(mask,     cv2.MORPH_CLOSE, self.kernel_close)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        area_threshold = self.min_area * (0.5 if self.high_sensitivity else 1.0)
        fire_contours  = [c for c in contours if cv2.contourArea(c) >= area_threshold]

        annotated     = frame.copy()
        fire_detected = len(fire_contours) > 0

        for cnt in fire_contours:
            x, y, w, h = cv2.boundingRect(cnt)
            area = cv2.contourArea(cnt)
            cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 0, 255), 2)
            cv2.putText(
                annotated,
                f"FIRE  {int(area)}px",
                (x, max(y - 8, 15)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2,
            )

        return fire_detected, annotated, fire_contours, mask


# ══════════════════════════════════════════════
#  ALERT MANAGER  (cooldown + async dispatch)
# ══════════════════════════════════════════════
class AlertManager:
    def __init__(
        self,
        telegram: TelegramNotifier,
        backend:  BackendNotifier,
        cooldown: int = ALERT_COOLDOWN_SECONDS,
    ):
        self.telegram      = telegram
        self.backend       = backend
        self.cooldown      = cooldown
        self.last_alert_ts = 0.0
        self.alert_count   = 0
        self._lock         = threading.Lock()

    def try_alert(self, frame: np.ndarray) -> bool:
        now = time.time()
        with self._lock:
            if now - self.last_alert_ts < self.cooldown:
                return False
            self.last_alert_ts = now
            self.alert_count  += 1

        threading.Thread(
            target=self._dispatch,
            args=(frame.copy(), self.alert_count),
            daemon=True,
        ).start()
        return True

    def _dispatch(self, frame: np.ndarray, count: int):
        ts  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        msg = (
            f"🔥 <b>FIRE DETECTED!</b>\n"
            f"📅 {ts}\n"
            f"📍 {CAMERA_LOCATION}\n"
            f"🚨 Alert #{count}\n"
            f"📷 Snapshot attached"
        )
        print(f"\n[Alert #{count}] ──────────────────────────")

        # 1. Notify Crisis Connect backend (triggers WebSocket to frontend)
        print(f"[Alert #{count}] → Sending to Crisis Connect backend …")
        backend_ok = self.backend.trigger_emergency(frame)

        # 2. Send Telegram notification (with snapshot)
        print(f"[Alert #{count}] → Sending Telegram notification …")
        tg_ok = self.telegram.send_photo(frame, caption=msg)
        if not tg_ok:
            self.telegram.send_message(msg)

        print(f"[Alert #{count}] Backend={'✅' if backend_ok else '❌'}  Telegram={'✅' if tg_ok else '❌'}")
        print(f"[Alert #{count}] ──────────────────────────\n")

    @property
    def seconds_until_next(self) -> float:
        return max(0.0, self.cooldown - (time.time() - self.last_alert_ts))


# ══════════════════════════════════════════════
#  HUD OVERLAY  (unchanged from original)
# ══════════════════════════════════════════════
def draw_hud(frame, fire_detected, fps, alert_mgr, paused, high_sens, flash_state):
    h, w = frame.shape[:2]
    overlay = frame.copy()

    cv2.rectangle(overlay, (0, h - 55), (w, h), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    cv2.putText(frame, f"FPS: {fps:.1f}", (10, h - 33),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

    sens_txt = "SENS: HIGH" if high_sens else "SENS: NORMAL"
    cv2.putText(frame, sens_txt, (10, h - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 255), 1)

    cv2.putText(frame, f"Alerts: {alert_mgr.alert_count}", (w - 145, h - 33),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

    cd = alert_mgr.seconds_until_next
    if cd > 0:
        cv2.putText(frame, f"Next alert: {cd:.0f}s", (w - 145, h - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (100, 200, 255), 1)

    cv2.putText(frame, f"Backend: {BACKEND_URL}", (10, 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.38, (100, 200, 100), 1)

    if paused:
        cv2.putText(frame, "PAUSED", (w // 2 - 50, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 200, 255), 2)
        return

    if fire_detected and flash_state:
        banner_h = 60
        fire_overlay = frame.copy()
        cv2.rectangle(fire_overlay, (0, 0), (w, banner_h), (0, 0, 200), -1)
        cv2.addWeighted(fire_overlay, 0.55, frame, 0.45, 0, frame)
        cv2.putText(frame, "FIRE DETECTED", (w // 2 - 130, 42),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 50, 255), 3)
    elif not fire_detected:
        cv2.putText(frame, "No fire", (10, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 220, 0), 2)

    cv2.putText(frame, "Q:quit  S:sens  P:pause  M:mask", (w // 2 - 165, h - 33),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (150, 150, 150), 1)


# ══════════════════════════════════════════════
#  MAIN LOOP
# ══════════════════════════════════════════════
def main():
    print("=" * 55)
    print("  Real-Time Fire Detection + Crisis Connect")
    print("=" * 55)

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open camera index {CAMERA_INDEX}.")
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS,          TARGET_FPS)
    cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)

    telegram  = TelegramNotifier(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)
    backend   = BackendNotifier(BACKEND_URL, AI_SERVICE_KEY, CAMERA_LOCATION)
    detector  = FireDetector(FIRE_HSV_RANGES)
    alert_mgr = AlertManager(telegram, backend)

    high_sens        = False
    paused           = False
    consecutive_fire = 0
    fps_deque        = deque(maxlen=30)
    flash_counter    = 0
    show_mask        = False

    print(f"\nBackend URL:  {BACKEND_URL}")
    print(f"Camera:       index={CAMERA_INDEX}, location='{CAMERA_LOCATION}'")
    print(f"Alert cooldown: {ALERT_COOLDOWN_SECONDS}s | Min area: {MIN_FIRE_AREA}px²")
    print("\nControls:  Q=quit  S=sensitivity  P=pause  M=mask\n")

    prev_time = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.05)
            continue

        now = time.time()
        fps_deque.append(1.0 / max(now - prev_time, 1e-6))
        prev_time = now
        fps = sum(fps_deque) / len(fps_deque)

        fire_detected = False
        annotated     = frame.copy()
        mask          = None

        if not paused:
            detector.high_sensitivity = high_sens
            fire_detected, annotated, contours, mask = detector.detect(frame)

            if fire_detected:
                consecutive_fire += 1
            else:
                consecutive_fire = 0

            if consecutive_fire >= FIRE_FRAME_THRESHOLD:
                alert_mgr.try_alert(annotated)

        flash_counter = (flash_counter + 1) % 30
        flash_state   = flash_counter < 15

        draw_hud(
            annotated,
            fire_detected and consecutive_fire >= FIRE_FRAME_THRESHOLD,
            fps, alert_mgr, paused, high_sens, flash_state,
        )

        if show_mask and mask is not None:
            mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
            display  = np.hstack([annotated, mask_bgr])
        else:
            display = annotated

        cv2.imshow("Fire Detection — Crisis Connect", display)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key == ord("s"):
            high_sens = not high_sens
            print(f"[Config] Sensitivity → {'HIGH' if high_sens else 'NORMAL'}")
        elif key == ord("p"):
            paused = not paused
            print(f"[Config] Detection {'PAUSED' if paused else 'RESUMED'}")
        elif key == ord("m"):
            show_mask = not show_mask

    cap.release()
    cv2.destroyAllWindows()
    print(f"\nSession ended. Total alerts sent: {alert_mgr.alert_count}")


if __name__ == "__main__":
    main()
