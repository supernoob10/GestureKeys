"""Camera-dimension finger tracker and hold-to-click mouse controller.

Detects a raised finger in the webcam frame using skin segmentation + contour
extremum detection (excluding detected faces), maps the fingertip directly from
camera dimensions to screen coordinates, moves the OS mouse cursor, and triggers
a click when the finger holds steady over a target.

Run standalone from the repository root:

    python -m app.finger_mouse
    python -m app.finger_mouse --camera 0
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import cv2
import numpy as np

from .logic import (
    Config,
    camera_tracking_bounds,
    describe_brightness,
    describe_finger_indicator,
    map_finger_to_screen,
    adaptive_smooth_cursor,
    recommended_gamma,
    update_dwell_click_detector,
)


@dataclass
class FingerReading:
    """Detected fingertip pixel position and hand contour metadata in camera space."""

    tip_px: tuple[int, int]
    hand_box: tuple[int, int, int, int]
    contour: np.ndarray | None = None


def frame_mean_luma(frame: np.ndarray) -> float:
    """Return the mean grayscale luma (0-255) of a camera frame, or 0 if unusable."""
    if frame is None:
        return 0.0
    arr = np.asarray(frame)
    if arr.size == 0:
        return 0.0
    if arr.ndim == 2:
        return float(arr.mean())
    if arr.ndim != 3 or arr.shape[2] < 3:
        return 0.0
    return float(cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY).mean())


def normalize_frame_brightness(
    frame: np.ndarray,
    config: Config | None = None,
    mean_luma: float | None = None,
) -> np.ndarray:
    """Auto-calibrate a frame's brightness for skin segmentation.

    Applies the gamma recommended for the frame's mean luma (moving it toward
    ``Config.brightness_target``). On dark/bright frames it additionally
    applies CLAHE on the LAB lightness channel to even out local lighting
    (hand in shadow, bright background), plus a median blur on dark frames to
    suppress noise amplified by brightening; normal-light frames skip those
    heavier steps. Chroma is preserved, so skin hue is unchanged; the input
    frame is never mutated and the output has the same shape, so detected
    coordinates stay valid. ``mean_luma`` may be a temporally smoothed
    estimate from the tracker.
    """
    if frame is None:
        return frame
    arr = np.asarray(frame)
    if arr.size == 0 or arr.ndim != 3 or arr.shape[2] < 3:
        return frame

    cfg = config or Config()
    luma = frame_mean_luma(arr) if mean_luma is None else float(mean_luma)
    gamma = recommended_gamma(
        luma,
        target=cfg.brightness_target,
        gamma_min=cfg.gamma_min,
        gamma_max=cfg.gamma_max,
    )

    out = arr
    if abs(gamma - 1.0) > 0.02:
        lut = np.clip(((np.arange(256) / 255.0) ** gamma) * 255.0, 0, 255).astype(np.uint8)
        out = cv2.LUT(out, lut)

    if luma < cfg.dark_luma_threshold or luma > cfg.bright_luma_threshold:
        lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB)
        light, ch_a, ch_b = cv2.split(lab)
        light = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(light)
        out = cv2.cvtColor(cv2.merge((light, ch_a, ch_b)), cv2.COLOR_LAB2BGR)

    if luma < cfg.dark_luma_threshold:
        out = cv2.medianBlur(out, 5)
    return out


def detect_fingertip(
    bgr_frame: np.ndarray,
    face_cascade: cv2.CascadeClassifier | None = None,
    min_hand_area: int = 1200,
    config: Config | None = None,
    mean_luma_hint: float | None = None,
) -> FingerReading | None:
    """Detect the fingertip ``(x, y)`` in a BGR camera frame.

    The frame is first auto-calibrated for brightness (unless
    ``config.auto_brightness`` is False) so the fixed skin thresholds below
    behave the same in dark and bright rooms. Detection then uses YCrCb + HSV
    skin segmentation, masks out detected faces so a user's face isn't
    mistaken for their hand, and selects the topmost point of the largest
    hand contour as the pointing fingertip. ``mean_luma_hint`` lets the
    tracker pass a temporally smoothed luma estimate to avoid flicker.
    """
    if bgr_frame is None or bgr_frame.size == 0:
        return None

    frame = np.asarray(bgr_frame)
    if frame.ndim != 3 or frame.shape[2] < 3:
        return None

    cfg = config or Config()
    if cfg.auto_brightness:
        frame = normalize_frame_brightness(frame, config=cfg, mean_luma=mean_luma_hint)

    blurred = cv2.GaussianBlur(frame, (5, 5), 0)
    ycrcb = cv2.cvtColor(blurred, cv2.COLOR_BGR2YCrCb)
    hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

    mask_ycrcb = cv2.inRange(
        ycrcb,
        np.array([45, 133, 77], dtype=np.uint8),
        np.array([255, 173, 127], dtype=np.uint8),
    )
    mask_hsv = cv2.inRange(
        hsv,
        np.array([0, 30, 50], dtype=np.uint8),
        np.array([25, 225, 255], dtype=np.uint8),
    )
    skin_mask = cv2.bitwise_and(mask_ycrcb, mask_hsv)

    # Mask out detected faces so pointing beside your face stays locked on your finger.
    if face_cascade is not None and not face_cascade.empty():
        gray = cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.15,
            minNeighbors=5,
            minSize=(70, 70),
        )
        for fx, fy, fw, fh in faces:
            pad_x = int(fw * 0.08)
            pad_y = int(fh * 0.12)
            x1 = max(0, int(fx) - pad_x)
            y1 = max(0, int(fy) - pad_y)
            x2 = min(frame.shape[1], int(fx + fw) + pad_x)
            y2 = min(frame.shape[0], int(fy + fh) + pad_y)
            cv2.rectangle(skin_mask, (x1, y1), (x2, y2), 0, -1)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_OPEN, kernel, iterations=1)
    skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(skin_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    best = max(contours, key=cv2.contourArea)
    if cv2.contourArea(best) < max(100, min_hand_area):
        return None

    hx, hy, hw, hh = cv2.boundingRect(best)
    # Use the median X of the top band of the contour to avoid single-pixel tip jitter.
    pts = best[:, 0, :]
    min_y = int(pts[:, 1].min())
    top_band_px = max(6, int(hh * 0.06))
    top_pts = pts[pts[:, 1] <= min_y + top_band_px]
    tip_x = int(round(float(np.median(top_pts[:, 0])))) if len(top_pts) > 0 else int(pts[int(pts[:, 1].argmin()), 0])
    tip_y = min_y

    return FingerReading(
        tip_px=(tip_x, tip_y),
        hand_box=(int(hx), int(hy), int(hw), int(hh)),
        contour=best,
    )


def _draw_finger_indicator_overlay(
    frame: np.ndarray,
    indicator: dict[str, object],
    flash_active: bool,
    tracking_bounds: tuple[int, int, int, int],
) -> None:
    """Render the active camera tracking zone, hold-to-click meter, and state pill."""
    frame_h, frame_w = frame.shape[:2]
    state = str(indicator["state"])
    progress = float(indicator["progress"])
    label = str(indicator["label"])

    bx1, by1, bx2, by2 = tracking_bounds
    cv2.rectangle(frame, (bx1, max(by1, 56)), (bx2, by2), (90, 140, 255), 2)

    cv2.rectangle(frame, (0, 0), (frame_w, 52), (18, 20, 28), -1)

    if flash_active or state == "CLICKED":
        badge_color = (0, 215, 255)
        bar_color = (0, 215, 255)
        badge_text = "CLICK!"
    elif state == "HOLDING":
        badge_color = (0, 175, 255)
        bar_color = (0, 175, 255)
        badge_text = label
    elif state == "COOLDOWN":
        badge_color = (220, 140, 130)
        bar_color = (160, 100, 100)
        badge_text = label
    elif state == "TRACKING":
        badge_color = (80, 235, 130)
        bar_color = (80, 235, 130)
        badge_text = "TRACKING"
    else:
        badge_color = (150, 160, 180)
        bar_color = (80, 90, 110)
        badge_text = "NO FINGER"

    bar_x1, bar_y1 = 12, 36
    bar_x2, bar_y2 = max(160, frame_w - 180), 46
    cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x2, bar_y2), (45, 50, 65), -1)
    fill_w = int(round((bar_x2 - bar_x1) * (1.0 if flash_active else progress)))
    if fill_w > 0:
        cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x1 + fill_w, bar_y2), bar_color, -1)
    cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x2, bar_y2), (90, 100, 125), 1)

    pill_x1 = max(bar_x2 + 10, frame_w - 168)
    cv2.rectangle(frame, (pill_x1, 8), (frame_w - 12, 46), badge_color, -1)
    cv2.circle(frame, (pill_x1 + 15, 27), 6, (18, 20, 28), -1)
    cv2.putText(
        frame,
        badge_text[:15],
        (pill_x1 + 26, 32),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.50,
        (18, 20, 28),
        2,
    )

    if flash_active:
        cv2.rectangle(frame, (2, 2), (frame_w - 3, frame_h - 3), (0, 215, 255), 4)


class FingerMouseTracker:
    """Stateful camera-dimension finger tracker with hold-to-click cursor control."""

    def __init__(self, camera_index: int = 0, config: Config | None = None) -> None:
        import pyautogui

        self._pyautogui = pyautogui
        self.camera_index = camera_index
        self.config = config or Config()
        self.focus_pos: tuple[int, int] | None = None
        self.mouse_pos: tuple[int, int] | None = None
        self.finger_px: tuple[int, int] | None = None
        self.frame_size: tuple[int, int] | None = None
        self._dwell_anchor: tuple[int, int] | None = None
        self.hold_frames = 0
        self.cooldown_left = 0
        self.click_flash_left = 0
        # Temporally smoothed frame luma so auto-brightness gamma doesn't
        # flicker frame-to-frame as the hand moves through the picture.
        self._frame_luma_ema: float | None = None

        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )

        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open camera index {self.camera_index}.")

        self._pyautogui.FAILSAFE = True
        self._pyautogui.PAUSE = 0
        self.screen_w, self.screen_h = self._pyautogui.size()

    def step(
        self,
        move_cursor: bool = True,
        click_on_hold: bool = True,
        target_rect: tuple[int, int, int, int] | None = None,
    ) -> dict[str, object]:
        """Read one frame, detect fingertip, map camera dims to screen, and move mouse."""
        ok, frame = self.cap.read()
        if not ok:
            return {"ok": False}

        frame = cv2.flip(frame, 1)
        frame_h, frame_w = frame.shape[:2]
        self.frame_size = (frame_w, frame_h)

        raw_luma = frame_mean_luma(frame)
        alpha = min(max(self.config.brightness_smoothing, 0.01), 1.0)
        if self._frame_luma_ema is None:
            self._frame_luma_ema = raw_luma
        else:
            self._frame_luma_ema = (1.0 - alpha) * self._frame_luma_ema + alpha * raw_luma
        brightness = describe_brightness(self._frame_luma_ema, config=self.config)

        reading = detect_fingertip(
            frame,
            face_cascade=self.face_cascade,
            min_hand_area=self.config.min_hand_area,
            config=self.config,
            mean_luma_hint=self._frame_luma_ema,
        )
        finger_detected = reading is not None

        if reading is not None:
            self.finger_px = reading.tip_px
            target_screen = map_finger_to_screen(
                reading.tip_px[0],
                reading.tip_px[1],
                frame_w,
                frame_h,
                self.screen_w,
                self.screen_h,
                config=self.config,
                target_rect=target_rect,
            )
            self.focus_pos = adaptive_smooth_cursor(self.focus_pos, target_screen, config=self.config)
            if move_cursor:
                try:
                    self._pyautogui.moveTo(self.focus_pos[0], self.focus_pos[1])
                except self._pyautogui.FailSafeException:
                    pass

            if reading.contour is not None:
                cv2.drawContours(frame, [reading.contour], -1, (0, 220, 140), 2)
            hx, hy, hw, hh = reading.hand_box
            cv2.rectangle(frame, (hx, hy), (hx + hw, hy + hh), (255, 180, 0), 1)
            tx, ty = reading.tip_px
            cv2.circle(frame, (tx, ty), 9, (0, 80, 255), -1)
            cv2.circle(frame, (tx, ty), 13, (255, 255, 255), 2)
        else:
            self.finger_px = None

        clicked, self._dwell_anchor, self.hold_frames, self.cooldown_left = (
            update_dwell_click_detector(
                finger_pos=self.focus_pos if finger_detected else None,
                anchor_pos=self._dwell_anchor,
                hold_frames=self.hold_frames,
                cooldown_left=self.cooldown_left,
                config=self.config,
            )
        )

        if clicked:
            self.click_flash_left = max(1, self.config.click_indicator_frames)
        elif self.click_flash_left > 0:
            self.click_flash_left -= 1

        indicator = describe_finger_indicator(
            finger_detected=finger_detected,
            hold_frames=self.hold_frames,
            cooldown_left=self.cooldown_left,
            clicked=clicked,
            config=self.config,
        )

        try:
            mx, my = self._pyautogui.position()
            self.mouse_pos = (int(mx), int(my))
        except Exception:
            self.mouse_pos = self.focus_pos

        if clicked and click_on_hold:
            try:
                self._pyautogui.click()
            except self._pyautogui.FailSafeException:
                pass

        bounds = camera_tracking_bounds(frame_w, frame_h, config=self.config)
        _draw_finger_indicator_overlay(
            frame,
            indicator=indicator,
            flash_active=self.click_flash_left > 0,
            tracking_bounds=bounds,
        )

        if clicked or self.click_flash_left > 0:
            status = f"FINGER CLICK! -> {self.focus_pos}"
        elif reading is not None:
            status = f"Tip {self.finger_px} -> {self.focus_pos}"
        else:
            status = "Show raised finger inside blue box"

        cv2.putText(frame, status, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (240, 240, 240), 2)
        cv2.putText(
            frame,
            f"Camera {frame_w}x{frame_h} -> Screen {self.screen_w}x{self.screen_h}"
            f" | {str(brightness['band']).upper()} luma {self._frame_luma_ema:.0f}"
            f" gamma {float(brightness['gamma']):.2f}",
            (12, frame_h - 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (180, 200, 255),
            1,
        )

        return {
            "ok": True,
            "frame": frame,
            "finger_detected": finger_detected,
            "finger_px": self.finger_px,
            "frame_size": self.frame_size,
            "finger_clicked": clicked,
            "finger_indicator": indicator,
            "click_flash_active": self.click_flash_left > 0,
            "focus_pos": self.focus_pos,
            "mouse_pos": self.mouse_pos,
            "status": status,
            "frame_luma": self._frame_luma_ema,
            "brightness": brightness,
        }

    def close(self) -> None:
        self.cap.release()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def run_finger_mouse(camera_index: int = 0, config: Config | None = None) -> None:
    """Run the standalone OpenCV camera-dimension finger tracker."""
    tracker = FingerMouseTracker(camera_index=camera_index, config=config)
    try:
        while True:
            result = tracker.step(move_cursor=True, click_on_hold=True)
            if not result["ok"]:
                break
            cv2.imshow("Finger Track Mouse", result["frame"])
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
    finally:
        tracker.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Camera-dimension finger tracker with hold-to-click")
    parser.add_argument("--camera", type=int, default=0, help="Webcam index (default: 0)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_finger_mouse(camera_index=args.camera)


if __name__ == "__main__":
    main()
