"""Pure functions for Finger-Track Chaos Keyboard Challenge (Vercel web edition).

No GUI, OpenCV, or OS-level input dependencies — safe for serverless Python
runtimes and directly unit-testable with pytest.
"""

from __future__ import annotations

import math
import random
import re
import string
from dataclasses import asdict, dataclass


@dataclass
class Config:
    """Tunable settings for Chaos Keyboard and Camera Finger Tracking."""

    chaos_enabled: bool = True
    avoid_same_letter: bool = True
    preserve_case: bool = True
    finger_margin_x: float = 0.12
    finger_margin_y: float = 0.12
    finger_smoothing: float = 0.45
    finger_deadzone_px: int = 3
    finger_dwell_frames: int = 12
    finger_dwell_radius_px: int = 28
    finger_cooldown_frames: int = 12
    click_indicator_frames: int = 8
    min_hand_area: int = 1200

    def to_dict(self) -> dict[str, object]:
        """Serialize configuration values for the web client."""
        return asdict(self)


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


def map_finger_to_screen(
    finger_x: float,
    finger_y: float,
    frame_width: int,
    frame_height: int,
    screen_width: int,
    screen_height: int,
    config: Config | None = None,
) -> tuple[int, int]:
    """Map a fingertip coordinate in camera-frame pixels to viewport coordinates."""
    if frame_width <= 0 or frame_height <= 0 or screen_width <= 0 or screen_height <= 0:
        return 0, 0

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
        int(round(clamped_x * (screen_width - 1))),
        int(round(clamped_y * (screen_height - 1))),
    )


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
