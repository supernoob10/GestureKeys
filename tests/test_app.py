"""Tests for Finger-Track Chaos Keyboard Challenge logic, window, and Flask companion.

Run from the repository root:

    python -m pytest
"""

from __future__ import annotations

import random
import string
import tkinter as tk

import cv2
import numpy as np
import pytest

from app.finger_mouse import (
    detect_fingertip,
    frame_mean_luma,
    normalize_frame_brightness,
)
from app.logic import (
    DEFAULT_CHALLENGE_WORDS,
    QWERTY_LETTERS,
    Config,
    camera_tracking_bounds,
    check_word_progress,
    describe_brightness,
    describe_finger_indicator,
    hit_test_rect,
    map_finger_to_screen,
    parse_challenge_words,
    pick_challenge_word,
    process_key_input,
    randomize_char,
    recommended_gamma,
    shuffle_keyboard_keys,
    smooth_cursor,
    summarize_chaos,
    update_dwell_click_detector,
)
from app.main import create_app
from app.window import ChaosWindow, frame_to_ppm_bytes
from app.words import DEFAULT_WORDS_FILENAME, load_challenge_words


# ---- AC-01: Camera-Dimension Finger-to-Screen Mapping ----

def test_ac01_camera_dimension_finger_mapping():
    cfg = Config(finger_margin_x=0.10, finger_margin_y=0.10)
    assert camera_tracking_bounds(640, 480, cfg) == (64, 48, 576, 432)

    assert map_finger_to_screen(64, 48, 640, 480, 1920, 1080, cfg) == (0, 0)
    cx, cy = map_finger_to_screen(320, 240, 640, 480, 1920, 1080, cfg)
    assert (cx, cy) in ((960, 540), (959, 539))
    assert map_finger_to_screen(576, 432, 640, 480, 1920, 1080, cfg) == (1919, 1079)

    zero_cfg = Config(finger_margin_x=0.0, finger_margin_y=0.0)
    assert map_finger_to_screen(0, 0, 1280, 720, 1920, 1080, zero_cfg) == (0, 0)
    assert map_finger_to_screen(1280, 720, 1280, 720, 1920, 1080, zero_cfg) == (1919, 1079)


def test_ac01_detect_fingertip_on_synthetic_hand():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    skin_bgr = (120, 155, 210)
    cv2.rectangle(frame, (280, 220), (360, 360), skin_bgr, -1)
    cv2.rectangle(frame, (310, 90), (332, 230), skin_bgr, -1)

    reading = detect_fingertip(frame, face_cascade=None, min_hand_area=500)
    assert reading is not None
    tip_x, tip_y = reading.tip_px
    assert 305 <= tip_x <= 337
    assert 85 <= tip_y <= 105


# ---- AC-02: Finger Hold-to-Click Detection ----

def test_ac02_dwell_click_triggers_and_cools_down():
    cfg = Config(finger_dwell_frames=3, finger_dwell_radius_px=25, finger_cooldown_frames=4)
    anchor, hold, cooldown = None, 0, 0

    for expected_hold in (1, 2):
        clicked, anchor, hold, cooldown = update_dwell_click_detector(
            (500, 400), anchor, hold, cooldown, cfg
        )
        assert clicked is False
        assert hold == expected_hold

    clicked, anchor, hold, cooldown = update_dwell_click_detector(
        (508, 405), anchor, hold, cooldown, cfg
    )
    assert clicked is True
    assert hold == 0
    assert cooldown == 4

    clicked, anchor, hold, cooldown = update_dwell_click_detector(
        (508, 405), anchor, hold, cooldown, cfg
    )
    assert clicked is False
    assert cooldown == 3

    clicked, anchor, hold, cooldown = update_dwell_click_detector(
        (800, 700), (500, 400), 2, 0, cfg
    )
    assert clicked is False
    assert anchor == (800, 700)
    assert hold == 1


# ---- AC-03: Shuffle Keyboard Keys on Every Click ----

def test_ac03_keyboard_shuffles_on_click():
    shuffled = shuffle_keyboard_keys(QWERTY_LETTERS, rng=random.Random(7))
    assert set(shuffled) == set(QWERTY_LETTERS)
    assert shuffled != list(QWERTY_LETTERS)

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display not available in headless environment")

    root.withdraw()
    try:
        win = ChaosWindow(root, rng=random.Random(7))
        assert win.is_fullscreen is True
        initial_order = list(win.key_order)
        first_letter = initial_order[0]
        win.on_key_click(0)

        assert win.typed_text == first_letter
        assert win.click_count == 1
        assert win.key_order != initial_order

        win.clear_text()
        assert win.typed_text == ""
        assert win.click_count == 0
    finally:
        root.destroy()


