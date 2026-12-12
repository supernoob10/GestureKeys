"""Camera eye-gaze tracker, 4-corner calibration, and blink-to-click controller.

Run standalone from the repository root:

    python -m app.eye_mouse
    python -m app.eye_mouse --camera 0

Controls in the standalone camera preview window:
    C : Start / advance 4-corner screen calibration
    R : Reset calibration to defaults
    Q / Esc : Quit
"""

from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass

import cv2
import numpy as np
import pyautogui

from .logic import (
    Config,
    GazeCalibration,
    calibration_from_corner_samples,
    combine_eye_gazes,
    describe_blink_indicator,
    map_calibrated_gaze_to_screen,
    smooth_cursor,
    smooth_gaze,
    update_blink_detector,
)


@dataclass
class EyeGazeReading:
    """Normalized gaze ratio ``(0..1, 0..1)`` and bounding boxes for overlay."""

    gaze_x: float
    gaze_y: float
    pupil_px: tuple[int, int]
    face_box: tuple[int, int, int, int]
    eye_box: tuple[int, int, int, int]
    extra_eye_boxes: tuple[tuple[int, int, int, int], ...] = ()
    extra_pupils: tuple[tuple[int, int], ...] = ()


def _filter_non_overlapping_eyes(
    eyes: np.ndarray | tuple,
    max_eyes: int = 2,
) -> list[tuple[int, int, int, int]]:
    """Keep up to ``max_eyes`` largest non-overlapping eye bounding boxes."""
    sorted_boxes = sorted(
        ((int(ex), int(ey), int(ew), int(eh)) for ex, ey, ew, eh in eyes),
        key=lambda b: b[2] * b[3],
        reverse=True,
    )
    kept: list[tuple[int, int, int, int]] = []
    for box in sorted_boxes:
        bx, by, bw, bh = box
        cx, cy = bx + bw * 0.5, by + bh * 0.5
        overlaps = any(
            kx <= cx <= kx + kw and ky <= cy <= ky + kh
            for kx, ky, kw, kh in kept
        )
        if not overlaps:
            kept.append(box)
            if len(kept) >= max_eyes:
                break
    return kept


def _estimate_single_eye_pupil(
    gray_frame: np.ndarray,
    abs_ex: int,
    abs_ey: int,
    ew: int,
    eh: int,
) -> tuple[float, float, tuple[int, int]] | None:
    """Estimate normalized ``(gaze_x, gaze_y)`` and pupil pixel center inside one eye box."""
    crop_y1 = abs_ey + int(eh * 0.24)
    crop_y2 = abs_ey + int(eh * 0.84)
    crop_x1 = abs_ex + int(ew * 0.14)
    crop_x2 = abs_ex + int(ew * 0.86)
    eye_roi = gray_frame[crop_y1:crop_y2, crop_x1:crop_x2]
    if eye_roi.size == 0:
        return None

    equalized = cv2.equalizeHist(eye_roi)
    blurred = cv2.GaussianBlur(equalized, (5, 5), 0)
    threshold = float(np.percentile(blurred, 12))
    mask = blurred <= threshold
    ys, xs = np.where(mask)
    if len(xs) == 0:
        local_cx = eye_roi.shape[1] / 2.0
        local_cy = eye_roi.shape[0] / 2.0
    else:
        weights = np.maximum(1.0, 255.0 - blurred[ys, xs].astype(np.float64))
        total_w = float(np.sum(weights))
        local_cx = float(np.sum(xs * weights) / total_w)
        local_cy = float(np.sum(ys * weights) / total_w)

    gaze_x = min(max(local_cx / max(eye_roi.shape[1], 1), 0.0), 1.0)
    gaze_y = min(max(local_cy / max(eye_roi.shape[0], 1), 0.0), 1.0)
    pupil_px = (int(round(crop_x1 + local_cx)), int(round(crop_y1 + local_cy)))
    return gaze_x, gaze_y, pupil_px


