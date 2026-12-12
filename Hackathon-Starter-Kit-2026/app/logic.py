"""Pure functions for Finger-Track Chaos Keyboard Challenge.

Nothing here opens a window, reads a socket, or touches UI widgets.
That makes every acceptance criterion directly testable without a GUI.
"""

from __future__ import annotations

import math
import random
import string
from dataclasses import dataclass


@dataclass
class Config:
    """Tunable settings for Chaos Keyboard and Camera Finger/Pinch Tracking."""

    chaos_enabled: bool = True
    avoid_same_letter: bool = True
    preserve_case: bool = True
    # Camera-dimension finger tracking settings.
    finger_margin_x: float = 0.12
    finger_margin_y: float = 0.12
    finger_smoothing: float = 0.45
    finger_deadzone_px: int = 3
    min_hand_area: int = 1200
    # Pinch-to-click settings (primary click gesture).
    pinch_close_ratio: float = 0.85
    pinch_open_ratio: float = 1.15
    pinch_confirm_frames: int = 2
    pinch_cooldown_frames: int = 10
    # Optional dwell (hold-steady) click fallback.
    dwell_click_enabled: bool = False
    finger_dwell_frames: int = 14
    finger_dwell_radius_px: int = 26
    finger_cooldown_frames: int = 12
    click_indicator_frames: int = 8


DEFAULT_CHALLENGE_WORDS: tuple[str, ...] = (
    "CHAOS",
    "PINCH",
    "FINGER",
    "PYTHON",
    "SCRAMBLE",
    "HACKATHON",
    "TRACK",
)

QWERTY_LETTERS: tuple[str, ...] = tuple("QWERTYUIOPASDFGHJKLZXCVBNM")


def randomize_char(
    ch: str,
    config: Config | None = None,
    rng: random.Random | None = None,
) -> str:
    """Return a randomized replacement for a single alphabetical character.

    Non-letter characters (spaces, digits, punctuation) are returned unchanged.
    """
    if len(ch) != 1 or not ch.isalpha() or ch not in string.ascii_letters:
        return ch

    cfg = config or Config()
    generator = rng or random

    if cfg.preserve_case:
        pool = string.ascii_uppercase if ch.isupper() else string.ascii_lowercase
    else:
        pool = string.ascii_letters

    if cfg.avoid_same_letter and len(pool) > 1:
        pool = pool.replace(ch, "")

    return generator.choice(pool)


def process_key_input(
    ch: str,
    chaos_enabled: bool = True,
    config: Config | None = None,
    rng: random.Random | None = None,
) -> tuple[str, bool]:
    """Process a typed character and return ``(output_char, was_scrambled)``."""
    if not ch or not chaos_enabled:
        return ch, False

    out = randomize_char(ch, config=config, rng=rng)
    was_scrambled = ch in string.ascii_letters
    return out, was_scrambled


def summarize_chaos(total_chars: int, scrambled_chars: int) -> dict[str, int | float]:
    """Aggregate typing counts into stats for the status bar."""
    safe_total = max(0, total_chars)
    safe_scrambled = max(0, min(scrambled_chars, safe_total))
    chaos_pct = round((safe_scrambled / safe_total) * 100, 1) if safe_total else 0.0
    return {
        "total_chars": safe_total,
        "scrambled_chars": safe_scrambled,
        "chaos_percent": chaos_pct,
    }


def camera_tracking_bounds(
    frame_width: int,
    frame_height: int,
    config: Config | None = None,
) -> tuple[int, int, int, int]:
    """Return the active camera-frame rectangle ``(x1, y1, x2, y2)`` mapped to the screen."""
    if frame_width <= 0 or frame_height <= 0:
        return 0, 0, 0, 0
    cfg = config or Config()
    mx = min(max(cfg.finger_margin_x, 0.0), 0.45)
    my = min(max(cfg.finger_margin_y, 0.0), 0.45)
    x1 = int(round(frame_width * mx))
    y1 = int(round(frame_height * my))
    x2 = max(x1 + 1, int(round(frame_width * (1.0 - mx))))
    y2 = max(y1 + 1, int(round(frame_height * (1.0 - my))))
    return x1, y1, x2, y2