# ---- AC-04: Word Challenge Tracking ----

def test_ac04_word_challenge_progress():
    partial = check_word_progress("CH", "CHAOS")
    assert partial["matched_prefix"] == 2
    assert partial["completed"] is False

    done = check_word_progress("chaos", "CHAOS")
    assert done["matched_prefix"] == 5
    assert done["completed"] is True


def test_ac04_word_completed_not_double_counted():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display not available in headless environment")

    root.withdraw()
    try:
        win = ChaosWindow(
            root,
            config=Config(chaos_enabled=False),
            fullscreen=False,
            challenge_words=("CHAOS",),
        )
        win.chaos_enabled.set(False)
        for ch in "CHAOS":
            idx = win.key_order.index(ch)
            win.on_key_click(idx)
        assert win.words_completed == 1

        win.on_key_click(win.key_order.index("A"))
        win.on_backspace_click()
        assert win.typed_text == "CHAOS"
        assert win.words_completed == 1
    finally:
        root.destroy()


# ---- AC-05: Finger Click Indicator & Integrated Side Camera ----

def test_ac05_finger_indicator_states():
    cfg = Config(finger_dwell_frames=10, finger_cooldown_frames=6)

    missing = describe_finger_indicator(False, 0, 0, False, cfg)
    assert missing["state"] == "MISSING"
    assert missing["progress"] == 0.0

    tracking = describe_finger_indicator(True, 1, 0, False, cfg)
    assert tracking["state"] == "TRACKING"
    assert tracking["progress"] == 0.0

    holding = describe_finger_indicator(True, 5, 0, False, cfg)
    assert holding["state"] == "HOLDING"
    assert holding["progress"] == pytest.approx(0.5)
    assert "5/10" in str(holding["label"])

    clicked = describe_finger_indicator(True, 0, 6, True, cfg)
    assert clicked["state"] == "CLICKED"
    assert clicked["progress"] == 1.0
    assert clicked["label"] == "FINGER CLICK!"

    cooldown = describe_finger_indicator(True, 0, 4, False, cfg)
    assert cooldown["state"] == "COOLDOWN"
    assert cooldown["cooldown_left"] == 4


def test_ac05_window_indicator_embedded_camera_and_hit_test():
    assert hit_test_rect(15, 15, [(0, 0, 10, 10), (10, 10, 20, 20)]) == 1
    assert hit_test_rect(50, 50, [(0, 0, 10, 10)]) is None

    dummy_frame = np.zeros((240, 320, 3), dtype=np.uint8)
    ppm = frame_to_ppm_bytes(dummy_frame, max_width=160, max_height=120)
    assert ppm.startswith(b"P6 160 120 255\n")

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display not available in headless environment")

    root.withdraw()
    try:
        win = ChaosWindow(root, rng=random.Random(7), fullscreen=False)
        cfg = Config(finger_dwell_frames=10)

        win.update_camera_preview(dummy_frame)
        assert win._camera_photo is not None

        win.update_focus_telemetry((320, 240), (640, 480), (960, 540), (960, 540), 1920, 1080)
        assert "(320, 240)" in win.camera_coords_var.get()
        assert "(960, 540)" in win.focus_coords_var.get()
        assert "(960, 540)" in win.mouse_coords_var.get()

        win.update_finger_indicator_ui(describe_finger_indicator(True, 5, 0, False, cfg))
        assert "HOLDING (5/10)" in win.indicator_var.get()

        win.update_finger_indicator_ui(describe_finger_indicator(True, 0, 6, True, cfg), flash_active=True)
        assert win.indicator_var.get() == "FINGER CLICK!"

        root.geometry("1280x780-3200-3200")
        root.deiconify()
        root.update()
        btn = win.letter_buttons[0]
        expected_letter = btn.cget("text")
        bx = btn.winfo_rootx() + btn.winfo_width() // 2
        by = btn.winfo_rooty() + btn.winfo_height() // 2
        assert win._trigger_button_at_pos((bx, by)) is True
        assert win.typed_text == expected_letter
        assert win.click_count == 1
    finally:
        root.destroy()


# ---- AC-06: Auto-Brightness Calibration (dark / bright camera frames) ----

