"""Pure functions for Finger-Track Chaos Keyboard Challenge.

Nothing here opens a window, reads a socket, or touches UI widgets.
That makes every acceptance criterion directly testable without a GUI.
"""

from __future__ import annotations

import math
import random
import re
import string
from dataclasses import dataclass


@dataclass
class Config:
    """Tunable settings for Chaos Keyboard and Camera Finger Tracking."""

    chaos_enabled: bool = True
    avoid_same_letter: bool = True
    preserve_case: bool = True
    # Camera-dimension finger tracking & hold-to-click settings.
    finger_margin_x: float = 0.12
    finger_margin_y: float = 0.12
    finger_smoothing: float = 0.45
    finger_deadzone_px: int = 3
    finger_dwell_frames: int = 12
    finger_dwell_radius_px: int = 28
    finger_cooldown_frames: int = 12
    click_indicator_frames: int = 8
    min_hand_area: int = 1200
    # Auto-brightness calibration: normalize each camera frame's mean luma
    # toward ``brightness_target`` (gamma + CLAHE) before skin segmentation,
    # so detection behaves the same in a dark room as in a bright one.
    auto_brightness: bool = True
    brightness_target: float = 115.0
    brightness_smoothing: float = 0.10
    gamma_min: float = 0.35
    gamma_max: float = 2.8
    dark_luma_threshold: float = 70.0
    bright_luma_threshold: float = 170.0


DEFAULT_CHALLENGE_WORDS: tuple[str, ...] = (
    "CHAOS",
    "FINGER",
    "PYTHON",
    "SCRAMBLE",
    "HACKATHON",
    "POINT",
    "TRACK",
)

QWERTY_LETTERS: tuple[str, ...] = tuple("QWERTYUIOPASDFGHJKLZXCVBNM")

WORD_SEPARATORS = re.compile(r"[\s,;]+")


def parse_challenge_words(
    raw_text: str,
    fallback: tuple[str, ...] = DEFAULT_CHALLENGE_WORDS,
    max_word_length: int = 24,
) -> tuple[str, ...]:
    """Turn free-form text into a list of playable challenge words.

    Tokens are split on whitespace, commas, and semicolons, then upper-cased
    and reduced to ASCII letters. Empty, over-long, and duplicate tokens are
    dropped while order is preserved. Falls back to ``fallback`` when no
    usable word remains.
    """
    words: list[str] = []
    seen: set[str] = set()
    for token in WORD_SEPARATORS.split(raw_text or ""):
        word = "".join(ch for ch in token.upper() if ch.isascii() and ch.isalpha())
        if not word or len(word) > max_word_length or word in seen:
            continue
        seen.add(word)
        words.append(word)
    return tuple(words) if words else tuple(fallback)


def pick_challenge_word(
    words: tuple[str, ...] | list[str],
    rng: random.Random | None = None,
    avoid: str | None = None,
) -> str:
    """Pick a random challenge word, avoiding an immediate repeat when possible."""
    pool = [w for w in words if w != avoid] or list(words)
    if not pool:
        return ""
    generator = rng or random
    return generator.choice(pool)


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


def recommended_gamma(
    mean_luma: float,
    target: float = 115.0,
    gamma_min: float = 0.35,
    gamma_max: float = 2.8,
) -> float:
    """Gamma that moves a frame's mean luma toward ``target``.

    Dark frames (mean luma below target) get gamma < 1, which brightens them;
    bright frames get gamma > 1, which darkens them. The result is clamped to
    ``[gamma_min, gamma_max]`` so near-black or near-white frames cannot
    produce extreme corrections.
    """
    luma = min(max(float(mean_luma), 1.0), 254.0)
    tgt = min(max(float(target), 1.0), 254.0)
    lo = max(float(gamma_min), 0.05)
    hi = max(float(gamma_max), lo)
    gamma = math.log(tgt / 255.0) / math.log(luma / 255.0)
    return min(max(gamma, lo), hi)