def map_finger_to_screen(
    finger_x: float,
    finger_y: float,
    frame_width: int,
    frame_height: int,
    screen_width: int,
    screen_height: int,
    config: Config | None = None,
    target_rect: tuple[int, int, int, int] | None = None,
) -> tuple[int, int]:
    """Map a fingertip coordinate in camera-frame pixels directly to screen coordinates."""
    if target_rect is not None:
        origin_x, origin_y, region_w, region_h = target_rect
    else:
        origin_x, origin_y, region_w, region_h = 0, 0, screen_width, screen_height

    if frame_width <= 0 or frame_height <= 0 or region_w <= 0 or region_h <= 0:
        return origin_x, origin_y

    cfg = config or Config()
    mx = min(max(cfg.finger_margin_x, 0.0), 0.45)
    my = min(max(cfg.finger_margin_y, 0.0), 0.45)

    span_x = max(1e-6, 1.0 - 2.0 * mx)
    span_y = max(1e-6, 1.0 - 2.0 * my)
    norm_x = (finger_x / frame_width - mx) / span_x
    norm_y = (finger_y / frame_height - my) / span_y

    clamped_x = min(max(norm_x, 0.0), 1.0)
    clamped_y = min(max(norm_y, 0.0), 1.0)
    return (
        origin_x + int(round(clamped_x * (region_w - 1))),
        origin_y + int(round(clamped_y * (region_h - 1))),
    )


def smooth_cursor(
    current_pos: tuple[int, int] | None,
    target_pos: tuple[int, int],
    config: Config | None = None,
) -> tuple[int, int]:
    """Apply exponential smoothing and deadzone filtering to cursor movement."""
    if current_pos is None:
        return target_pos

    cfg = config or Config()
    alpha = min(max(cfg.finger_smoothing, 0.01), 1.0)
    dx = target_pos[0] - current_pos[0]
    dy = target_pos[1] - current_pos[1]

    if abs(dx) <= cfg.finger_deadzone_px and abs(dy) <= cfg.finger_deadzone_px:
        return current_pos

    next_x = int(round(current_pos[0] + dx * alpha))
    next_y = int(round(current_pos[1] + dy * alpha))
    return next_x, next_y


def cluster_fingertips(
    hull_points: list[tuple[int, int]],
    palm_center: tuple[int, int],
    palm_radius: float,
    min_separation: float | None = None,
) -> list[tuple[int, int]]:
    """Select distinct fingertip candidates from convex-hull vertices around the palm."""
    if not hull_points or palm_radius <= 0:
        return []

    px, py = palm_center
    min_reach = max(12.0, palm_radius * 1.32)
    wrist_cutoff = py + palm_radius * 1.15
    sep = min_separation if min_separation is not None else max(18.0, palm_radius * 0.50)

    candidates: list[tuple[float, tuple[int, int]]] = []
    for hx, hy in hull_points:
        if hy > wrist_cutoff:
            continue
        dist = math.hypot(hx - px, hy - py)
        if dist >= min_reach:
            candidates.append((dist, (int(hx), int(hy))))

    # Keep the furthest vertices first and suppress nearby duplicates along the same finger.
    candidates.sort(key=lambda item: item[0], reverse=True)
    tips: list[tuple[int, int]] = []
    for _, pt in candidates:
        if all(math.hypot(pt[0] - t[0], pt[1] - t[1]) >= sep for t in tips):
            tips.append(pt)
        if len(tips) >= 5:
            break

    # Order highest (smallest y) first so tips[0] is the primary pointing fingertip.
    tips.sort(key=lambda pt: (pt[1], pt[0]))
    return tips


def compute_pinch_ratio(
    fingertips: list[tuple[int, int]],
    palm_radius: float,
) -> float | None:
    """Return normalized distance between the two closest-to-top fingertips over ``palm_radius``."""
    if len(fingertips) < 2 or palm_radius <= 0:
        return None
    primary = fingertips[0]
    nearest_dist = min(
        math.hypot(primary[0] - other[0], primary[1] - other[1])
        for other in fingertips[1:]
    )
    return nearest_dist / palm_radius