def _synthetic_hand_frame(bg, skin):
    frame = np.full((480, 640, 3), bg, dtype=np.uint8)
    cv2.rectangle(frame, (280, 220), (360, 360), skin, -1)
    cv2.rectangle(frame, (310, 90), (332, 230), skin, -1)
    return frame


def _scale_frame(frame, factor):
    return np.clip(frame.astype(np.float32) * factor, 0, 255).astype(np.uint8)


def test_ac06_recommended_gamma_adapts_to_brightness():
    # Dark frames need brightening (gamma < 1), bright frames darkening (gamma > 1).
    assert recommended_gamma(20.0) < 0.8
    assert recommended_gamma(115.0) == pytest.approx(1.0)
    assert recommended_gamma(220.0) > 1.3
    # Extreme luma values are clamped instead of exploding.
    assert recommended_gamma(1.0) == pytest.approx(0.35)
    assert recommended_gamma(254.0) == pytest.approx(2.8)

    assert describe_brightness(20.0)["band"] == "dark"
    assert describe_brightness(115.0)["band"] == "normal"
    assert describe_brightness(220.0)["band"] == "bright"
    assert describe_brightness(20.0)["gamma"] == pytest.approx(recommended_gamma(20.0))


def test_ac06_normalize_frame_brightness_moves_mean_toward_target():
    cfg = Config()
    normal = _synthetic_hand_frame((30, 30, 30), (120, 155, 210))
    dark = _scale_frame(normal, 0.25)
    bright = _synthetic_hand_frame((200, 200, 200), (210, 235, 255))
    dark_before = dark.copy()

    dark_norm = normalize_frame_brightness(dark, config=cfg)
    bright_norm = normalize_frame_brightness(bright, config=cfg)

    assert frame_mean_luma(dark) < 30
    assert frame_mean_luma(dark_norm) > frame_mean_luma(dark) + 40
    assert abs(frame_mean_luma(dark_norm) - cfg.brightness_target) < abs(
        frame_mean_luma(dark) - cfg.brightness_target
    )
    assert frame_mean_luma(bright_norm) < frame_mean_luma(bright)
    assert dark_norm.shape == dark.shape and dark_norm.dtype == dark.dtype
    assert np.array_equal(dark, dark_before)  # caller's frame is not mutated


def test_ac06_dark_and_noisy_frames_detect_fingertip():
    normal = _synthetic_hand_frame((30, 30, 30), (120, 155, 210))
    dark = _scale_frame(normal, 0.25)
    rng = np.random.default_rng(7)
    noisy_dark = np.clip(
        dark.astype(np.float32) + rng.normal(0, 6, dark.shape), 0, 255
    ).astype(np.uint8)

    for frame in (dark, noisy_dark):
        reading = detect_fingertip(frame, face_cascade=None, min_hand_area=500)
        assert reading is not None
        tip_x, tip_y = reading.tip_px
        assert 305 <= tip_x <= 337
        assert 85 <= tip_y <= 105


def test_ac06_bright_frame_still_detected():
    bright = _synthetic_hand_frame((200, 200, 200), (210, 235, 255))
    reading = detect_fingertip(bright, face_cascade=None, min_hand_area=500)
    assert reading is not None
    tip_x, tip_y = reading.tip_px
    assert 305 <= tip_x <= 337
    assert 85 <= tip_y <= 105


def test_ac06_auto_brightness_can_be_disabled():
    normal = _synthetic_hand_frame((30, 30, 30), (120, 155, 210))
    dark = _scale_frame(normal, 0.25)
    reading = detect_fingertip(
        dark,
        face_cascade=None,
        min_hand_area=500,
        config=Config(auto_brightness=False),
    )
    assert reading is None


# ---- AC-07: Custom Challenge Words From a Text File ----

def test_ac07_parse_challenge_words_normalizes_and_filters():
    assert parse_challenge_words("chaos, FINGER\n\n python; PyThOn 123 x! ") == (
        "CHAOS",
        "FINGER",
        "PYTHON",
        "X",
    )
    assert parse_challenge_words("a A b") == ("A", "B")
    assert parse_challenge_words("!!!  ,;", fallback=("FALL", "BACK")) == ("FALL", "BACK")
    assert parse_challenge_words("ok " + "z" * 30, fallback=("FB",)) == ("OK",)


def test_ac07_load_challenge_words_from_text_file(tmp_path):
    words_file = tmp_path / "words.txt"
    words_file.write_text("alpha\nbeta, GAMMA\n", encoding="utf-8")

    assert load_challenge_words(words_file) == ("ALPHA", "BETA", "GAMMA")
    assert load_challenge_words(None) == DEFAULT_CHALLENGE_WORDS
    with pytest.raises(OSError):
        load_challenge_words(tmp_path / "missing.txt")


