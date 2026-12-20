# Project Specification

*Define what your application should do. Write **3–5 acceptance criteria** using the Given / When / Then format. Every acceptance criterion must be specific and verifiable through an automated test.*

## Acceptance Criteria

### AC-01: Camera-Dimension Finger-to-Screen Mapping

- **Given** a fingertip coordinate inside a camera frame of known width and height
- **When** `map_finger_to_screen` maps the fingertip using camera dimensions and active margin bounds
- **Then** the fingertip maps accurately to screen coordinates and moves the OS mouse cursor to that screen position

### AC-02: Finger Hold-to-Click Detection

- **Given** the finger tracker detects a fingertip holding steady within `finger_dwell_radius_px` for `finger_dwell_frames`
- **When** `update_dwell_click_detector` processes the hold frames
- **Then** it triggers a single finger click and enforces a cooldown before the next click

### AC-03: Shuffle Keyboard Keys on Every Click

- **Given** the fullscreen on-screen keyboard layout in Chaos Mode
- **When** the user clicks (or finger-holds on) any key
- **Then** the typed character is appended and all 26 letter keys shuffle positions

### AC-04: Word Challenge Tracking

- **Given** a target challenge word (e.g. `CHAOS`)
- **When** the user spells the target word using the shuffling keyboard
- **Then** `check_word_progress` reports prefix progress and marks the word as completed

### AC-05: Finger Click Indicator & Integrated Side Camera

- **Given** finger control is active inside the fullscreen app
- **When** a finger is detected, held steady over a key, and triggers a click
- **Then** `describe_finger_indicator`, the side-mounted live camera feed, and the window HUD display tracking (`TRACKING`), holding (`HOLDING`), and click flash (`CLICKED`) states while triggering the hovered button

### AC-06: Auto-Brightness Calibration for Finger Detection

- **Given** a fingertip in a camera frame whose mean luma is far below or above the target (dark room or bright room, including noisy low-light frames)
- **When** `detect_fingertip` auto-calibrates frame brightness (gamma toward `Config.brightness_target`, CLAHE on LAB lightness and median denoise on dark/bright frames, with luma temporally smoothed by the tracker), or `Config(auto_brightness=False)` disables it
- **Then** the fingertip is detected at the same position as in normal light, and disabling auto-brightness restores the original fixed-threshold behavior

### AC-07: Custom Challenge Words From a Text File

- **Given** a text file of words (one per line, or comma/space/semicolon separated)
- **When** the app loads it via the desktop `--words FILE` flag, an auto-detected `words.txt`, the in-app **Load Words** button, or the web `WORDS_FILE` environment variable / `vercel/words.txt`
- **Then** `parse_challenge_words` normalizes the words to upper-case letters and drops empty/duplicate/over-long tokens (falling back to the defaults when nothing usable remains), and the challenge picks a random word from the loaded list each round

## Out of Scope

List features, functionalities, or improvements that your team intentionally will not implement during the Mini-Hackathon.

- Multi-monitor tracking profiles
- Saving/exporting typed chaos logs to disk
- Custom per-key probability weights

## Acceptance Criteria Verification

Use this section to track whether your acceptance criteria have been implemented and tested.

| ID | Implemented | Automated Test | Test Passed |
|---|---|---|---|
| AC-01 | Yes | `test_ac01_camera_dimension_finger_mapping`, `test_ac01_detect_fingertip_on_synthetic_hand` | Yes |
| AC-02 | Yes | `test_ac02_dwell_click_triggers_and_cools_down` | Yes |
| AC-03 | Yes | `test_ac03_keyboard_shuffles_on_click` | Yes |
| AC-04 | Yes | `test_ac04_word_challenge_progress`, `test_ac04_word_completed_not_double_counted` | Yes |
| AC-05 | Yes | `test_ac05_finger_indicator_states`, `test_ac05_window_indicator_embedded_camera_and_hit_test` | Yes |
| AC-06 | Yes | `test_ac06_recommended_gamma_adapts_to_brightness`, `test_ac06_normalize_frame_brightness_moves_mean_toward_target`, `test_ac06_dark_and_noisy_frames_detect_fingertip`, `test_ac06_bright_frame_still_detected`, `test_ac06_auto_brightness_can_be_disabled` | Yes |
| AC-07 | Yes | `test_ac07_parse_challenge_words_normalizes_and_filters`, `test_ac07_load_challenge_words_from_text_file`, `test_ac07_pick_challenge_word_is_random_and_avoids_repeat`, `test_ac07_window_loads_custom_words_from_file`, `test_ac07_default_words_file_is_shipped`, `test_words_file_overrides_challenge_words` | Yes |