def update_pinch_click_detector(
    finger_detected: bool,
    finger_count: int,
    pinch_ratio: float | None,
    has_pinch_hole: bool,
    screen_pos: tuple[int, int] | None,
    was_open: bool,
    pinch_streak: int,
    latched: bool,
    cooldown_left: int,
    aim_pos: tuple[int, int] | None,
    config: Config | None = None,
) -> dict[str, object]:
    """Detect intentional thumb-index pinch clicks with hysteresis and aim locking.

    Supports three reliable pinch cues:
    1. Two fingertips come within ``pinch_close_ratio * palm_radius``.
    2. A closed thumb-index loop hole (``has_pinch_hole``) forms inside the hand contour.
    3. An open thumb+index pose (``was_open``) collapses into a single merged tip.
    """
    cfg = config or Config()
    if cooldown_left > 0:
        cooldown_left -= 1

    if not finger_detected:
        return {
            "clicked": False,
            "is_pinching": False,
            "was_open": False,
            "pinch_streak": 0,
            "latched": False,
            "cooldown_left": cooldown_left,
            "aim_pos": None,
            "click_pos": None,
        }

    close_pinch = pinch_ratio is not None and pinch_ratio <= cfg.pinch_close_ratio
    merged_pinch = was_open and finger_count == 1
    is_pinching = bool(has_pinch_hole or close_pinch or merged_pinch)

    is_clearly_open = (
        not has_pinch_hole
        and finger_count >= 2
        and (pinch_ratio is None or pinch_ratio >= cfg.pinch_open_ratio)
    )

    if latched:
        # Must reopen hand/pinch before another pinch click can arm.
        still_latched = not is_clearly_open
        return {
            "clicked": False,
            "is_pinching": is_pinching,
            "was_open": is_clearly_open,
            "pinch_streak": 0,
            "latched": still_latched,
            "cooldown_left": cooldown_left,
            "aim_pos": screen_pos if is_clearly_open else aim_pos,
            "click_pos": None,
        }

    if is_pinching:
        next_streak = pinch_streak + 1
        locked_pos = aim_pos or screen_pos
        required = max(1, cfg.pinch_confirm_frames)
        if next_streak >= required and cooldown_left == 0:
            return {
                "clicked": True,
                "is_pinching": True,
                "was_open": False,
                "pinch_streak": 0,
                "latched": True,
                "cooldown_left": cfg.pinch_cooldown_frames,
                "aim_pos": locked_pos,
                "click_pos": locked_pos,
            }
        return {
            "clicked": False,
            "is_pinching": True,
            "was_open": was_open,
            "pinch_streak": next_streak,
            "latched": False,
            "cooldown_left": cooldown_left,
            "aim_pos": locked_pos,
            "click_pos": None,
        }

    next_open = was_open or is_clearly_open
    return {
        "clicked": False,
        "is_pinching": False,
        "was_open": next_open,
        "pinch_streak": 0,
        "latched": False,
        "cooldown_left": cooldown_left,
        "aim_pos": screen_pos,
        "click_pos": None,
    }


def update_dwell_click_detector(
    finger_pos: tuple[int, int] | None,
    anchor_pos: tuple[int, int] | None,
    hold_frames: int,
    cooldown_left: int,
    config: Config | None = None,
) -> tuple[bool, tuple[int, int] | None, int, int]:
    """Trigger a click when the finger holds steady within ``finger_dwell_radius_px``."""
    cfg = config or Config()
    if cooldown_left > 0:
        cooldown_left -= 1

    if finger_pos is None:
        return False, None, 0, cooldown_left

    if cooldown_left > 0:
        return False, finger_pos, 0, cooldown_left

    if anchor_pos is None:
        return False, finger_pos, 1, 0

    dist = math.hypot(finger_pos[0] - anchor_pos[0], finger_pos[1] - anchor_pos[1])
    if dist > cfg.finger_dwell_radius_px:
        return False, finger_pos, 1, 0

    next_hold = hold_frames + 1
    required = max(1, cfg.finger_dwell_frames)
    if next_hold >= required:
        return True, finger_pos, 0, cfg.finger_cooldown_frames

    return False, anchor_pos, next_hold, 0