def estimate_pupil_gaze(
    gray_frame: np.ndarray,
    face_cascade: cv2.CascadeClassifier,
    eye_cascade: cv2.CascadeClassifier,
) -> EyeGazeReading | None:
    """Detect face + eyes and estimate combined normalized pupil gaze ``(0..1, 0..1)``."""
    faces = face_cascade.detectMultiScale(
        gray_frame,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(80, 80),
    )
    if len(faces) == 0:
        return None

    fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
    upper_face = gray_frame[fy : fy + int(fh * 0.56), fx : fx + fw]
    eyes = eye_cascade.detectMultiScale(
        upper_face,
        scaleFactor=1.1,
        minNeighbors=6,
        minSize=(22, 22),
    )
    if len(eyes) == 0:
        return None

    kept_eyes = _filter_non_overlapping_eyes(eyes, max_eyes=2)
    gazes: list[tuple[float, float]] = []
    abs_boxes: list[tuple[int, int, int, int]] = []
    pupils: list[tuple[int, int]] = []

    for ex, ey, ew, eh in kept_eyes:
        abs_ex = int(fx + ex)
        abs_ey = int(fy + ey)
        est = _estimate_single_eye_pupil(gray_frame, abs_ex, abs_ey, ew, eh)
        if est is not None:
            gx, gy, ppx = est
            gazes.append((gx, gy))
            abs_boxes.append((abs_ex, abs_ey, int(ew), int(eh)))
            pupils.append(ppx)

    combined = combine_eye_gazes(gazes)
    if combined is None:
        return None

    return EyeGazeReading(
        gaze_x=combined[0],
        gaze_y=combined[1],
        pupil_px=pupils[0],
        face_box=(int(fx), int(fy), int(fw), int(fh)),
        eye_box=abs_boxes[0],
        extra_eye_boxes=tuple(abs_boxes[1:]),
        extra_pupils=tuple(pupils[1:]),
    )


def detect_eye_center(
    gray_frame,
    face_cascade: cv2.CascadeClassifier,
    eye_cascade: cv2.CascadeClassifier,
) -> tuple[tuple[int, int], tuple[int, int, int, int], tuple[int, int, int, int]] | None:
    """Backward-compatible helper returning pupil center and face/eye boxes."""
    reading = estimate_pupil_gaze(np.asarray(gray_frame), face_cascade, eye_cascade)
    if reading is None:
        return None
    return reading.pupil_px, reading.face_box, reading.eye_box


def _draw_click_indicator_overlay(
    frame: np.ndarray,
    indicator: dict[str, object],
    flash_active: bool,
) -> None:
    """Render an eye-shut progress bar and click-state badge onto the camera frame."""
    frame_h, frame_w = frame.shape[:2]
    state = str(indicator["state"])
    progress = float(indicator["progress"])
    label = str(indicator["label"])

    cv2.rectangle(frame, (0, 0), (frame_w, 54), (18, 20, 28), -1)

    if flash_active or state == "CLICKED":
        badge_color = (0, 215, 255)
        bar_color = (0, 215, 255)
        badge_text = "CLICK!"
    elif state == "READY":
        badge_color = (80, 235, 130)
        bar_color = (80, 235, 130)
        badge_text = "ARMED"
    elif state == "CLOSING":
        badge_color = (0, 170, 255)
        bar_color = (0, 170, 255)
        badge_text = label
    elif state == "COOLDOWN":
        badge_color = (220, 140, 130)
        bar_color = (160, 100, 100)
        badge_text = label
    else:
        badge_color = (150, 160, 180)
        bar_color = (80, 90, 110)
        badge_text = "OPEN"

    bar_x1, bar_y1 = 12, 38
    bar_x2, bar_y2 = max(160, frame_w - 180), 48
    cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x2, bar_y2), (45, 50, 65), -1)
    fill_w = int(round((bar_x2 - bar_x1) * (1.0 if flash_active else progress)))
    if fill_w > 0:
        cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x1 + fill_w, bar_y2), bar_color, -1)
    cv2.rectangle(frame, (bar_x1, bar_y1), (bar_x2, bar_y2), (90, 100, 125), 1)

    pill_x1 = max(bar_x2 + 10, frame_w - 168)
    cv2.rectangle(frame, (pill_x1, 8), (frame_w - 12, 48), badge_color, -1)
    cv2.circle(frame, (pill_x1 + 16, 28), 7, (18, 20, 28), -1)
    cv2.putText(
        frame,
        badge_text[:15],
        (pill_x1 + 28, 33),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (18, 20, 28),
        2,
    )

    if flash_active:
        cv2.rectangle(frame, (2, 2), (frame_w - 3, frame_h - 3), (0, 215, 255), 4)


