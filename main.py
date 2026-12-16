"""Hand Scroll Controller — menu-bar background app.

Author: Umayr Habib
GitHub: https://github.com/Umayrhabib343

Runs quietly in the menu bar (no Dock icon, no preview window) and scrolls the
window under your mouse based on your hand position seen through the webcam.

Features
--------
* Menu-bar icon with On/Off toggle and Quit.
* Low battery drain: small capture resolution, a modest frame rate, and an
  adaptive loop that nearly idles when no hand is in view.
* Gestures: hand above middle = scroll up, below = scroll down, fist = pause,
  pinch (thumb+index) = press the Like key (L).
"""

import os
import time
import traceback

import cv2
import mediapipe as mp
import pyautogui
import rumps

# pyautogui setup --------------------------------------------------------------
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

mp_hands = mp.solutions.hands

LOG_PATH = os.path.expanduser("~/HandGestureControl/app.log")


def log(msg):
    try:
        with open(LOG_PATH, "a") as f:
            f.write(time.strftime("%H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def request_camera_access():
    """Explicitly ask macOS for camera access so the permission prompt appears.

    Best-effort: triggers the AVFoundation dialog but never blocks the camera
    path if it fails. Returns the authorization status int (3 == authorized),
    or -1 if AVFoundation could not be used.
    """
    try:
        import AVFoundation
        AVMediaTypeVideo = "vide"
        status = AVFoundation.AVCaptureDevice.authorizationStatusForMediaType_(
            AVMediaTypeVideo)
        # 0 = notDetermined, 1 = restricted, 2 = denied, 3 = authorized
        log("AVFoundation auth status = %s" % status)
        if status == 0:
            AVFoundation.AVCaptureDevice.requestAccessForMediaType_completionHandler_(
                AVMediaTypeVideo, lambda granted: log("request granted=%s" % granted))
        return status
    except Exception:
        log("AVFoundation request FAILED:\n" + traceback.format_exc())
        return -1


# --- Tuning ------------------------------------------------------------------
CAPTURE_W, CAPTURE_H = 640, 480   # proven-reliable capture size
ACTIVE_INTERVAL = 0.07            # ~14 fps while a hand is being tracked
IDLE_INTERVAL = 0.20             # ~5 fps when no hand has been seen for a while
IDLE_AFTER = 2.0                 # seconds without a hand before we slow down

DEAD_ZONE = 0.09                 # band around the middle with no scroll
MAX_SCROLL = 6                   # scroll "clicks" per frame at full extension
PINCH_RATIO = 0.45               # thumb-index distance (vs hand size) = pinch


# ---------------------------------------------------------------------------
# Gesture recognition
# ---------------------------------------------------------------------------

def _dist(a, b):
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def _hand_size(lm):
    return _dist(lm.landmark[0], lm.landmark[9]) + 1e-6


def is_fist(lm):
    wrist = lm.landmark[0]
    folded = 0
    for tip in (8, 12, 16, 20):
        if _dist(lm.landmark[tip], wrist) < _dist(lm.landmark[tip - 2], wrist):
            folded += 1
    return folded >= 3


def is_pinch(lm):
    return _dist(lm.landmark[4], lm.landmark[8]) < PINCH_RATIO * _hand_size(lm)


def scroll_for_position(y):
    offset = y - 0.5
    if abs(offset) <= DEAD_ZONE:
        return
    span = 0.5 - DEAD_ZONE
    magnitude = min(1.0, (abs(offset) - DEAD_ZONE) / span)
    clicks = max(1, int(round(magnitude * MAX_SCROLL)))
    pyautogui.scroll(clicks if offset < 0 else -clicks)


# ---------------------------------------------------------------------------
# The menu-bar application
# ---------------------------------------------------------------------------

class HandScrollApp(rumps.App):
    def __init__(self):
        super().__init__("✋", quit_button=None)

        # Accessory activation policy: no Dock icon, but (unlike a pure
        # LSUIElement agent) the app can still present system prompts such as
        # the camera-permission dialog.
        try:
            from AppKit import NSApplication
            NSApplication.sharedApplication().setActivationPolicy_(1)  # Accessory
        except Exception:
            log("could not set accessory policy:\n" + traceback.format_exc())

        self.enabled = True

        self._item_status = rumps.MenuItem("Starting…")
        self._item_toggle = rumps.MenuItem("Turn Off", callback=self._toggle_enabled)
        self.menu = [
            self._item_status,
            None,
            self._item_toggle,
            None,
            rumps.MenuItem("Quit", callback=rumps.quit_application),
        ]

        self._cap = None
        self._hands = None

        self._pinch_active = False
        self._last_hand_time = 0.0
        self._tick_skip = 0
        self._open_attempts = 0

        log("=== app start ===")
        # Fire the macOS camera-permission prompt right away.
        request_camera_access()

        self._timer = rumps.Timer(self._tick, ACTIVE_INTERVAL)
        self._timer.start()

    # -- camera / model lazy setup ------------------------------------------
    def _ensure_camera(self):
        if self._cap is not None and self._cap.isOpened():
            return True
        # Best-effort prompt, but DON'T gate the camera open on it.
        status = request_camera_access()
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAPTURE_W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAPTURE_H)
        opened = cap.isOpened()
        ok = False
        if opened:
            ok, _ = cap.read()
        self._open_attempts += 1
        if self._open_attempts <= 10 or self._open_attempts % 25 == 0:
            log("camera attempt #%d: auth=%s isOpened=%s read_ok=%s"
                % (self._open_attempts, status, opened, ok))
        if opened and ok:
            self._cap = cap
            log("camera READY ✓")
            return True
        cap.release()
        return False

    def _ensure_model(self):
        if self._hands is None:
            self._hands = mp_hands.Hands(
                model_complexity=0,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.6,
                max_num_hands=1,
            )
        return self._hands

    # -- menu actions -------------------------------------------------------
    def _toggle_enabled(self, _sender):
        self.enabled = not self.enabled
        if self.enabled:
            self._item_toggle.title = "Turn Off"
            self.title = "✋"
        else:
            self._item_toggle.title = "Turn On"
            self.title = "✋⏸"
            self._item_status.title = "Off"

    # -- main periodic step -------------------------------------------------
    def _tick(self, _timer):
        if not self.enabled:
            return

        if not self._ensure_camera():
            self._item_status.title = "Waiting for camera permission…"
            return

        ok, frame = self._cap.read()
        if not ok:
            return

        frame = cv2.flip(frame, 1)   # mirror for a natural selfie view

        now = time.time()
        idle = (now - self._last_hand_time) > IDLE_AFTER

        # Battery saver: when idle, only run the (expensive) hand model on some
        # ticks and keep the loop slow.
        run_model = True
        if idle:
            self._tick_skip = (self._tick_skip + 1) % 3
            run_model = (self._tick_skip == 0)

        if run_model:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            results = self._ensure_model().process(rgb)
            detected = results.multi_hand_landmarks or []

            if detected:
                self._last_hand_time = now
                hand = detected[0]
                if is_fist(hand):
                    self._item_status.title = "Fist — paused"
                    self._pinch_active = False
                elif is_pinch(hand):
                    if not self._pinch_active:
                        pyautogui.press("l")
                        self._pinch_active = True
                    self._item_status.title = "Pinch — Like"
                else:
                    self._pinch_active = False
                    y = hand.landmark[9].y
                    scroll_for_position(y)
                    if abs(y - 0.5) <= DEAD_ZONE:
                        self._item_status.title = "Rest"
                    elif y < 0.5:
                        self._item_status.title = "Scroll ↑"
                    else:
                        self._item_status.title = "Scroll ↓"
            else:
                self._item_status.title = "No hand"
                self._pinch_active = False

        # Switch loop speed to match activity (battery).
        desired = IDLE_INTERVAL if idle else ACTIVE_INTERVAL
        if abs(self._timer.interval - desired) > 1e-6:
            self._timer.interval = desired


def main():
    HandScrollApp().run()


if __name__ == "__main__":
    main()