def describe_finger_indicator(
    finger_detected: bool,
    is_pinching: bool = False,
    pinch_streak: int = 0,
    was_open: bool = False,
    latched: bool = False,
    hold_frames: int = 0,
    cooldown_left: int = 0,
    clicked: bool = False,
    dwell_enabled: bool = False,
    config: Config | None = None,
) -> dict[str, object]:
    """Build pure state for the pinch & finger-hold click indicator HUD."""
    cfg = config or Config()
    pinch_req = max(1, cfg.pinch_confirm_frames)
    dwell_req = max(1, cfg.finger_dwell_frames)

    if clicked:
        return {
            "state": "CLICKED",
            "progress": 1.0,
            "hold_frames": pinch_req,
            "required_frames": pinch_req,
            "cooldown_left": cooldown_left,
            "label": "PINCH CLICK!",
        }

    if not finger_detected:
        return {
            "state": "MISSING",
            "progress": 0.0,
            "hold_frames": 0,
            "required_frames": pinch_req,
            "cooldown_left": cooldown_left,
            "label": "SHOW HAND / FINGER TO CAMERA",
        }

    if latched:
        return {
            "state": "RELEASE",
            "progress": 1.0,
            "hold_frames": pinch_req,
            "required_frames": pinch_req,
            "cooldown_left": cooldown_left,
            "label": "OPEN FINGERS TO RESET",
        }

    if cooldown_left > 0:
        return {
            "state": "COOLDOWN",
            "progress": 0.0,
            "hold_frames": 0,
            "required_frames": pinch_req,
            "cooldown_left": cooldown_left,
            "label": f"COOLDOWN ({cooldown_left})",
        }

    if is_pinching:
        prog = min(max(pinch_streak / pinch_req, 0.35), 1.0)
        return {
            "state": "PINCHING",
            "progress": prog,
            "hold_frames": pinch_streak,
            "required_frames": pinch_req,
            "cooldown_left": 0,
            "label": f"PINCHING ({min(pinch_streak, pinch_req)}/{pinch_req})",
        }

    if dwell_enabled and hold_frames > 1:
        prog = min(max(hold_frames / dwell_req, 0.0), 1.0)
        return {
            "state": "HOLDING",
            "progress": prog,
            "hold_frames": hold_frames,
            "required_frames": dwell_req,
            "cooldown_left": 0,
            "label": f"HOLDING ({min(hold_frames, dwell_req)}/{dwell_req})",
        }

    if was_open:
        return {
            "state": "ARMED",
            "progress": 0.0,
            "hold_frames": 0,
            "required_frames": pinch_req,
            "cooldown_left": 0,
            "label": "AIMING (pinch thumb+index to click)",
        }

    return {
        "state": "TRACKING",
        "progress": 0.0,
        "hold_frames": 0,
        "required_frames": pinch_req,
        "cooldown_left": 0,
        "label": "TRACKING (spread 2 fingers, pinch to click)",
    }


def hit_test_rect(
    x: int,
    y: int,
    rects: list[tuple[int, int, int, int]],
) -> int | None:
    """Return index of the first ``(left, top, width, height)`` rect containing ``(x, y)``."""
    for idx, (rx, ry, rw, rh) in enumerate(rects):
        if rw > 0 and rh > 0 and rx <= x < rx + rw and ry <= y < ry + rh:
            return idx
    return None


def shuffle_keyboard_keys(
    keys: tuple[str, ...] | list[str] = QWERTY_LETTERS,
    rng: random.Random | None = None,
) -> list[str]:
    """Return a shuffled copy of the keyboard letter keys."""
    generator = rng or random
    shuffled = list(keys)
    generator.shuffle(shuffled)
    return shuffled


def check_word_progress(typed_text: str, target_word: str) -> dict[str, object]:
    """Evaluate typed text against the challenge target word."""
    clean_typed = typed_text.strip().upper()
    clean_target = target_word.strip().upper()
    matched_prefix = 0
    for a, b in zip(clean_typed, clean_target):
        if a == b:
            matched_prefix += 1
        else:
            break
    return {
        "typed": clean_typed,
        "target": clean_target,
        "matched_prefix": matched_prefix,
        "completed": bool(clean_target) and clean_typed == clean_target,
    }