class EyeMouseTracker:
    """Stateful eye-gaze tracker supporting 4-corner calibration and blink-to-click."""

    CALIBRATION_STEPS = ("TOP-LEFT", "TOP-RIGHT", "BOTTOM-RIGHT", "BOTTOM-LEFT")

    def __init__(self, camera_index: int = 0, config: Config | None = None) -> None:
        self.camera_index = camera_index
        self.config = config or Config()
        self.calibration = GazeCalibration()
        self.calibration_samples: list[list[tuple[float, float]]] = []
        self.calibrating = False
        self.focus_pos: tuple[int, int] | None = None
        self.smoothed_pos: tuple[int, int] | None = None
        self.mouse_pos: tuple[int, int] | None = None
        self.smoothed_gaze: tuple[float, float] | None = None
        self._recent_gazes: deque[tuple[float, float]] = deque(maxlen=6)
        self.missing_streak = 0
        self.cooldown_left = 0
        self.click_flash_left = 0
        self.last_gaze: tuple[float, float] | None = None

        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_eye.xml"
        )
        if self.face_cascade.empty() or self.eye_cascade.empty():
            raise RuntimeError("Failed to load OpenCV Haar cascade classifiers.")

        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open camera index {self.camera_index}.")

        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0
        self.screen_w, self.screen_h = pyautogui.size()

    def start_calibration(self) -> str:
        self.calibrating = True
        self.calibration_samples.clear()
        return f"Look at {self.CALIBRATION_STEPS[0]} dot and press C"

    def capture_calibration_point(self) -> tuple[bool, str]:
        """Record recent gaze burst for the active screen corner; returns ``(finished, message)``."""
        if not self.calibrating:
            return False, "Not calibrating"
        if self.last_gaze is None:
            return False, "No eye detected — look at the dot and press C"

        burst = list(self._recent_gazes) if self._recent_gazes else [self.last_gaze]
        self.calibration_samples.append(burst)
        idx = len(self.calibration_samples)
        if idx >= len(self.CALIBRATION_STEPS):
            self.calibration = calibration_from_corner_samples(self.calibration_samples)
            self.calibrating = False
            return True, "Screen gaze calibration complete!"
        return False, f"Look at {self.CALIBRATION_STEPS[idx]} dot and press C"

    def step(
        self,
        move_cursor: bool = True,
        click_on_blink: bool = True,
        target_rect: tuple[int, int, int, int] | None = None,
    ) -> dict[str, object]:
        """Process one camera frame, map eye focus to screen, move mouse, and return status."""
        ok, frame = self.cap.read()
        if not ok:
            return {"ok": False}

        frame = cv2.flip(frame, 1)
        frame_h, frame_w = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        reading = estimate_pupil_gaze(gray, self.face_cascade, self.eye_cascade)
        eye_detected = reading is not None

        blink_clicked, self.missing_streak, self.cooldown_left = update_blink_detector(
            eye_detected=eye_detected,
            missing_streak=self.missing_streak,
            cooldown_left=self.cooldown_left,
            config=self.config,
        )
        if self.calibrating:
            blink_clicked = False

        if blink_clicked:
            self.click_flash_left = max(1, self.config.click_indicator_frames)
        elif self.click_flash_left > 0:
            self.click_flash_left -= 1

        indicator = describe_blink_indicator(
            eye_detected=eye_detected,
            missing_streak=self.missing_streak,
            cooldown_left=self.cooldown_left,
            blink_clicked=blink_clicked,
            config=self.config,
        )

        if reading is not None:
            self._recent_gazes.append((reading.gaze_x, reading.gaze_y))
            self.smoothed_gaze = smooth_gaze(
                self.smoothed_gaze,
                (reading.gaze_x, reading.gaze_y),
                config=self.config,
            )
            self.last_gaze = self.smoothed_gaze
            target_focus = map_calibrated_gaze_to_screen(
                self.smoothed_gaze[0],
                self.smoothed_gaze[1],
                self.screen_w,
                self.screen_h,
                calibration=self.calibration,
                target_rect=target_rect,
                config=self.config,
            )
            self.focus_pos = smooth_cursor(self.focus_pos, target_focus, config=self.config)
            self.smoothed_pos = self.focus_pos
            if move_cursor and not self.calibrating:
                try:
                    pyautogui.moveTo(self.focus_pos[0], self.focus_pos[1])
                except pyautogui.FailSafeException:
                    pass

            fx, fy, fw, fh = reading.face_box
            cv2.rectangle(frame, (fx, fy), (fx + fw, fy + fh), (255, 180, 0), 2)
            for ex, ey, ew, eh in (reading.eye_box, *reading.extra_eye_boxes):
                cv2.rectangle(frame, (ex, ey), (ex + ew, ey + eh), (0, 255, 128), 2)
            for px, py in (reading.pupil_px, *reading.extra_pupils):
                cv2.circle(frame, (px, py), 4, (0, 80, 255), -1)

        try:
            mx, my = pyautogui.position()
            self.mouse_pos = (int(mx), int(my))
        except Exception:
            self.mouse_pos = self.focus_pos

        if blink_clicked and click_on_blink and not self.calibrating:
            try:
                pyautogui.click()
            except pyautogui.FailSafeException:
                pass

        _draw_click_indicator_overlay(
            frame,
            indicator=indicator,
            flash_active=self.click_flash_left > 0,
        )

        if self.calibrating:
            step_idx = min(len(self.calibration_samples), len(self.CALIBRATION_STEPS) - 1)
            status = f"CALIBRATE: Look at {self.CALIBRATION_STEPS[step_idx]} & press C"
        elif blink_clicked or self.click_flash_left > 0:
            status = f"BLINK CLICK! -> {self.focus_pos}"
        elif reading is not None:
            status = f"Focus: {self.focus_pos}"
        else:
            status = str(indicator["label"])

        cv2.putText(frame, status, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (240, 240, 240), 2)
        cv2.putText(
            frame,
            "C: Calibrate | R: Reset",
            (12, frame_h - 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.50,
            (180, 200, 255),
            1,
        )

        return {
            "ok": True,
            "frame": frame,
            "eye_detected": eye_detected,
            "blink_clicked": blink_clicked,
            "blink_indicator": indicator,
            "click_flash_active": self.click_flash_left > 0,
            "focus_pos": self.focus_pos,
            "mouse_pos": self.mouse_pos,
            "cursor": self.focus_pos,
            "status": status,
        }

    def close(self) -> None:
        self.cap.release()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def run_eye_mouse(camera_index: int = 0, config: Config | None = None) -> None:
    """Run the standalone OpenCV eye-gaze tracker window."""
    tracker = EyeMouseTracker(camera_index=camera_index, config=config)
    try:
        while True:
            result = tracker.step(move_cursor=True, click_on_blink=True)
            if not result["ok"]:
                break
            cv2.imshow("Eye Gaze Mouse Tracker", result["frame"])
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            elif key == ord("c"):
                if not tracker.calibrating:
                    tracker.start_calibration()
                else:
                    tracker.capture_calibration_point()
            elif key == ord("r"):
                tracker.calibration = GazeCalibration()
                tracker.calibrating = False
    finally:
        tracker.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Calibrated eye-gaze mouse with blink-to-click")
    parser.add_argument("--camera", type=int, default=0, help="Webcam index (default: 0)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_eye_mouse(camera_index=args.camera)


if __name__ == "__main__":
    main()
