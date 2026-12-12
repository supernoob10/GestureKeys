"""Tests for Finger & Pinch Chaos Keyboard Challenge logic, window, and Flask companion.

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

from app.finger_mouse import detect_hand_and_fingers
from app.logic import (
    QWERTY_LETTERS,
    Config,
    camera_tracking_bounds,
    check_word_progress,
    cluster_fingertips,
    compute_pinch_ratio,
    describe_finger_indicator,
    hit_test_rect,
    map_finger_to_screen,
    process_key_input,
    randomize_char,
    shuffle_keyboard_keys,
    smooth_cursor,
    summarize_chaos,
    update_dwell_click_detector,
    update_pinch_click_detector,
)
from app.main import create_app
from app.window import ChaosWindow, frame_to_ppm_bytes


# ---- AC-01: Camera-Dimension Hand & Finger-to-Screen Mapping ----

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


def test_ac01_detect_hand_and_multiple_fingertips():
    # Synthetic palm with extended index finger pointing up + thumb extended to the left
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    skin_bgr = (120, 155, 210)
    cv2.circle(frame, (320, 290), 52, skin_bgr, -1)  # palm
    cv2.line(frame, (320, 260), (320, 120), skin_bgr, 22)  # index finger
    cv2.line(frame, (285, 290), (200, 235), skin_bgr, 22)  # spread thumb

    reading = detect_hand_and_fingers(frame, face_cascade=None, min_hand_area=500)
    assert reading is not None
    assert len(reading.fingertips) >= 2
    # Primary pointing tip is the raised index finger near (320, 120)
    assert 300 <= reading.tip_px[0] <= 340
    assert 105 <= reading.tip_px[1] <= 140
    assert reading.pinch_ratio is not None and reading.pinch_ratio > 1.0


# ---- AC-02: Pinch-to-Click Detection ----

def test_ac02_pinch_click_triggers_latches_and_resets():
    cfg = Config(
        pinch_close_ratio=0.85,
        pinch_open_ratio=1.15,
        pinch_confirm_frames=2,
        pinch_cooldown_frames=4,
    )
    # 1. Open thumb + index aiming at (900, 500)
    st = update_pinch_click_detector(
        True, 2, 1.8, False, (900, 500), False, 0, False, 0, None, cfg
    )
    assert st["clicked"] is False
    assert st["was_open"] is True
    assert st["aim_pos"] == (900, 500)

    # 2. Fingers begin pinching together -> aims locked at (900, 500), frame 1 of 2
    st = update_pinch_click_detector(
        True, 2, 0.55, False, (915, 520),
        bool(st["was_open"]), int(st["pinch_streak"]), bool(st["latched"]),
        int(st["cooldown_left"]), st["aim_pos"], cfg,
    )
    assert st["clicked"] is False
    assert st["is_pinching"] is True
    assert st["aim_pos"] == (900, 500)

    # 3. Pinch confirmed on frame 2 -> triggers click at locked aim_pos and latches
    st = update_pinch_click_detector(
        True, 1, None, False, (925, 535),
        bool(st["was_open"]), int(st["pinch_streak"]), bool(st["latched"]),
        int(st["cooldown_left"]), st["aim_pos"], cfg,
    )
    assert st["clicked"] is True
    assert st["click_pos"] == (900, 500)
    assert st["latched"] is True

    # 4. Holding pinch closed does not double-click
    st = update_pinch_click_detector(
        True, 1, None, True, (925, 535),
        bool(st["was_open"]), int(st["pinch_streak"]), bool(st["latched"]),
        int(st["cooldown_left"]), st["aim_pos"], cfg,
    )
    assert st["clicked"] is False
    assert st["latched"] is True

    # 5. Reopening fingers clears latch so next pinch can fire
    st = update_pinch_click_detector(
        True, 2, 1.6, False, (950, 540),
        bool(st["was_open"]), int(st["pinch_streak"]), bool(st["latched"]),
        int(st["cooldown_left"]), st["aim_pos"], cfg,
    )
    assert st["latched"] is False
    assert st["was_open"] is True


def test_ac02_detect_pinch_loop_hole_and_dwell_fallback():
    # Closed thumb+index ring creates an interior hole in the hand contour
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    skin_bgr = (120, 155, 210)
    cv2.circle(frame, (320, 300), 54, skin_bgr, -1)
    cv2.circle(frame, (310, 195), 48, skin_bgr, 20)  # closed pinch loop

    reading = detect_hand_and_fingers(frame, face_cascade=None, min_hand_area=500)
    assert reading is not None
    assert reading.has_pinch_hole is True

    # Pure fingertip clustering & pinch ratio helpers
    tips = cluster_fingertips([(320, 120), (322, 125), (210, 230)], (320, 290), 50.0)
    assert len(tips) == 2
    assert compute_pinch_ratio(tips, 50.0) == pytest.approx(((110**2 + 110**2) ** 0.5) / 50.0)

    # Dwell fallback still works when explicitly enabled
    cfg = Config(finger_dwell_frames=3, finger_dwell_radius_px=25, finger_cooldown_frames=4)
    anchor, hold, cooldown = None, 0, 0
    for _ in range(2):
        clicked, anchor, hold, cooldown = update_dwell_click_detector((500, 400), anchor, hold, cooldown, cfg)
        assert clicked is False
    clicked, anchor, hold, cooldown = update_dwell_click_detector((505, 404), anchor, hold, cooldown, cfg)
    assert clicked is True
    assert cooldown == 4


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
        win = ChaosWindow(root, config=Config(chaos_enabled=False), fullscreen=False)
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


# ---- AC-05: Pinch Click Indicator & Integrated Side Camera ----

def test_ac05_finger_indicator_states():
    cfg = Config(pinch_confirm_frames=2, pinch_cooldown_frames=6)

    missing = describe_finger_indicator(False, config=cfg)
    assert missing["state"] == "MISSING"

    armed = describe_finger_indicator(True, was_open=True, config=cfg)
    assert armed["state"] == "ARMED"
    assert "pinch" in str(armed["label"]).lower()

    pinching = describe_finger_indicator(True, is_pinching=True, pinch_streak=1, config=cfg)
    assert pinching["state"] == "PINCHING"
    assert pinching["progress"] == pytest.approx(0.5)

    clicked = describe_finger_indicator(True, clicked=True, cooldown_left=6, config=cfg)
    assert clicked["state"] == "CLICKED"
    assert clicked["label"] == "PINCH CLICK!"

    release = describe_finger_indicator(True, latched=True, config=cfg)
    assert release["state"] == "RELEASE"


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
        cfg = Config(pinch_confirm_frames=2)

        win.update_camera_preview(dummy_frame)
        assert win._camera_photo is not None

        win.update_focus_telemetry(
            (320, 240), (640, 480), (960, 540), (960, 540), 1920, 1080,
            finger_count=2, pinch_ratio=1.35,
        )
        assert "(320, 240)" in win.camera_coords_var.get()
        assert "2 | 1.35" in win.pinch_coords_var.get()
        assert "(960, 540)" in win.focus_coords_var.get()

        win.update_finger_indicator_ui(
            describe_finger_indicator(True, is_pinching=True, pinch_streak=1, config=cfg)
        )
        assert "PINCHING (1/2)" in win.indicator_var.get()

        win.update_finger_indicator_ui(
            describe_finger_indicator(True, clicked=True, config=cfg), flash_active=True
        )
        assert win.indicator_var.get() == "PINCH CLICK!"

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