def describe_brightness(mean_luma: float, config: Config | None = None) -> dict[str, object]:
    """Classify a frame's mean luma and report the gamma auto-calibration would use."""
    cfg = config or Config()
    luma = float(mean_luma)
    if luma < cfg.dark_luma_threshold:
        band = "dark"
    elif luma > cfg.bright_luma_threshold:
        band = "bright"
    else:
        band = "normal"
    return {
        "band": band,
        "mean_luma": luma,
        "gamma": recommended_gamma(
            luma,
            target=cfg.brightness_target,
            gamma_min=cfg.gamma_min,
            gamma_max=cfg.gamma_max,
        ),
        "target": cfg.brightness_target,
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


def adaptive_smooth_cursor(
    current_pos: tuple[int, int] | None,
    target_pos: tuple[int, int],
    config: Config | None = None,
    min_smoothing: float = 0.18,
    max_smoothing: float = 0.78,
    speed_scale_px: float = 80.0,
) -> tuple[int, int]:
    """Smooth cursor movement with speed-adaptive EMA.

    Uses lower smoothing when the finger is nearly still (reducing dwell jitter)
    and higher smoothing during fast hand motion (reducing lag).
    """
    if current_pos is None:
        return target_pos

    cfg = config or Config()
    dx = target_pos[0] - current_pos[0]
    dy = target_pos[1] - current_pos[1]
    dist = math.hypot(dx, dy)
    if dist <= cfg.finger_deadzone_px:
        return current_pos

    base = min(max(cfg.finger_smoothing, 0.05), 1.0)
    low = min(min_smoothing, base)
    high = max(max_smoothing, base)
    t = min(1.0, dist / max(1.0, speed_scale_px))
    alpha = low + (high - low) * t
    return (
        int(round(current_pos[0] + dx * alpha)),
        int(round(current_pos[1] + dy * alpha)),
    )


def update_dwell_click_detector(
    finger_pos: tuple[int, int] | None,
    anchor_pos: tuple[int, int] | None,
    hold_frames: int,
    cooldown_left: int,
    config: Config | None = None,
) -> tuple[bool, tuple[int, int] | None, int, int]:
    """Trigger a click when the finger holds steady within ``finger_dwell_radius_px``.

    Returns ``(clicked, new_anchor_pos, new_hold_frames, new_cooldown_left)``.
    """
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
    hold_frames: int,
    cooldown_left: int,
    clicked: bool,
    config: Config | None = None,
) -> dict[str, object]:
    """Build pure state for the finger hold-to-click HUD indicator."""
    cfg = config or Config()
    required = max(1, cfg.finger_dwell_frames)

    if clicked:
        return {
            "state": "CLICKED",
            "progress": 1.0,
            "hold_frames": required,
            "required_frames": required,
            "cooldown_left": cooldown_left,
            "label": "FINGER CLICK!",
        }

    if not finger_detected:
        return {
            "state": "MISSING",
            "progress": 0.0,
            "hold_frames": 0,
            "required_frames": required,
            "cooldown_left": cooldown_left,
            "label": "SHOW FINGER TO CAMERA",
        }

    if cooldown_left > 0:
        return {
            "state": "COOLDOWN",
            "progress": 0.0,
            "hold_frames": 0,
            "required_frames": required,
            "cooldown_left": cooldown_left,
            "label": f"COOLDOWN ({cooldown_left})",
        }

    progress = min(max(hold_frames / required, 0.0), 1.0)
    if hold_frames > 1:
        return {
            "state": "HOLDING",
            "progress": progress,
            "hold_frames": hold_frames,
            "required_frames": required,
            "cooldown_left": 0,
            "label": f"HOLDING ({min(hold_frames, required)}/{required})",
        }

    return {
        "state": "TRACKING",
        "progress": 0.0,
        "hold_frames": hold_frames,
        "required_frames": required,
        "cooldown_left": 0,
        "label": "TRACKING (hold steady to click)",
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
