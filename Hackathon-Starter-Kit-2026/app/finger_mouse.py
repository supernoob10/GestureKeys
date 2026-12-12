"""Camera-dimension hand/finger detector and pinch-to-click mouse controller.

Detects the user's hand and extended fingertips using a combined RGB + YCrCb +
HSV skin mask, masks out detected faces, locates the true palm center via a
distance transform, clusters convex-hull fingertip peaks, detects thumb-index
pinches (both tip-gap closure and closed pinch-loop holes), and maps the
pointing fingertip directly from camera dimensions to screen coordinates.

Run standalone from the repository root:

    python -m app.finger_mouse
    python -m app.finger_mouse --camera 0
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import cv2
import numpy as np
import pyautogui

from .logic import (
    Config,
    camera_tracking_bounds,
    cluster_fingertips,
    compute_pinch_ratio,
    describe_finger_indicator,
    map_finger_to_screen,
    smooth_cursor,
    update_dwell_click_detector,
    update_pinch_click_detector,
)


@dataclass
class FingerReading:
    """Detected fingertip, palm center, pinch metrics, and contour metadata."""

    tip_px: tuple[int, int]
    palm_center: tuple[int, int]
    palm_radius: float
    fingertips: tuple[tuple[int, int], ...]
    hand_box: tuple[int, int, int, int]
    pinch_ratio: float | None
    has_pinch_hole: bool
    contour: np.ndarray | None = None


def build_skin_mask(
    bgr_frame: np.ndarray,
    face_cascade: cv2.CascadeClassifier | None = None,
) -> np.ndarray:
    """Build a cleaned skin mask using YCrCb + HSV + RGB dominance rules with face exclusion."""
    blurred = cv2.GaussianBlur(bgr_frame, (5, 5), 0)
    ycrcb = cv2.cvtColor(blurred, cv2.COLOR_BGR2YCrCb)
    hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

    mask_ycrcb = cv2.inRange(
        ycrcb,
        np.array([40, 130, 75], dtype=np.uint8),
        np.array([255, 178, 130], dtype=np.uint8),
    )
    mask_hsv = cv2.inRange(
        hsv,
        np.array([0, 25, 45], dtype=np.uint8),
        np.array([28, 235, 255], dtype=np.uint8),
    )

    # RGB skin dominance filter rejects neutral gray/white walls and dark shadows.
    b = blurred[:, :, 0].astype(np.int16)
    g = blurred[:, :, 1].astype(np.int16)
    r = blurred[:, :, 2].astype(np.int16)
    max_rgb = np.maximum(np.maximum(r, g), b)
    min_rgb = np.minimum(np.minimum(r, g), b)
    mask_rgb = (
        (r > 75)
        & (g > 35)
        & (b > 20)
        & ((max_rgb - min_rgb) > 12)
        & (np.abs(r - g) > 10)
        & (r > g)
        & (r > b)
    ).astype(np.uint8) * 255

    skin_mask = cv2.bitwise_and(mask_ycrcb, cv2.bitwise_or(mask_hsv, mask_rgb))

    # Exclude detected faces (+ chin clearance) so the face isn't tracked as a hand.
    if face_cascade is not None and not face_cascade.empty():
        gray = cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.12,
            minNeighbors=5,
            minSize=(64, 64),
        )
        for fx, fy, fw, fh in faces:
            pad_x = int(fw * 0.10)
            pad_top = int(fh * 0.14)
            pad_bot = int(fh * 0.20)
            x1 = max(0, int(fx) - pad_x)
            y1 = max(0, int(fy) - pad_top)
            x2 = min(bgr_frame.shape[1], int(fx + fw) + pad_x)
            y2 = min(bgr_frame.shape[0], int(fy + fh) + pad_bot)
            cv2.rectangle(skin_mask, (x1, y1), (x2, y2), 0, -1)

    kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_OPEN, kernel_open, iterations=1)
    skin_mask = cv2.morphologyEx(skin_mask, cv2.MORPH_CLOSE, kernel_close, iterations=2)
    return skin_mask


def detect_hand_and_fingers(
    bgr_frame: np.ndarray,
    face_cascade: cv2.CascadeClassifier | None = None,
    min_hand_area: int = 1200,
) -> FingerReading | None:
    """Detect the hand contour, palm center, extended fingertips, and pinch cues."""
    if bgr_frame is None or bgr_frame.size == 0:
        return None

    frame = np.asarray(bgr_frame)
    if frame.ndim != 3 or frame.shape[2] < 3:
        return None

    frame_h, frame_w = frame.shape[:2]
    max_hand_area = frame_h * frame_w * 0.55
    skin_mask = build_skin_mask(frame, face_cascade=face_cascade)

    contours, hierarchy = cv2.findContours(skin_mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if not contours or hierarchy is None:
        return None

    hier = hierarchy[0]
    outer_candidates: list[tuple[int, float, np.ndarray]] = []
    for idx, cnt in enumerate(contours):
        # Outer contours have no parent (hierarchy[idx][3] == -1).
        if hier[idx][3] != -1:
            continue
        area = cv2.contourArea(cnt)
        if area < max(100, min_hand_area) or area > max_hand_area:
            continue
        hx, hy, hw, hh = cv2.boundingRect(cnt)
        if hw <= 0 or hh <= 0:
            continue
        # Slightly prefer compact/upright hand blobs over wide background strips.
        aspect_penalty = 1.0 if hh >= hw * 0.55 else 0.65
        outer_candidates.append((idx, area * aspect_penalty, cnt))

    if not outer_candidates:
        return None

    best_idx, _, best = max(outer_candidates, key=lambda item: item[1])
    hx, hy, hw, hh = cv2.boundingRect(best)

    # Check for interior loop holes inside the hand contour (thumb + index touching).
    has_pinch_hole = False
    hand_area = max(cv2.contourArea(best), 1.0)
    child_idx = int(hier[best_idx][2])
    while child_idx != -1:
        hole_area = cv2.contourArea(contours[child_idx])
        if 35.0 <= hole_area <= hand_area * 0.45:
            has_pinch_hole = True
            break
        child_idx = int(hier[child_idx][0])

    # Compute true palm center & radius via distance transform inside the filled hand contour.
    filled_hand = np.zeros((frame_h, frame_w), dtype=np.uint8)
    cv2.drawContours(filled_hand, [best], -1, 255, -1)
    dist_map = cv2.distanceTransform(filled_hand, cv2.DIST_L2, 5)
    _, max_val, _, max_loc = cv2.minMaxLoc(dist_map)
    palm_center = (int(max_loc[0]), int(max_loc[1]))
    palm_radius = max(float(max_val), min(hw, hh) * 0.18, 8.0)

    hull = cv2.convexHull(best, returnPoints=True)
    hull_pts = [(int(pt[0][0]), int(pt[0][1])) for pt in hull]
    fingertips = cluster_fingertips(hull_pts, palm_center=palm_center, palm_radius=palm_radius)

    if fingertips:
        tip_px = fingertips[0]
    else:
        top_idx = int(best[:, :, 1].argmin())
        tip_px = (int(best[top_idx][0][0]), int(best[top_idx][0][1]))
        fingertips = [tip_px]

    pinch_ratio = compute_pinch_ratio(fingertips, palm_radius)

    return FingerReading(
        tip_px=tip_px,
        palm_center=palm_center,
        palm_radius=palm_radius,
        fingertips=tuple(fingertips),
        hand_box=(int(hx), int(hy), int(hw), int(hh)),
        pinch_ratio=pinch_ratio,
        has_pinch_hole=has_pinch_hole,
        contour=best,
    )


def detect_fingertip(
    bgr_frame: np.ndarray,
    face_cascade: cv2.CascadeClassifier | None = None,
    min_hand_area: int = 1200,
) -> FingerReading | None:
    """Backward-compatible wrapper returning ``FingerReading`` from ``detect_hand_and_fingers``."""
    return detect_hand_and_fingers(
        bgr_frame,
        face_cascade=face_cascade,
        min_hand_area=min_hand_area,
    )


def _draw_finger_indicator_overlay(
    frame: np.ndarray,
    indicator: dict[str, object],
    flash_active: bool,
    tracking_bounds: tuple[int, int, int, int],
) -> None:
    """Render the active camera tracking zone, pinch/click meter, and state pill."""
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
        badge_text = "PINCH CLICK!"
    elif state == "PINCHING":
        badge_color = (0, 175, 255)
        bar_color = (0, 175, 255)
        badge_text = label
    elif state == "HOLDING":
        badge_color = (0, 175, 255)
        bar_color = (0, 175, 255)
        badge_text = label
    elif state == "RELEASE":
        badge_color = (220, 140, 255)
        bar_color = (200, 110, 255)
        badge_text = "RELEASE PINCH"
    elif state == "COOLDOWN":
        badge_color = (220, 140, 130)
        bar_color = (160, 100, 100)
        badge_text = label
    elif state == "ARMED":
        badge_color = (80, 235, 130)
        bar_color = (80, 235, 130)
        badge_text = "PINCH READY"
    elif state == "TRACKING":
        badge_color = (110, 210, 255)
        bar_color = (110, 210, 255)
        badge_text = "TRACKING"
    else:
        badge_color = (150, 160, 180)
        bar_color = (80, 90, 110)
        badge_text = "NO HAND"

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
    """Stateful camera-dimension finger tracker with pinch-to-click & optional dwell click."""

    def __init__(self, camera_index: int = 0, config: Config | None = None) -> None:
        self.camera_index = camera_index
        self.config = config or Config()
        self.focus_pos: tuple[int, int] | None = None
        self.mouse_pos: tuple[int, int] | None = None
        self.finger_px: tuple[int, int] | None = None
        self.frame_size: tuple[int, int] | None = None
        self.finger_count = 0
        self.pinch_ratio: float | None = None

        # Pinch state
        self._was_open = False
        self._pinch_streak = 0
        self._pinch_latched = False
        self._pinch_cooldown = 0
        self._pinch_aim_pos: tuple[int, int] | None = None

        # Optional dwell-click state
        self._dwell_anchor: tuple[int, int] | None = None
        self.hold_frames = 0
        self._dwell_cooldown = 0

        self.click_flash_left = 0

        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )

        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open camera index {self.camera_index}.")

        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0
        self.screen_w, self.screen_h = pyautogui.size()

    def step(
        self,
        move_cursor: bool = True,
        click_on_gesture: bool = True,
        target_rect: tuple[int, int, int, int] | None = None,
    ) -> dict[str, object]:
        """Read one frame, detect hand/fingertips, map to screen, and evaluate pinch/dwell."""
        ok, frame = self.cap.read()
        if not ok:
            return {"ok": False}

        frame = cv2.flip(frame, 1)
        frame_h, frame_w = frame.shape[:2]
        self.frame_size = (frame_w, frame_h)

        reading = detect_hand_and_fingers(
            frame,
            face_cascade=self.face_cascade,
            min_hand_area=self.config.min_hand_area,
        )
        finger_detected = reading is not None

        if reading is not None:
            self.finger_px = reading.tip_px
            self.finger_count = len(reading.fingertips)
            self.pinch_ratio = reading.pinch_ratio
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
            self.focus_pos = smooth_cursor(self.focus_pos, target_screen, config=self.config)
        else:
            self.finger_px = None
            self.finger_count = 0
            self.pinch_ratio = None

        pinch_state = update_pinch_click_detector(
            finger_detected=finger_detected,
            finger_count=self.finger_count,
            pinch_ratio=self.pinch_ratio,
            has_pinch_hole=bool(reading and reading.has_pinch_hole),
            screen_pos=self.focus_pos,
            was_open=self._was_open,
            pinch_streak=self._pinch_streak,
            latched=self._pinch_latched,
            cooldown_left=self._pinch_cooldown,
            aim_pos=self._pinch_aim_pos,
            config=self.config,
        )
        self._was_open = bool(pinch_state["was_open"])
        self._pinch_streak = int(pinch_state["pinch_streak"])
        self._pinch_latched = bool(pinch_state["latched"])
        self._pinch_cooldown = int(pinch_state["cooldown_left"])
        self._pinch_aim_pos = pinch_state["aim_pos"]  # type: ignore[assignment]
        pinch_clicked = bool(pinch_state["clicked"])
        is_pinching = bool(pinch_state["is_pinching"])

        # Freeze cursor at the locked aim point while pinching so the pinch doesn't drift off target.
        cursor_target = (
            self._pinch_aim_pos
            if (is_pinching or self._pinch_latched) and self._pinch_aim_pos is not None
            else self.focus_pos
        )
        if finger_detected and cursor_target is not None and move_cursor:
            try:
                pyautogui.moveTo(cursor_target[0], cursor_target[1])
            except pyautogui.FailSafeException:
                pass

        dwell_clicked = False
        if self.config.dwell_click_enabled:
            dwell_clicked, self._dwell_anchor, self.hold_frames, self._dwell_cooldown = (
                update_dwell_click_detector(
                    finger_pos=cursor_target if finger_detected and not is_pinching else None,
                    anchor_pos=self._dwell_anchor,
                    hold_frames=self.hold_frames,
                    cooldown_left=self._dwell_cooldown,
                    config=self.config,
                )
            )
        else:
            self._dwell_anchor = None
            self.hold_frames = 0

        clicked = pinch_clicked or dwell_clicked
        click_pos = pinch_state["click_pos"] if pinch_clicked else cursor_target

        if clicked:
            self.click_flash_left = max(1, self.config.click_indicator_frames)
        elif self.click_flash_left > 0:
            self.click_flash_left -= 1

        indicator = describe_finger_indicator(
            finger_detected=finger_detected,
            is_pinching=is_pinching,
            pinch_streak=self._pinch_streak,
            was_open=self._was_open,
            latched=self._pinch_latched,
            hold_frames=self.hold_frames,
            cooldown_left=max(self._pinch_cooldown, self._dwell_cooldown),
            clicked=clicked,
            dwell_enabled=self.config.dwell_click_enabled,
            config=self.config,
        )

        if reading is not None:
            if reading.contour is not None:
                cv2.drawContours(frame, [reading.contour], -1, (0, 220, 140), 2)
            # Draw palm center + radius circle.
            cv2.circle(frame, reading.palm_center, 5, (255, 160, 0), -1)
            cv2.circle(frame, reading.palm_center, int(round(reading.palm_radius)), (255, 160, 0), 1)
            # Draw detected fingertips and pinch bridge line between top 2 tips.
            for idx, (fx, fy) in enumerate(reading.fingertips):
                color = (0, 80, 255) if idx == 0 else (255, 210, 60)
                cv2.circle(frame, (fx, fy), 8 if idx == 0 else 6, color, -1)
                cv2.circle(frame, (fx, fy), 12 if idx == 0 else 9, (255, 255, 255), 2)
            if len(reading.fingertips) >= 2:
                line_color = (0, 215, 255) if is_pinching else (80, 235, 130)
                cv2.line(frame, reading.fingertips[0], reading.fingertips[1], line_color, 2)

        try:
            mx, my = pyautogui.position()
            self.mouse_pos = (int(mx), int(my))
        except Exception:
            self.mouse_pos = cursor_target

        if clicked and click_on_gesture:
            try:
                pyautogui.click()
            except pyautogui.FailSafeException:
                pass

        bounds = camera_tracking_bounds(frame_w, frame_h, config=self.config)
        _draw_finger_indicator_overlay(
            frame,
            indicator=indicator,
            flash_active=self.click_flash_left > 0,
            tracking_bounds=bounds,
        )

        if clicked or self.click_flash_left > 0:
            status = f"PINCH CLICK! -> {click_pos}"
        elif reading is not None:
            ratio_txt = f"{self.pinch_ratio:.2f}" if self.pinch_ratio is not None else "--"
            status = f"Fingers:{self.finger_count} Gap:{ratio_txt} -> {cursor_target}"
        else:
            status = "Show hand & finger inside blue box"

        cv2.putText(frame, status, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (240, 240, 240), 2)
        cv2.putText(
            frame,
            f"Camera {frame_w}x{frame_h} -> Screen {self.screen_w}x{self.screen_h}",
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
            "finger_count": self.finger_count,
            "pinch_ratio": self.pinch_ratio,
            "is_pinching": is_pinching,
            "frame_size": self.frame_size,
            "finger_clicked": clicked,
            "pinch_clicked": pinch_clicked,
            "finger_indicator": indicator,
            "click_flash_active": self.click_flash_left > 0,
            "focus_pos": cursor_target,
            "click_pos": click_pos,
            "mouse_pos": self.mouse_pos,
            "status": status,
        }

    def close(self) -> None:
        self.cap.release()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def run_finger_mouse(camera_index: int = 0, config: Config | None = None) -> None:
    """Run the standalone OpenCV camera-dimension finger & pinch tracker."""
    tracker = FingerMouseTracker(camera_index=camera_index, config=config)
    try:
        while True:
            result = tracker.step(move_cursor=True, click_on_gesture=True)
            if not result["ok"]:
                break
            cv2.imshow("Finger & Pinch Track Mouse", result["frame"])
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
    finally:
        tracker.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Camera-dimension finger & pinch tracker")
    parser.add_argument("--camera", type=int, default=0, help="Webcam index (default: 0)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_finger_mouse(camera_index=args.camera)


if __name__ == "__main__":
    main()