def test_ac07_pick_challenge_word_is_random_and_avoids_repeat():
    rng = random.Random(1)
    picks = [pick_challenge_word(("A", "B", "C"), rng=rng) for _ in range(20)]

    assert set(picks) <= {"A", "B", "C"}
    assert len(set(picks)) > 1
    assert pick_challenge_word(("A", "B", "C"), rng=random.Random(5), avoid="A") in {"B", "C"}
    assert pick_challenge_word(("A",), rng=random.Random(5), avoid="A") == "A"
    assert pick_challenge_word((), rng=random.Random(5)) == ""


def test_ac07_window_loads_custom_words_from_file(tmp_path):
    words_file = tmp_path / "custom.txt"
    words_file.write_text("ONE TWO THREE", encoding="utf-8")

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display not available in headless environment")

    root.withdraw()
    try:
        win = ChaosWindow(
            root,
            rng=random.Random(3),
            fullscreen=False,
            challenge_words=("ONLY",),
        )
        assert win.challenge_words == ("ONLY",)
        assert win.target_word == "ONLY"

        assert win.load_words_from_file(words_file) is True
        assert win.challenge_words == ("ONE", "TWO", "THREE")
        assert win.target_word in win.challenge_words

        previous = win.target_word
        win.next_word()
        assert win.target_word in win.challenge_words
        assert win.target_word != previous

        assert win.load_words_from_file(tmp_path / "missing.txt") is False
    finally:
        root.destroy()


def test_ac07_default_words_file_is_shipped():
    from pathlib import Path

    root_words = Path(__file__).resolve().parent.parent / DEFAULT_WORDS_FILENAME
    assert root_words.is_file()
    assert load_challenge_words(root_words) == DEFAULT_CHALLENGE_WORDS


# ---- Legacy & helper unit tests ----

def test_randomize_letter_preserves_case():
    rng = random.Random(42)
    out_lower = randomize_char("a", rng=rng)
    assert out_lower in string.ascii_lowercase and out_lower != "a"
    out_upper = randomize_char("Z", rng=rng)
    assert out_upper in string.ascii_uppercase and out_upper != "Z"


def test_non_letters_pass_through():
    out, scrambled = process_key_input("!", chaos_enabled=True)
    assert out == "!" and scrambled is False
    assert summarize_chaos(10, 7) == {"total_chars": 10, "scrambled_chars": 7, "chaos_percent": 70.0}


def test_smooth_cursor_applies_ema_and_deadzone():
    cfg = Config(finger_smoothing=0.5, finger_deadzone_px=3)
    assert smooth_cursor(None, (500, 300), cfg) == (500, 300)
    assert smooth_cursor((500, 300), (502, 301), cfg) == (500, 300)
    assert smooth_cursor((500, 300), (700, 500), cfg) == (600, 400)


def test_adaptive_smooth_cursor_scales_with_speed():
    from app.logic import adaptive_smooth_cursor

    cfg = Config(finger_smoothing=0.45, finger_deadzone_px=3)
    assert adaptive_smooth_cursor(None, (500, 300), cfg) == (500, 300)
    assert adaptive_smooth_cursor((500, 300), (502, 301), cfg) == (500, 300)
    slow = adaptive_smooth_cursor((500, 300), (510, 300), cfg)
    fast = adaptive_smooth_cursor((500, 300), (600, 300), cfg)
    # Slow movement uses lower alpha than fast movement
    assert (slow[0] - 500) / 10.0 < (fast[0] - 500) / 100.0


# ---- Flask companion endpoints ----

@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


def test_index_serves_page(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Chaos Keyboard Typer" in resp.data


def test_chaos_endpoint_scrambles_letter(client):
    resp = client.post("/api/chaos", json={"char": "a"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["input"] == "a"
    assert data["scrambled"] is True
    assert data["output"] in string.ascii_lowercase
    assert data["output"] != "a"


def test_chaos_rejects_bad_input(client):
    assert client.post("/api/chaos", json={"char": "abc"}).status_code == 400
    assert client.post("/api/chaos", data="not json").status_code == 400


def test_stats_reflects_submitted_chars(client):
    client.post("/api/chaos", json={"char": "a"})
    client.post("/api/chaos", json={"char": " "})
    stats = client.get("/api/stats").get_json()
    assert stats == {"total_chars": 2, "scrambled_chars": 1, "chaos_percent": 50.0}
