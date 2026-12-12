"""Tkinter fullscreen desktop interface for Finger & Pinch Chaos Keyboard Challenge.

Run from the repository root:

    python -m app.window
"""

from __future__ import annotations

import random
import tkinter as tk
from tkinter import ttk

import cv2
import numpy as np

from .logic import (
    DEFAULT_CHALLENGE_WORDS,
    QWERTY_LETTERS,
    Config,
    check_word_progress,
    describe_finger_indicator,
    hit_test_rect,
    shuffle_keyboard_keys,
)


def frame_to_ppm_bytes(frame: np.ndarray, max_width: int = 382, max_height: int = 286) -> bytes:
    """Convert an OpenCV BGR frame into PPM bytes suitable for ``tk.PhotoImage``."""
    h, w = frame.shape[:2]
    if h <= 0 or w <= 0:
        return b"P6 1 1 255\n\x00\x00\x00"
    scale = min(max_width / w, max_height / h, 1.0)
    target_w = max(1, int(round(w * scale)))
    target_h = max(1, int(round(h * scale)))
    resized = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    header = f"P6 {target_w} {target_h} 255\n".encode("ascii")
    return header + rgb.tobytes()


class ChaosWindow:
    """Fullscreen shuffling keyboard challenge with integrated side camera & pinch-to-click."""

    ROW_SIZES = (10, 9, 7)

    def __init__(
        self,
        root: tk.Tk,
        config: Config | None = None,
        rng: random.Random | None = None,
        fullscreen: bool = True,
    ) -> None:
        self.root = root
        self.config = config or Config()
        self.rng = rng or random.Random()
        self.chaos_enabled = tk.BooleanVar(value=self.config.chaos_enabled)
        self.dwell_enabled = tk.BooleanVar(value=self.config.dwell_click_enabled)
        self.is_fullscreen = fullscreen

        self.word_index = 0
        self.target_word = DEFAULT_CHALLENGE_WORDS[self.word_index]
        self.typed_text = ""
        self.click_count = 0
        self.words_completed = 0
        self.word_awarded = False
        self.key_order: list[str] = list(QWERTY_LETTERS)
        self.letter_buttons: list[tk.Button] = []
        self.interactive_buttons: list[tuple[tk.Button, str]] = []
        self._hovered_btn: tk.Button | None = None
        self._flashing_btns: set[tk.Button] = set()

        self.tracker = None
        self.track_job: str | None = None
        self._camera_photo: tk.PhotoImage | None = None

        self.challenge_var = tk.StringVar()
        self.typed_var = tk.StringVar(value="")
        self.indicator_var = tk.StringVar(value="FINGER CONTROL OFF")
        self.camera_coords_var = tk.StringVar(value="Finger (Camera): --")
        self.pinch_coords_var = tk.StringVar(value="Fingers / Gap:   --")
        self.focus_coords_var = tk.StringVar(value="Screen Target:   --")
        self.mouse_coords_var = tk.StringVar(value="Mouse Position:  --")
        self.status_var = tk.StringVar(
            value="Spread thumb + index finger to aim, pinch together to click! Keys shuffle on every click."
        )
        self.stats_var = tk.StringVar()

        self._build_ui()
        self._apply_fullscreen(self.is_fullscreen)
        self._bind_shortcuts()
        self._refresh_challenge()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _register_button(self, btn: tk.Button, default_bg: str) -> tk.Button:
        self.interactive_buttons.append((btn, default_bg))
        return btn

    def _apply_fullscreen(self, enabled: bool) -> None:
        self.is_fullscreen = enabled
        try:
            withdrawn = self.root.state() == "withdrawn"
        except tk.TclError:
            withdrawn = False
        try:
            self.root.attributes("-fullscreen", enabled)
        except tk.TclError:
            pass
        if not withdrawn:
            if enabled:
                try:
                    self.root.state("zoomed")
                except tk.TclError:
                    pass
            else:
                try:
                    self.root.state("normal")
                except tk.TclError:
                    pass
                self.root.geometry("1280x780")
        if hasattr(self, "fullscreen_btn"):
            self.fullscreen_btn.configure(
                text="Exit Fullscreen (F11)" if enabled else "Fullscreen (F11)"
            )

    def toggle_fullscreen(self) -> None:
        self._apply_fullscreen(not self.is_fullscreen)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.root.bind("<Escape>", lambda _e: self._apply_fullscreen(False))

    def _build_ui(self) -> None:
        self.root.title("Finger & Pinch Chaos Keyboard Challenge")
        self.root.geometry("1280x780")
        self.root.minsize(1024, 680)
        self.root.configure(bg="#12141c")

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        outer = tk.Frame(self.root, bg="#12141c", padx=20, pady=16)
        outer.pack(fill=tk.BOTH, expand=True)

        # Two-column layout: Left = Challenge & Big Keyboard, Right = Integrated Camera & Pinch Telemetry
        left_pane = tk.Frame(outer, bg="#12141c")
        left_pane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 18))

        side_pane = tk.Frame(outer, bg="#181c27", width=410, padx=14, pady=14)
        side_pane.pack(side=tk.RIGHT, fill=tk.Y)
        side_pane.pack_propagate(False)

        # ---- Header ----
        header = tk.Frame(left_pane, bg="#12141c")
        header.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            header,
            text="Finger & Pinch Chaos Keyboard",
            font=("Segoe UI", 22, "bold"),
            fg="#f5f7ff",
            bg="#12141c",
        ).pack(side=tk.LEFT)

        right_header = tk.Frame(header, bg="#12141c")
        right_header.pack(side=tk.RIGHT)

        self.fullscreen_btn = self._register_button(
            tk.Button(
                right_header,
                text="Exit Fullscreen (F11)",
                command=self.toggle_fullscreen,
                font=("Segoe UI", 10, "bold"),
                fg="#f5f7ff",
                bg="#2b3347",
                activebackground="#3b82f6",
                relief=tk.FLAT,
                padx=10,
                pady=4,
                cursor="hand2",
            ),
            "#2b3347",
        )
        self.fullscreen_btn.pack(side=tk.RIGHT, padx=(12, 0))

        tk.Label(
            right_header,
            textvariable=self.stats_var,
            font=("Segoe UI", 12, "bold"),
            fg="#9aa4bf",
            bg="#12141c",
        ).pack(side=tk.RIGHT)

        # ---- Controls ----
        controls = tk.Frame(left_pane, bg="#1b1f2b", padx=14, pady=10)
        controls.pack(fill=tk.X, pady=(0, 10))

        self.toggle_btn = tk.Checkbutton(
            controls,
            text="Shuffle Chaos ON",
            variable=self.chaos_enabled,
            command=self._on_toggle,
            font=("Segoe UI", 11, "bold"),
            fg="#7ef29d",
            bg="#1b1f2b",
            activebackground="#1b1f2b",
            activeforeground="#7ef29d",
            selectcolor="#262c3d",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self.toggle_btn.pack(side=tk.LEFT)

        self.finger_btn = self._register_button(
            tk.Button(
                controls,
                text="Start Finger Control",
                command=self.toggle_finger_tracking,
                font=("Segoe UI", 11, "bold"),
                fg="#12141c",
                bg="#7ef29d",
                activebackground="#63d982",
                relief=tk.FLAT,
                padx=14,
                pady=6,
                cursor="hand2",
            ),
            "#7ef29d",
        )
        self.finger_btn.pack(side=tk.LEFT, padx=(16, 12))

        self.dwell_btn = tk.Checkbutton(
            controls,
            text="Dwell Fallback",
            variable=self.dwell_enabled,
            command=self._on_dwell_toggle,
            font=("Segoe UI", 10, "bold"),
            fg="#9aa4bf",
            bg="#1b1f2b",
            activebackground="#1b1f2b",
            activeforeground="#f5f7ff",
            selectcolor="#262c3d",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self.dwell_btn.pack(side=tk.LEFT, padx=(0, 8))

        next_btn = self._register_button(
            tk.Button(
                controls,
                text="Next Word",
                command=self.next_word,
                font=("Segoe UI", 11, "bold"),
                fg="#f5f7ff",
                bg="#334166",
                activebackground="#435380",
                relief=tk.FLAT,
                padx=14,
                pady=6,
                cursor="hand2",
            ),
            "#334166",
        )
        next_btn.pack(side=tk.RIGHT, padx=(8, 0))

        clear_btn = self._register_button(
            tk.Button(
                controls,
                text="Clear",
                command=self.clear_text,
                font=("Segoe UI", 11, "bold"),
                fg="#f5f7ff",
                bg="#e05353",
                activebackground="#c74242",
                relief=tk.FLAT,
                padx=14,
                pady=6,
                cursor="hand2",
            ),
            "#e05353",
        )
        clear_btn.pack(side=tk.RIGHT)

        # ---- Pinch / Click indicator strip ----
        indicator_bar = tk.Frame(left_pane, bg="#181c27", padx=14, pady=10)
        indicator_bar.pack(fill=tk.X, pady=(0, 10))

        self.indicator_badge = tk.Label(
            indicator_bar,
            textvariable=self.indicator_var,
            font=("Segoe UI", 11, "bold"),
            fg="#9aa4bf",
            bg="#252b3b",
            padx=12,
            pady=5,
            width=32,
            anchor="center",
        )
        self.indicator_badge.pack(side=tk.LEFT, padx=(0, 14))

        self.indicator_canvas = tk.Canvas(
            indicator_bar,
            height=22,
            bg="#252b3b",
            highlightthickness=1,
            highlightbackground="#334166",
        )
        self.indicator_canvas.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.indicator_led_id = self.indicator_canvas.create_oval(6, 4, 20, 18, fill="#64748b", outline="")
        self.indicator_bar_id = self.indicator_canvas.create_rectangle(28, 5, 28, 17, fill="#64748b", outline="")

        # ---- Word Challenge Box ----
        challenge_box = tk.Frame(left_pane, bg="#181c27", padx=16, pady=14)
        challenge_box.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            challenge_box,
            textvariable=self.challenge_var,
            font=("Consolas", 20, "bold"),
            fg="#ffd166",
            bg="#181c27",
            anchor="w",
        ).pack(fill=tk.X)

        tk.Label(
            challenge_box,
            textvariable=self.typed_var,
            font=("Consolas", 22, "bold"),
            fg="#f5f7ff",
            bg="#181c27",
            anchor="w",
        ).pack(fill=tk.X, pady=(6, 0))

        # ---- Big Responsive Fullscreen Keyboard ----
        self.keyboard_frame = tk.Frame(left_pane, bg="#12141c")
        self.keyboard_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        for r in range(4):
            self.keyboard_frame.rowconfigure(r, weight=1, uniform="keyrow")
        self.keyboard_frame.columnconfigure(0, weight=1)

        idx = 0
        for r_idx, count in enumerate(self.ROW_SIZES):
            row_frame = tk.Frame(self.keyboard_frame, bg="#12141c")
            row_frame.grid(row=r_idx, column=0, sticky="nsew", pady=4)
            for col in range(count):
                row_frame.columnconfigure(col, weight=1, uniform=f"r{r_idx}")
            row_frame.rowconfigure(0, weight=1)

            for col in range(count):
                letter = self.key_order[idx]
                btn = self._register_button(
                    tk.Button(
                        row_frame,
                        text=letter,
                        font=("Consolas", 24, "bold"),
                        fg="#f5f7ff",
                        bg="#252b3b",
                        activebackground="#3b82f6",
                        activeforeground="#ffffff",
                        relief=tk.FLAT,
                        cursor="hand2",
                        command=lambda b_idx=idx: self.on_key_click(b_idx),
                    ),
                    "#252b3b",
                )
                btn.grid(row=0, column=col, sticky="nsew", padx=5, pady=3)
                self.letter_buttons.append(btn)
                idx += 1

        action_row = tk.Frame(self.keyboard_frame, bg="#12141c")
        action_row.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        action_row.columnconfigure(0, weight=3, uniform="act")
        action_row.columnconfigure(1, weight=2, uniform="act")
        action_row.rowconfigure(0, weight=1)

        space_btn = self._register_button(
            tk.Button(
                action_row,
                text="SPACE",
                font=("Segoe UI", 16, "bold"),
                fg="#f5f7ff",
                bg="#2b3347",
                activebackground="#3b82f6",
                relief=tk.FLAT,
                cursor="hand2",
                command=self.on_space_click,
            ),
            "#2b3347",
        )
        space_btn.grid(row=0, column=0, sticky="nsew", padx=(5, 6), pady=3)

        backspace_btn = self._register_button(
            tk.Button(
                action_row,
                text="BACKSPACE",
                font=("Segoe UI", 16, "bold"),
                fg="#f5f7ff",
                bg="#4a2c35",
                activebackground="#e05353",
                relief=tk.FLAT,
                cursor="hand2",
                command=self.on_backspace_click,
            ),
            "#4a2c35",
        )
        backspace_btn.grid(row=0, column=1, sticky="nsew", padx=(6, 5), pady=3)

        tk.Label(
            left_pane,
            textvariable=self.status_var,
            font=("Segoe UI", 11, "bold"),
            fg="#7ef29d",
            bg="#12141c",
            anchor="w",
        ).pack(fill=tk.X)

        # ---- Right Side Pane: Integrated Camera + Camera-to-Screen Telemetry ----
        tk.Label(
            side_pane,
            text="Live Camera & Pinch Control",
            font=("Segoe UI", 14, "bold"),
            fg="#f5f7ff",
            bg="#181c27",
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 8))

        camera_box = tk.Frame(side_pane, bg="#0e1118", width=382, height=286)
        camera_box.pack(fill=tk.X, pady=(0, 12))
        camera_box.pack_propagate(False)

        self.camera_label = tk.Label(
            camera_box,
            text="Camera Off\n\nClick 'Start Finger Control'\nShow thumb + index finger inside\nthe box & pinch to click",
            font=("Segoe UI", 11, "bold"),
            fg="#9aa4bf",
            bg="#0e1118",
            justify=tk.CENTER,
        )
        self.camera_label.pack(fill=tk.BOTH, expand=True)

        telemetry_box = tk.Frame(side_pane, bg="#12141c", padx=12, pady=10)
        telemetry_box.pack(fill=tk.X, pady=(0, 12))

        tk.Label(
            telemetry_box,
            textvariable=self.camera_coords_var,
            font=("Consolas", 11, "bold"),
            fg="#ffd166",
            bg="#12141c",
            anchor="w",
        ).pack(fill=tk.X, pady=2)

        tk.Label(
            telemetry_box,
            textvariable=self.pinch_coords_var,
            font=("Consolas", 11, "bold"),
            fg="#f472b6",
            bg="#12141c",
            anchor="w",
        ).pack(fill=tk.X, pady=2)

        tk.Label(
            telemetry_box,
            textvariable=self.focus_coords_var,
            font=("Consolas", 11, "bold"),
            fg="#7ef29d",
            bg="#12141c",
            anchor="w",
        ).pack(fill=tk.X, pady=2)

        tk.Label(
            telemetry_box,
            textvariable=self.mouse_coords_var,
            font=("Consolas", 11, "bold"),
            fg="#60a5fa",
            bg="#12141c",
            anchor="w",
        ).pack(fill=tk.X, pady=2)

        tk.Label(
            side_pane,
            text="Screen Focus Map",
            font=("Segoe UI", 11, "bold"),
            fg="#9aa4bf",
            bg="#181c27",
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 6))

        self.radar_canvas = tk.Canvas(
            side_pane,
            width=380,
            height=196,
            bg="#0e1118",
            highlightthickness=1,
            highlightbackground="#334166",
        )
        self.radar_canvas.pack(fill=tk.X)
        self.radar_dot_id = self.radar_canvas.create_oval(-10, -10, -2, -2, fill="#7ef29d", outline="#ffffff", width=2)

        tk.Label(
            side_pane,
            text="Aim with spread thumb + index, pinch together to click • F11 / Esc = Fullscreen",
            font=("Segoe UI", 9),
            fg="#9aa4bf",
            bg="#181c27",
            anchor="w",
            wraplength=376,
            justify=tk.LEFT,
        ).pack(fill=tk.X, side=tk.BOTTOM)

    def _on_toggle(self) -> None:
        if self.chaos_enabled.get():
            self.toggle_btn.configure(text="Shuffle Chaos ON", fg="#7ef29d", activeforeground="#7ef29d")
            self.status_var.set("Shuffle Chaos ON — every key click scrambles the keyboard!")
        else:
            self.toggle_btn.configure(text="Shuffle Chaos OFF", fg="#9aa4bf", activeforeground="#9aa4bf")
            self.key_order = list(QWERTY_LETTERS)
            self._sync_key_labels()
            self.status_var.set("Shuffle Chaos OFF — standard QWERTY layout")

    def _on_dwell_toggle(self) -> None:
        self.config.dwell_click_enabled = bool(self.dwell_enabled.get())
        if self.tracker is not None:
            self.tracker.config.dwell_click_enabled = self.config.dwell_click_enabled

    def _sync_key_labels(self) -> None:
        for btn, letter in zip(self.letter_buttons, self.key_order):
            btn.configure(text=letter)

    def _shuffle_keys_if_enabled(self) -> None:
        if self.chaos_enabled.get():
            self.key_order = shuffle_keyboard_keys(self.key_order, rng=self.rng)
            self._sync_key_labels()

    def _refresh_challenge(self) -> None:
        progress = check_word_progress(self.typed_text, self.target_word)
        self.challenge_var.set(
            f"TARGET WORD: {progress['target']}   ({progress['matched_prefix']}/{len(self.target_word)} matched)"
        )
        self.typed_var.set(f"TYPED: {self.typed_text or '_'}")
        self.stats_var.set(f"Clicks: {self.click_count} | Words Won: {self.words_completed}")

        if progress["completed"] and not self.word_awarded:
            self.words_completed += 1
            self.word_awarded = True
            self.status_var.set(f"WORD COMPLETE: {self.target_word}! Click 'Next Word' or keep playing!")
            self.stats_var.set(f"Clicks: {self.click_count} | Words Won: {self.words_completed}")

    def update_finger_indicator_ui(
        self,
        indicator: dict[str, object],
        flash_active: bool = False,
    ) -> None:
        """Update the in-window pinch/dwell click progress meter and status badge."""
        state = str(indicator["state"])
        progress = float(indicator["progress"])
        label = str(indicator["label"])

        if flash_active or state == "CLICKED":
            badge_bg, badge_fg, bar_fill = "#ffd166", "#12141c", "#ffd166"
            self.indicator_var.set("PINCH CLICK!")
            progress = 1.0
        elif state in ("PINCHING", "HOLDING"):
            badge_bg, badge_fg, bar_fill = "#f59e0b", "#12141c", "#f59e0b"
            self.indicator_var.set(label)
        elif state == "RELEASE":
            badge_bg, badge_fg, bar_fill = "#c084fc", "#12141c", "#c084fc"
            self.indicator_var.set(label)
        elif state == "COOLDOWN":
            badge_bg, badge_fg, bar_fill = "#4f46e5", "#f5f7ff", "#6366f1"
            self.indicator_var.set(label)
        elif state == "ARMED":
            badge_bg, badge_fg, bar_fill = "#22c55e", "#12141c", "#22c55e"
            self.indicator_var.set(label)
        elif state == "TRACKING":
            badge_bg, badge_fg, bar_fill = "#38bdf8", "#12141c", "#38bdf8"
            self.indicator_var.set(label)
        else:
            badge_bg, badge_fg, bar_fill = "#252b3b", "#9aa4bf", "#3b82f6"
            self.indicator_var.set(label)

        self.indicator_badge.configure(bg=badge_bg, fg=badge_fg)
        canvas_w = max(self.indicator_canvas.winfo_width(), 240)
        bar_start = 28
        bar_end = max(bar_start, canvas_w - 8)
        fill_x = bar_start + int(round((bar_end - bar_start) * min(max(progress, 0.0), 1.0)))
        self.indicator_canvas.itemconfigure(self.indicator_led_id, fill=bar_fill)
        self.indicator_canvas.coords(self.indicator_bar_id, bar_start, 5, fill_x, 17)
        self.indicator_canvas.itemconfigure(self.indicator_bar_id, fill=bar_fill)

    def update_camera_preview(self, frame: np.ndarray) -> None:
        """Render an OpenCV BGR frame inside the embedded side-panel camera label."""
        ppm_bytes = frame_to_ppm_bytes(frame, max_width=382, max_height=286)
        self._camera_photo = tk.PhotoImage(data=ppm_bytes, format="PPM")
        self.camera_label.configure(image=self._camera_photo, text="")

    def update_focus_telemetry(
        self,
        finger_px: tuple[int, int] | None,
        frame_size: tuple[int, int] | None,
        focus_pos: tuple[int, int] | None,
        mouse_pos: tuple[int, int] | None,
        screen_w: int,
        screen_h: int,
        finger_count: int = 0,
        pinch_ratio: float | None = None,
    ) -> None:
        """Update camera fingertip coordinates, pinch gap, mapped screen focus, and radar dot."""
        if finger_px is not None and frame_size is not None:
            self.camera_coords_var.set(
                f"Finger (Camera): {finger_px} / {frame_size[0]}x{frame_size[1]}"
            )
            gap_str = f"{pinch_ratio:.2f}" if pinch_ratio is not None else "--"
            self.pinch_coords_var.set(f"Fingers / Gap:   {finger_count} | {gap_str}")
        else:
            self.camera_coords_var.set("Finger (Camera): --")
            self.pinch_coords_var.set("Fingers / Gap:   --")

        self.focus_coords_var.set(
            f"Screen Target:   {focus_pos}" if focus_pos is not None else "Screen Target:   --"
        )
        self.mouse_coords_var.set(
            f"Mouse Position:  {mouse_pos}" if mouse_pos is not None else "Mouse Position:  --"
        )
        if focus_pos is not None and screen_w > 0 and screen_h > 0:
            rw = max(self.radar_canvas.winfo_width(), 380)
            rh = max(self.radar_canvas.winfo_height(), 196)
            dx = int(round((focus_pos[0] / max(screen_w - 1, 1)) * (rw - 16))) + 8
            dy = int(round((focus_pos[1] / max(screen_h - 1, 1)) * (rh - 16))) + 8
            self.radar_canvas.coords(self.radar_dot_id, dx - 6, dy - 6, dx + 6, dy + 6)

    def _reset_indicator_ui(self) -> None:
        self.indicator_var.set("FINGER CONTROL OFF")
        self.indicator_badge.configure(bg="#252b3b", fg="#9aa4bf")
        self.indicator_canvas.itemconfigure(self.indicator_led_id, fill="#64748b")
        self.indicator_canvas.coords(self.indicator_bar_id, 28, 5, 28, 17)
        self._camera_photo = None
        self.camera_label.configure(
            image="",
            text="Camera Off\n\nClick 'Start Finger Control'\nShow thumb + index finger inside\nthe box & pinch to click",
        )
        self.camera_coords_var.set("Finger (Camera): --")
        self.pinch_coords_var.set("Fingers / Gap:   --")
        self.focus_coords_var.set("Screen Target:   --")
        self.mouse_coords_var.set("Mouse Position:  --")
        self.radar_canvas.coords(self.radar_dot_id, -10, -10, -2, -2)

    def _default_bg_for(self, target_btn: tk.Button) -> str:
        if target_btn is self.finger_btn:
            return "#ffd166" if self.tracker is not None else "#7ef29d"
        for btn, default_bg in self.interactive_buttons:
            if btn is target_btn:
                return default_bg
        return "#252b3b"

    def _find_hovered_button(self, screen_pos: tuple[int, int] | None) -> tk.Button | None:
        if screen_pos is None:
            return None
        self.root.update_idletasks()
        indexed_buttons = [
            (btn, (btn.winfo_rootx(), btn.winfo_rooty(), btn.winfo_width(), btn.winfo_height()))
            for btn, _ in self.interactive_buttons
            if btn.winfo_width() > 1 and btn.winfo_height() > 1
        ]
        if not indexed_buttons:
            return None
        hit_idx = hit_test_rect(screen_pos[0], screen_pos[1], [rect for _, rect in indexed_buttons])
        return indexed_buttons[hit_idx][0] if hit_idx is not None else None

    def _update_hover_highlight(
        self,
        hovered_btn: tk.Button | None,
        indicator_state: str,
    ) -> None:
        if self._hovered_btn is not None and self._hovered_btn is not hovered_btn:
            if self._hovered_btn not in self._flashing_btns:
                self._hovered_btn.configure(bg=self._default_bg_for(self._hovered_btn))
        self._hovered_btn = hovered_btn
        if hovered_btn is not None and hovered_btn not in self._flashing_btns:
            if indicator_state in ("PINCHING", "HOLDING"):
                hover_bg = "#f59e0b"
            elif indicator_state == "ARMED":
                hover_bg = "#22c55e"
            else:
                hover_bg = "#3b82f6"
            hovered_btn.configure(bg=hover_bg)

    def _flash_button(self, btn: tk.Button) -> None:
        self._flashing_btns.add(btn)
        btn.configure(bg="#ffd166")

        def _restore() -> None:
            self._flashing_btns.discard(btn)
            if btn.winfo_exists():
                btn.configure(bg=self._default_bg_for(btn))

        self.root.after(220, _restore)

    def _trigger_button_at_pos(self, screen_pos: tuple[int, int] | None) -> bool:
        """Invoke and flash the UI button under ``screen_pos`` when a pinch/dwell click fires."""
        btn = self._find_hovered_button(screen_pos)
        if btn is None:
            return False
        self._flash_button(btn)
        btn.invoke()
        return True

    def on_key_click(self, button_index: int) -> None:
        """Append the clicked key's letter, shuffle the keyboard, and check word progress."""
        letter = self.key_order[button_index]
        self.typed_text += letter
        self.click_count += 1
        self.status_var.set(f"Clicked '{letter}' -> keyboard shuffled!")
        self._shuffle_keys_if_enabled()
        self._refresh_challenge()

    def on_space_click(self) -> None:
        self.typed_text += " "
        self.click_count += 1
        self._shuffle_keys_if_enabled()
        self._refresh_challenge()

    def on_backspace_click(self) -> None:
        self.typed_text = self.typed_text[:-1]
        self.click_count += 1
        self._shuffle_keys_if_enabled()
        self._refresh_challenge()

    def next_word(self) -> None:
        self.word_index = (self.word_index + 1) % len(DEFAULT_CHALLENGE_WORDS)
        self.target_word = DEFAULT_CHALLENGE_WORDS[self.word_index]
        self.typed_text = ""
        self.word_awarded = False
        self.status_var.set(f"New challenge word: {self.target_word}")
        self._refresh_challenge()

    def clear_text(self) -> None:
        """Clear typed text and reset click counter."""
        self.typed_text = ""
        self.click_count = 0
        self.word_awarded = False
        self.status_var.set("Cleared! Spread thumb + index to aim, then pinch to click.")
        self._refresh_challenge()

    def toggle_finger_tracking(self) -> None:
        if self.tracker is None:
            from .finger_mouse import FingerMouseTracker

            try:
                self.tracker = FingerMouseTracker(config=self.config)
            except RuntimeError as exc:
                self.status_var.set(f"Camera error: {exc}")
                self.tracker = None
                return
            self.finger_btn.configure(text="Stop Finger Control", bg="#ffd166")
            self.status_var.set("Finger control active! Spread thumb+index to aim and pinch to click.")
            self.update_finger_indicator_ui(
                describe_finger_indicator(False, config=self.config)
            )
            self._poll_finger_tracker()
        else:
            self._stop_finger_tracking()

    def _poll_finger_tracker(self) -> None:
        if self.tracker is None:
            return
        result = self.tracker.step(
            move_cursor=True,
            click_on_gesture=False,
            target_rect=None,
        )
        if not result.get("ok"):
            self._stop_finger_tracking()
            return

        self.update_camera_preview(result["frame"])
        indicator = result["finger_indicator"]
        self.update_finger_indicator_ui(
            indicator,
            flash_active=bool(result.get("click_flash_active")),
        )

        focus_pos = result.get("focus_pos")
        mouse_pos = result.get("mouse_pos")
        self.update_focus_telemetry(
            result.get("finger_px"),
            result.get("frame_size"),
            focus_pos,
            mouse_pos,
            self.tracker.screen_w,
            self.tracker.screen_h,
            finger_count=int(result.get("finger_count", 0)),
            pinch_ratio=result.get("pinch_ratio"),
        )

        hovered_btn = self._find_hovered_button(focus_pos if result.get("finger_detected") else None)
        self._update_hover_highlight(hovered_btn, str(indicator["state"]))

        if result.get("finger_clicked"):
            click_pos = result.get("click_pos") or focus_pos
            hit = self._trigger_button_at_pos(click_pos)
            if self.tracker is None:
                return
            if not hit:
                self.status_var.set(f"Pinch click at {click_pos} (aim over a button to type)")

        self.track_job = self.root.after(25, self._poll_finger_tracker)

    def _stop_finger_tracking(self) -> None:
        if self.track_job is not None:
            self.root.after_cancel(self.track_job)
            self.track_job = None
        if self.tracker is not None:
            self.tracker.close()
            self.tracker = None
        self._update_hover_highlight(None, "MISSING")
        self._reset_indicator_ui()
        self.finger_btn.configure(text="Start Finger Control", bg="#7ef29d")
        self.status_var.set("Finger control stopped.")

    def _on_close(self) -> None:
        self._stop_finger_tracking()
        self.root.destroy()


def launch_window(config: Config | None = None) -> None:
    """Create and run the fullscreen Finger & Pinch Chaos Keyboard Challenge window."""
    root = tk.Tk()
    ChaosWindow(root, config=config, fullscreen=True)
    root.mainloop()


if __name__ == "__main__":
    launch_window()
