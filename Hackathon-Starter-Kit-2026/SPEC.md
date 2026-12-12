# Project Specification

*Define what your application should do. Write **3–5 acceptance criteria** using the Given / When / Then format. Every acceptance criterion must be specific and verifiable through an automated test.*

## Acceptance Criteria

### AC-01: Camera-Dimension Hand & Finger-to-Screen Mapping

- **Given** a camera frame containing a hand with palm distance-transform center and clustered fingertips
- **When** `detect_hand_and_fingers` and `map_finger_to_screen` locate the primary fingertip and map camera dimensions to screen space
- **Then** the fingertip maps accurately to screen coordinates and moves the OS mouse cursor to that screen position

### AC-02: Pinch-to-Click Detection

- **Given** an open thumb-and-index finger pose aiming over a target
- **When** `update_pinch_click_detector` detects the fingers pinching together (narrow gap, closed pinch loop, or merged tip)
- **Then** it locks the aim position, triggers a single pinch click, and latches until the fingers reopen

### AC-03: Shuffle Keyboard Keys on Every Click

- **Given** the fullscreen on-screen keyboard layout in Chaos Mode
- **When** the user clicks (or pinches on) any key
- **Then** the typed character is appended and all 26 letter keys shuffle positions

### AC-04: Word Challenge Tracking

- **Given** a target challenge word (e.g. `CHAOS`)
- **When** the user spells the target word using the shuffling keyboard
- **Then** `check_word_progress` reports prefix progress and marks the word as completed

### AC-05: Pinch Click Indicator & Integrated Side Camera

- **Given** finger control is active inside the fullscreen app
- **When** the user spreads two fingers to aim, pinches together, and triggers a click
- **Then** `describe_finger_indicator`, the side-mounted live camera feed, and the window HUD display `ARMED`, `PINCHING`, `CLICKED`, and `RELEASE` states while triggering the hovered button

## Out of Scope

List features, functionalities, or improvements that your team intentionally will not implement during the Mini-Hackathon.

- Multi-monitor tracking profiles
- Saving/exporting typed chaos logs to disk
- Custom per-key probability weights

## Acceptance Criteria Verification

Use this section to track whether your acceptance criteria have been implemented and tested.

| ID | Implemented | Automated Test | Test Passed |
|---|---|---|---|
| AC-01 | Yes | `test_ac01_camera_dimension_finger_mapping`, `test_ac01_detect_hand_and_multiple_fingertips` | Yes |
| AC-02 | Yes | `test_ac02_pinch_click_triggers_latches_and_resets`, `test_ac02_detect_pinch_loop_hole_and_dwell_fallback` | Yes |
| AC-03 | Yes | `test_ac03_keyboard_shuffles_on_click` | Yes |
| AC-04 | Yes | `test_ac04_word_challenge_progress`, `test_ac04_word_completed_not_double_counted` | Yes |
| AC-05 | Yes | `test_ac05_finger_indicator_states`, `test_ac05_window_indicator_embedded_camera_and_hit_test` | Yes |
