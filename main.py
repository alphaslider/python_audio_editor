#!/usr/bin/env python3
"""
Master Gunmetal & Amber Multi-Tab Audio Editor
- Pure-Python Brushed Gunmetal Chassis + Tactile Rubber Pads
- Frosted-Glass Top Menu Bar & Translucent Dropdowns
- Live Microphone Recording + Real-Time Waveform Painting
- VST-Style FX Plugin Host (./plugins/*.py)

Dependencies: tkinter, numpy, pygame, pydub, sounddevice
"""

import os
os.environ.setdefault("PULSE_LATENCY_MSEC", "80")

import math
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
import pygame
from pydub import AudioSegment

from audio_doc import AudioDoc
from config import (
    ACCENT, AMBER_GLOW, BG, BG2, BG3, BTN_W, CANVAS_BG, CURSOR, DECK_H,
    FG, GRID, HANDLE_COLOR, MIXER_RATE, MUTED, PLAYHEAD, PLUGINS_DIR,
    SEL_FILL, TRACKER, VU_MIN_DB, WAVE_FILL, WAVE_OUTLINE,
    amp_to_db, db_to_amp, float_to_segment,
)
from fx_host import FXDialog, scan_plugins_dir
from recorder import AudioRecorder
from ui_widgets import (
    DbAxis, FrostedMenuBar, RubberButton, VUMeter,
    apply_theme, draw_brushed_gunmetal,
)


class AudioEditor:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Audio Editor — Gunmetal MK-II")
        self.root.configure(bg=BG)
        self.root.geometry("1280x760")

        self.is_fullscreen = True
        self.root.attributes("-fullscreen", True)

        self.docs: list[AudioDoc] = []
        self.active_idx: int = -1
        self.clipboard: AudioSegment | None = None
        self.plugins: list = []

        self.drag_mode = None
        self.drag_mouse_x = 0.0
        self.hover_edge = None
        self.knob_center = None
        self.knob_start_y = 0
        self.knob_start_gain = 1.0
        self.pan_start_px = 0
        self.pan_view_start = 0.0
        self.pan_view_end = 0.0
        self.hover_x = None
        self.jog_dir = 0

        self.is_playing = False
        self.playing_selection_only = False
        self.play_start_sec = 0.0
        self.play_end_sec = 0.0
        self.play_wall_start = 0.0
        self.play_pos_sec = 0.0
        self.play_sound = None
        self.loop_var = tk.BooleanVar(value=True)

        self.recorder = AudioRecorder(sample_rate=MIXER_RATE, channels=1)
        self._rec_buf: list[np.ndarray] = []

        self.vu_db = VU_MIN_DB
        self.vu_peak_db = VU_MIN_DB
        self.vu_peak_hold = 0.0

        self.sel_id = None
        self.cursor_id = None
        self.playhead_id = None
        self.tracker_id = None
        self.tracker_txt_id = None
        self.handle_start_id = None
        self.handle_end_id = None
        self.cluster_bounds: list[tuple[int, int]] = []

        pygame.mixer.pre_init(frequency=MIXER_RATE, size=-16, channels=2, buffer=4096)
        pygame.mixer.init()
        self.channel = pygame.mixer.Channel(0)

        apply_theme()
        self._build()
        self._bind()
        self.scan_plugins()
        self._tick()

    @property
    def doc(self) -> AudioDoc | None:
        if 0 <= self.active_idx < len(self.docs):
            return self.docs[self.active_idx]
        return None

    # ---------- Plugin Scanner ----------
    def scan_plugins(self):
        self.plugins = scan_plugins_dir(PLUGINS_DIR)
        self.status.set(f"Loaded {len(self.plugins)} FX plugin(s) from ./plugins")

    def _build_fx_menu_items(self) -> list:
        items = []
        for mod in self.plugins:
            label = getattr(mod, "NAME", os.path.basename(mod.__file__)[:-3])
            items.append({"label": label, "command": lambda m=mod: self.open_fx(m)})
        if not items:
            items.append({"label": "(No plugins in ./plugins)", "disabled": True})
        items.append("---")
        items.append({"label": "Rescan Plugins Folder", "command": self.scan_plugins})
        return items

    def open_fx(self, plugin_mod):
        if not self.doc:
            self.status.set("Open an audio file first to use FX")
            return
        self.stop()
        FXDialog(self, plugin_mod)

    def _popup_fx_menu(self, widget):
        x = widget.winfo_rootx()
        y = widget.winfo_rooty() + widget.winfo_height() + 2
        self.menubar.open_menu_by_name("FX", x=x, y=y)

    # ---------- UI Build ----------
    def _build(self):
        # Frosted-Glass Top Menu Bar
        self.menubar = FrostedMenuBar(self.root, height=32)
        self.menubar.pack(fill=tk.X)

        self.menubar.add_menu("File", [
            {"label": "Open...", "accel": "Ctrl+O", "command": self.open_files},
            {"label": "Record New Tab", "accel": "R", "command": self.toggle_record},
            {"label": "Save", "accel": "Ctrl+S", "command": self.save},
            {"label": "Save As...", "accel": "Ctrl+Shift+S", "command": self.save_as},
            {"label": "Close Tab", "accel": "Ctrl+W", "command": self.close_current_tab},
            "---",
            {"label": "Exit", "accel": "Ctrl+Q", "command": self.on_exit},
        ])

        self.menubar.add_menu("Edit", [
            {"label": "Undo", "accel": "Ctrl+Z", "command": self.undo},
            {"label": "Redo", "accel": "Ctrl+Y", "command": self.redo},
            "---",
            {"label": "Copy", "accel": "Ctrl+C", "command": self.copy_sel},
            {"label": "Cut", "accel": "Ctrl+X", "command": self.cut_sel},
            {"label": "Paste at Cursor", "accel": "Ctrl+V", "command": self.paste_at_cursor},
            {"label": "Paste as New Tab", "accel": "Ctrl+Shift+V", "command": self.paste_as_new_tab},
            {"label": "Delete Selection", "accel": "Del", "command": self.delete_sel},
            {"label": "Crop to Selection", "accel": "Ctrl+K", "command": self.crop},
            "---",
            {"label": "Select All", "accel": "Ctrl+A", "command": self.select_all},
            {"label": "Clear Selection", "command": self.clear_sel},
        ])

        self.menubar.add_menu("FX", self._build_fx_menu_items)

        self.menubar.add_menu("View", [
            {"label": "Zoom In", "accel": "+", "command": self.zoom_in},
            {"label": "Zoom Out", "accel": "-", "command": self.zoom_out},
            {"label": "Fit to Window", "accel": "0", "command": self.fit},
            "---",
            {"label": "Toggle Fullscreen", "accel": "F11", "command": self.toggle_fullscreen},
        ])

        # Brushed Gunmetal Hardware Deck
        self.deck = tk.Canvas(self.root, height=DECK_H, bg=BG2, highlightthickness=0)
        self.deck.pack(fill=tk.X)

        def _add_pad(x, key, cmd=None, on_press=None, on_release=None, glow=ACCENT):
            btn = RubberButton(
                self.deck, key, command=cmd, on_press=on_press, on_release=on_release, glow_color=glow
            )
            self.deck.create_window(x, DECK_H // 2, window=btn, anchor="w")
            return btn

        def _toggle_loop():
            self.loop_var.set(not self.loop_var.get())
            self.btn_loop.set_lit(self.loop_var.get())

        # Transport cluster
        x = 26
        c1_start = x - 6
        self.btn_start = _add_pad(x, "start", cmd=self.goto_start, glow=ACCENT); x += BTN_W + 6
        self.btn_jog_l = _add_pad(x, "jog_l", on_press=lambda: self._set_jog(-1), on_release=lambda: self._set_jog(0), glow=ACCENT); x += BTN_W + 6
        self.btn_play  = _add_pad(x, "play",  cmd=self.toggle_play, glow=AMBER_GLOW); x += BTN_W + 6
        self.btn_stop  = _add_pad(x, "stop",  cmd=self.stop, glow=PLAYHEAD); x += BTN_W + 6
        self.btn_rec   = _add_pad(x, "rec",   cmd=self.toggle_record, glow=PLAYHEAD); x += BTN_W + 6
        self.btn_jog_r = _add_pad(x, "jog_r", on_press=lambda: self._set_jog(1), on_release=lambda: self._set_jog(0), glow=ACCENT); x += BTN_W
        c1_end = x + 6

        # Loop & FX cluster
        x += 22
        c2_start = x - 6
        self.btn_loop = _add_pad(x, "loop", cmd=_toggle_loop, glow=ACCENT); x += BTN_W + 6
        self.btn_loop.set_lit(self.loop_var.get())
        self.btn_fx = _add_pad(x, "fx", glow=ACCENT)
        self.btn_fx.command = lambda b=self.btn_fx: self._popup_fx_menu(b)
        x += BTN_W
        c2_end = x + 6

        # Zoom cluster
        x += 22
        c3_start = x - 6
        self.btn_zin  = _add_pad(x, "zoom_in",  cmd=self.zoom_in,  glow=ACCENT); x += BTN_W + 6
        self.btn_zout = _add_pad(x, "zoom_out", cmd=self.zoom_out, glow=ACCENT); x += BTN_W + 6
        self.btn_fit  = _add_pad(x, "fit",      cmd=self.fit,      glow=ACCENT); x += BTN_W
        c3_end = x + 6

        self.cluster_bounds = [(c1_start, c1_end), (c2_start, c2_end), (c3_start, c3_end)]

        # Right-anchored recessed amber LED clipboard readout
        self.clip_var = tk.StringVar(value="CLIPBOARD: EMPTY")
        clip_lbl = tk.Label(
            self.deck, textvariable=self.clip_var, bg="#0c0e12", fg=ACCENT,
            padx=12, pady=6, font=("TkDefaultFont", 8, "bold"),
            highlightbackground="#3c4552", highlightthickness=1,
        )
        self.clip_win_id = self.deck.create_window(1254, DECK_H // 2, window=clip_lbl, anchor="e")
        self.deck.bind("<Configure>", self._on_deck_resize)

        # Tab Strip
        self.tab_bar = tk.Frame(self.root, bg=BG, height=34)
        self.tab_bar.pack(fill=tk.X, padx=8, pady=(6, 0))

        # Main Area: Left dBFS Axis + Center Waveform + Right dBFS VU Meter
        main_frame = tk.Frame(self.root, bg=BG)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        self.db_axis = DbAxis(main_frame)
        self.db_axis.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 4))

        self.canvas = tk.Canvas(main_frame, bg=CANVAS_BG, highlightthickness=1, highlightbackground="#363e4a")
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.vu_meter = VUMeter(main_frame)
        self.vu_meter.pack(side=tk.RIGHT, fill=tk.Y, padx=(6, 0))

        # Horizontal Scrollbar
        self.hscroll = ttk.Scrollbar(self.root, orient="horizontal", command=self.on_scroll)
        self.hscroll.pack(fill=tk.X, padx=8, pady=(0, 6))

        # Status Bar
        status_frame = ttk.Frame(self.root, style="Bar.TFrame")
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        self.status = tk.StringVar(value="Ready")
        ttk.Label(status_frame, textvariable=self.status, padding=(10, 5)).pack(side=tk.LEFT)
        self.time_var = tk.StringVar(value="00:00.000")
        ttk.Label(status_frame, textvariable=self.time_var, foreground=ACCENT, padding=(10, 5), font=("TkDefaultFont", 9, "bold")).pack(side=tk.RIGHT)

        self._rebuild_tabs()

    def _on_deck_resize(self, event):
        """Paint brushed gunmetal faceplate, recessed cluster bays, and anchor right readout."""
        w, h = max(10, event.width), max(10, event.height)
        draw_brushed_gunmetal(self.deck, w, h, tag="deck_bg")

        # Recessed machined bays around each rubber button cluster
        for x0, x1 in self.cluster_bounds:
            self.deck.create_rectangle(x0, 8, x1, h - 8, fill="#12151a", outline="#0b0d10", width=1, tags="deck_bg")
            self.deck.create_line(x0, h - 8, x1, h - 8, fill="#3f4754", tags="deck_bg")
            self.deck.create_line(x1, 8, x1, h - 8, fill="#373f4b", tags="deck_bg")

        self.deck.tag_lower("deck_bg")
        self.deck.coords(self.clip_win_id, w - 24, h // 2)

    def _bind(self):
        self.root.protocol("WM_DELETE_WINDOW", self.on_exit)

        self.root.bind("<F11>", lambda e: self.toggle_fullscreen())
        self.root.bind("<Escape>", lambda e: self.exit_fullscreen())
        self.root.bind("<space>", lambda e: self.toggle_play())
        self.root.bind("<Home>", lambda e: self.goto_start())
        self.root.bind("r", lambda e: self.toggle_record())

        self.root.bind("<Control-o>", lambda e: self.open_files())
        self.root.bind("<Control-s>", lambda e: self.save())
        self.root.bind("<Control-S>", lambda e: self.save_as())
        self.root.bind("<Control-w>", lambda e: self.close_current_tab())
        self.root.bind("<Control-q>", lambda e: self.on_exit())

        self.root.bind("<Control-z>", lambda e: self.undo())
        self.root.bind("<Control-y>", lambda e: self.redo())
        self.root.bind("<Control-c>", lambda e: self.copy_sel())
        self.root.bind("<Control-x>", lambda e: self.cut_sel())
        self.root.bind("<Control-v>", lambda e: self.paste_at_cursor())
        self.root.bind("<Control-V>", lambda e: self.paste_as_new_tab())
        self.root.bind("<Control-k>", lambda e: self.crop())
        self.root.bind("<Control-a>", lambda e: self.select_all())
        self.root.bind("<Delete>", lambda e: self.delete_sel())

        self.root.bind("<Control-Tab>", self._next_tab)
        self.root.bind("<Control-ISO_Left_Tab>", self._prev_tab)
        self.root.bind("<Control-Shift-Tab>", self._prev_tab)
        for i in range(1, 10):
            self.root.bind(f"<Control-Key-{i}>", lambda e, idx=i - 1: self.switch_tab(idx))

        self.root.bind("<plus>", lambda e: self.zoom_in())
        self.root.bind("<equal>", lambda e: self.zoom_in())
        self.root.bind("<KP_Add>", lambda e: self.zoom_in())
        self.root.bind("<minus>", lambda e: self.zoom_out())
        self.root.bind("<KP_Subtract>", lambda e: self.zoom_out())
        self.root.bind("<Key-0>", lambda e: self.fit())

        self.canvas.bind("<Configure>", lambda e: (self.draw(), self.db_axis.redraw()))

        self.canvas.bind("<ButtonPress-1>", self.on_left_press)
        self.canvas.bind("<B1-Motion>", self.on_left_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_left_release)
        self.canvas.bind("<Double-Button-1>", self.on_double_click)

        self.canvas.bind("<ButtonPress-2>", self.on_pan_press)
        self.canvas.bind("<B2-Motion>", self.on_pan_drag)
        self.canvas.bind("<ButtonRelease-2>", self.on_pan_release)
        self.canvas.bind("<ButtonPress-3>", self.on_pan_press)
        self.canvas.bind("<B3-Motion>", self.on_pan_drag)
        self.canvas.bind("<ButtonRelease-3>", self.on_pan_release)

        self.canvas.bind("<Motion>", self.on_mouse_move)
        self.canvas.bind("<Leave>", self.on_mouse_leave)

        self.root.bind_all("<Button-4>", lambda e: self._dispatch_wheel(e, 1, bool(e.state & 0x0001)))
        self.root.bind_all("<Button-5>", lambda e: self._dispatch_wheel(e, -1, bool(e.state & 0x0001)))
        self.root.bind_all("<MouseWheel>", lambda e: self._dispatch_wheel(e, 1 if e.delta > 0 else -1, bool(e.state & 0x0001)))

    # ---------- Live Microphone Recording ----------
    def toggle_record(self):
        if self.recorder.is_recording:
            self.stop_record()
        else:
            self.start_record()

    def start_record(self):
        self.stop()
        try:
            self.recorder.start()
        except Exception as e:
            messagebox.showerror("Microphone Error", f"Could not start recording:\n{e}")
            return

        blank = AudioSegment.silent(duration=10, frame_rate=MIXER_RATE).set_channels(1)
        idx = len(self.docs) + 1
        rec_doc = AudioDoc(blank, filepath=None, name=f"Rec_{idx}.wav")
        rec_doc.dirty = True
        rec_doc.samples = np.zeros(0, dtype=np.float32)
        rec_doc.sample_rate = MIXER_RATE
        rec_doc.view_start = 0.0
        rec_doc.view_end = 5.0

        self._rec_buf = []
        self.docs.append(rec_doc)
        self.active_idx = len(self.docs) - 1
        self.btn_rec.set_lit(True)
        self._rebuild_tabs()
        self.draw()
        self.status.set("Recording... (press Rec, Stop, or R to finish)")

    def stop_record(self):
        if not self.recorder.is_recording:
            return
        self.recorder.stop()
        self.btn_rec.set_lit(False)

        tail = self.recorder.drain_new_mono()
        if tail is not None and len(tail) > 0:
            self._rec_buf.append(tail)

        d = self.doc
        if d and self._rec_buf:
            full_mono = np.concatenate(self._rec_buf)
            seg = float_to_segment(full_mono.reshape(-1, 1), MIXER_RATE, channels=1)
            d.audio = seg
            d._prepare()
            d.history = [seg]
            d.history_index = 0
            d.view_start = 0.0
            d.view_end = max(d.duration, 0.1)
            d.cursor = 0.0
            self._rec_buf.clear()
            self._rebuild_tabs()
            self.draw()
            self.status.set(f"Recorded {d.duration:.2f}s into {d.name}")

    # ---------- Transport Controls ----------
    def goto_start(self):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        target = 0.0
        if d.has_selection():
            sel_s = min(d.sel_start, d.sel_end)
            if abs(d.cursor - sel_s) > 0.02:
                target = sel_s
        d.cursor = target
        vl = d.view_end - d.view_start
        if target < d.view_start or target > d.view_end:
            d.view_start = max(0.0, target - vl * 0.1)
            d.view_end = d.view_start + vl
            d.clamp_view()
        self.time_var.set(self._fmt_time(target))
        self.draw()
        if self.is_playing:
            self.play()

    def _set_jog(self, direction: int):
        self.jog_dir = direction
        if direction != 0:
            self._jog_step(direction)

    def _jog_step(self, direction: int):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        vl = d.view_end - d.view_start
        step = max(0.01, vl * 0.025) * direction
        d.cursor = max(0.0, min(d.duration, d.cursor + step))
        if d.cursor < d.view_start:
            d.view_start = d.cursor
            d.view_end = d.view_start + vl
        elif d.cursor > d.view_end:
            d.view_end = d.cursor
            d.view_start = d.view_end - vl
        d.clamp_view()
        self.time_var.set(self._fmt_time(d.cursor))
        self.draw()

    # ---------- Coordinate Helpers ----------
    def _t_to_x(self, t: float) -> float:
        d = self.doc
        w = max(1, self.canvas.winfo_width())
        vl = max(1e-6, d.view_end - d.view_start)
        return ((t - d.view_start) / vl) * w

    def _x_to_t(self, x: float) -> float:
        d = self.doc
        w = max(1, self.canvas.winfo_width())
        vl = d.view_end - d.view_start
        t = d.view_start + (x / w) * vl
        return max(0.0, min(t, d.duration))

    # ---------- Fullscreen ----------
    def toggle_fullscreen(self):
        self.is_fullscreen = not self.is_fullscreen
        self.root.attributes("-fullscreen", self.is_fullscreen)

    def exit_fullscreen(self):
        if self.menubar.popup is not None:
            self.menubar.close_popup()
            return
        if self.is_fullscreen:
            self.is_fullscreen = False
            self.root.attributes("-fullscreen", False)

    # ---------- Tabs ----------
    def _rebuild_tabs(self):
        for w in self.tab_bar.winfo_children():
            w.destroy()

        if not self.docs:
            tk.Label(
                self.tab_bar,
                text="No files open — press Ctrl+O to open audio, or press R / Rec to record",
                bg=BG, fg=MUTED, padx=8, pady=4,
            ).pack(side=tk.LEFT)
            return

        for idx, d in enumerate(self.docs):
            active = idx == self.active_idx
            bg_col = BG3 if active else BG2
            fg_col = ACCENT if active else FG
            star = "*" if d.dirty else ""
            dur = (len(d.samples) / float(d.sample_rate)) if (active and self.recorder.is_recording) else d.duration
            label_text = f" {idx + 1}: {d.name}{star} ({dur:.1f}s) "

            tab = tk.Frame(self.tab_bar, bg=bg_col, highlightbackground=ACCENT if active else "#363e4a", highlightthickness=1)
            tab.pack(side=tk.LEFT, padx=(0, 4), pady=2)

            tk.Button(
                tab, text=label_text, bg=bg_col, fg=fg_col,
                activebackground=BG3, activeforeground=AMBER_GLOW,
                bd=0, padx=6, pady=3, command=lambda i=idx: self.switch_tab(i),
            ).pack(side=tk.LEFT)

            tk.Button(
                tab, text="×", bg=bg_col, fg=MUTED,
                activebackground="#442228", activeforeground=PLAYHEAD,
                bd=0, padx=5, pady=3, command=lambda i=idx: self.close_tab(i),
            ).pack(side=tk.LEFT)

    def switch_tab(self, idx: int):
        if 0 <= idx < len(self.docs):
            self.stop_record()
            if self.doc:
                self.doc.commit_sel_gain()
            self.stop()
            self.active_idx = idx
            self._rebuild_tabs()
            self.draw()
            d = self.doc
            self.status.set(f"{d.name}  |  {d.duration:.2f}s  |  {d.sample_rate} Hz  |  {d.audio.channels}ch")

    def _next_tab(self, event=None):
        if len(self.docs) > 1:
            self.switch_tab((self.active_idx + 1) % len(self.docs))
        return "break"

    def _prev_tab(self, event=None):
        if len(self.docs) > 1:
            self.switch_tab((self.active_idx - 1) % len(self.docs))
        return "break"

    def close_current_tab(self):
        if self.active_idx >= 0:
            self.close_tab(self.active_idx)

    def close_tab(self, idx: int):
        if not (0 <= idx < len(self.docs)):
            return
        self.stop_record()
        self.stop()
        self.docs.pop(idx)
        self.active_idx = -1 if not self.docs else min(idx, len(self.docs) - 1)
        self._rebuild_tabs()
        self.draw()

    # ---------- File I/O ----------
    def open_files(self):
        self.stop_record()
        paths = filedialog.askopenfilenames(
            filetypes=[("Audio", "*.wav *.mp3 *.ogg *.flac *.m4a *.aac"), ("All", "*.*")]
        )
        if not paths:
            return
        for path in paths:
            try:
                self.status.set(f"Loading {os.path.basename(path)}...")
                self.root.update_idletasks()
                seg = AudioSegment.from_file(path)
                self.docs.append(AudioDoc(seg, filepath=path))
                self.active_idx = len(self.docs) - 1
            except Exception as e:
                messagebox.showerror("Load Error", f"{os.path.basename(path)}:\n{e}")
        self._rebuild_tabs()
        if self.doc:
            self.switch_tab(self.active_idx)

    def save(self):
        self.stop_record()
        d = self.doc
        if not d:
            return
        d.commit_sel_gain()
        if d.filepath:
            self._export(d, d.filepath)
        else:
            self.save_as()

    def save_as(self):
        self.stop_record()
        d = self.doc
        if not d:
            return
        d.commit_sel_gain()
        path = filedialog.asksaveasfilename(
            initialfile=d.name,
            defaultextension=".wav",
            filetypes=[("WAV", "*.wav"), ("MP3", "*.mp3"), ("FLAC", "*.flac"), ("OGG", "*.ogg")],
        )
        if path:
            d.filepath = path
            d.name = os.path.basename(path)
            self._export(d, path)

    def _export(self, d: AudioDoc, path: str):
        try:
            fmt = os.path.splitext(path)[1][1:].lower() or "wav"
            d.audio.export(path, format=fmt)
            d.dirty = False
            self._rebuild_tabs()
            self.draw()
            self.status.set(f"Saved: {d.name}")
        except Exception as e:
            messagebox.showerror("Save Error", str(e))

    # ---------- Waveform Drawing ----------
    def draw(self):
        c = self.canvas
        c.delete("all")
        self.sel_id = None
        self.cursor_id = None
        self.playhead_id = None
        self.tracker_id = None
        self.tracker_txt_id = None
        self.handle_start_id = None
        self.handle_end_id = None
        self.knob_center = None

        w = c.winfo_width()
        h = c.winfo_height()
        if w < 10 or h < 10:
            return

        ruler_h = 24
        wave_top = ruler_h
        wave_h = max(10, h - ruler_h)
        mid_y = wave_top + wave_h / 2.0
        amp = (wave_h / 2.0) * 0.92

        c.create_rectangle(0, 0, w, ruler_h, fill="#1a1e24", outline="")
        c.create_line(0, ruler_h, w, ruler_h, fill="#38414e")
        c.create_line(0, mid_y, w, mid_y, fill="#2c333e")

        for db in (-6, -12):
            a = db_to_amp(db)
            for sign in (-1, 1):
                y = mid_y + sign * a * amp
                c.create_line(0, y, w, y, fill="#1b2028", dash=(2, 4))

        d = self.doc
        if d is None or (not self.recorder.is_recording and (d.samples is None or len(d.samples) == 0)):
            c.create_text(w / 2, mid_y, text="Press Ctrl+O to open audio, or click Rec to record", fill=MUTED, font=("TkDefaultFont", 12))
            self.hscroll.set(0, 1)
            return

        vl = max(1e-6, d.view_end - d.view_start)
        step = self._nice_step(vl / max(1, w // 110))
        t = np.floor(d.view_start / step) * step
        while t <= d.view_end:
            if t >= d.view_start:
                x = self._t_to_x(t)
                c.create_line(x, ruler_h, x, h, fill=GRID)
                c.create_line(x, ruler_h - 6, x, ruler_h, fill=MUTED)
                c.create_text(x + 4, ruler_h / 2, text=self._fmt_ruler(t, step), fill=MUTED, anchor="w", font=("TkDefaultFont", 8))
            t += step

        has_sel = d.has_selection() and not self.recorder.is_recording
        sx0 = sx1 = None
        if has_sel:
            sel_s, sel_e = min(d.sel_start, d.sel_end), max(d.sel_start, d.sel_end)
            sx0 = self._t_to_x(sel_s)
            sx1 = self._t_to_x(sel_e)
            self.sel_id = c.create_rectangle(sx0, wave_top, sx1, h, fill=SEL_FILL, stipple="gray25", outline=SEL_FILL, width=1)

        total = len(d.samples) if d.samples is not None else 0
        s = max(0, int(d.view_start * d.sample_rate))
        e = min(total, int(d.view_end * d.sample_rate))
        view = d.samples[s:e] if total > 0 else np.zeros(0, dtype=np.float32)

        if len(view) > 1:
            if has_sel and abs(d.sel_gain - 1.0) > 1e-3:
                view = view.copy()
                ls0 = max(0, int(sel_s * d.sample_rate) - s)
                ls1 = min(len(view), int(sel_e * d.sample_rate) - s)
                if ls1 > ls0:
                    view[ls0:ls1] = np.clip(view[ls0:ls1] * d.sel_gain, -1.0, 1.0)

            x_start = self._t_to_x(s / float(d.sample_rate))
            x_end = self._t_to_x(e / float(d.sample_rate))
            span_px = max(2, int(round(x_end - x_start)))
            n_bins = min(span_px, len(view))

            wave_fill = "#a82438" if self.recorder.is_recording else WAVE_FILL
            wave_out = PLAYHEAD if self.recorder.is_recording else WAVE_OUTLINE

            if len(view) > n_bins * 2:
                trim = (len(view) // n_bins) * n_bins
                chunks = view[:trim].reshape(n_bins, -1)
                mins = chunks.min(axis=1)
                maxs = chunks.max(axis=1)
                xs = np.linspace(x_start, x_end, n_bins)
                top_ys = mid_y - maxs * amp
                bot_ys = mid_y - mins * amp

                pts = []
                for x, y in zip(xs, top_ys):
                    pts.append(x)
                    pts.append(y)
                for x, y in zip(xs[::-1], bot_ys[::-1]):
                    pts.append(x)
                    pts.append(y)
                c.create_polygon(pts, fill=wave_fill, outline=wave_out, width=1)
            else:
                xs = np.linspace(x_start, x_end, len(view))
                ys = mid_y - view * amp
                pts = []
                for x, y in zip(xs, ys):
                    pts.append(x)
                    pts.append(y)
                c.create_line(pts, fill=wave_out, width=1.2)

        if has_sel:
            hy = wave_top + wave_h / 2.0
            self.handle_start_id = c.create_rectangle(
                sx0 - 5, hy - 22, sx0 + 5, hy + 22,
                fill=HANDLE_COLOR, outline="#111317", width=1,
                state="normal" if self.hover_edge == "start" or self.drag_mode == "handle_start" else "hidden",
            )
            self.handle_end_id = c.create_rectangle(
                sx1 - 5, hy - 22, sx1 + 5, hy + 22,
                fill=HANDLE_COLOR, outline="#111317", width=1,
                state="normal" if self.hover_edge == "end" or self.drag_mode == "handle_end" else "hidden",
            )

            r = 16
            if sx1 > 0 and sx0 < w:
                kx = min(max(sx1 - 24, r + 8), w - r - 12)
                ky = wave_top + r + 10
                self.knob_center = (kx, ky, r)
                self._draw_gain_knob(kx, ky, r, d.sel_gain)

        cx = self._t_to_x(d.cursor)
        cur_col = PLAYHEAD if self.recorder.is_recording else CURSOR
        cur_w = 2 if self.recorder.is_recording else 1
        self.cursor_id = c.create_line(cx, wave_top, cx, h, fill=cur_col, width=cur_w, dash=None if self.recorder.is_recording else (4, 3))

        px = self._t_to_x(self.play_pos_sec if self.is_playing else d.cursor)
        self.playhead_id = c.create_line(px, 0, px, h, fill=PLAYHEAD, width=2, state="normal" if self.is_playing else "hidden")

        self.tracker_id = c.create_line(0, 0, 0, h, fill=TRACKER, width=1, state="hidden")
        self.tracker_txt_id = c.create_text(0, ruler_h + 12, text="", fill=FG, anchor="nw", font=("TkDefaultFont", 8), state="hidden")

        if self.hover_x is not None and not self.recorder.is_recording:
            self._update_tracker(self.hover_x)

        self._update_scroll()

    def _draw_gain_knob(self, kx: float, ky: float, r: float, gain: float):
        c = self.canvas
        active = self.hover_edge == "knob" or self.drag_mode == "knob"
        ring_col = AMBER_GLOW if active else "#535d6c"

        c.create_oval(kx - r, ky - r, kx + r, ky + r, fill=BG2, outline=ring_col, width=2)

        norm = max(0.0, min(1.0, gain / 2.0))
        angle_deg = -135.0 + norm * 270.0
        rad = math.radians(angle_deg - 90.0)
        nx = kx + (r - 4) * math.cos(rad)
        ny = ky + (r - 4) * math.sin(rad)
        c.create_line(kx, ky, nx, ny, fill=PLAYHEAD if gain > 1.0 else ACCENT, width=2.2)
        c.create_oval(kx - 2.5, ky - 2.5, kx + 2.5, ky + 2.5, fill=FG, outline="")

        c.create_text(kx, ky + r + 9, text=f"{int(round(gain * 100))}%", fill=FG, font=("TkDefaultFont", 8, "bold"))

    @staticmethod
    def _nice_step(raw: float) -> float:
        for s in (0.005, 0.01, 0.02, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300):
            if s >= raw:
                return s
        return 600.0

    @staticmethod
    def _fmt_ruler(t: float, step: float) -> str:
        if step < 1:
            return f"{t:.2f}s"
        m = int(t // 60)
        s = int(t % 60)
        return f"{m}:{s:02d}" if m > 0 else f"{s}s"

    def _update_scroll(self):
        d = self.doc
        if not d or d.duration <= 0 or self.recorder.is_recording:
            self.hscroll.set(0, 1)
            return
        vl = d.view_end - d.view_start
        if vl >= d.duration:
            self.hscroll.set(0, 1)
        else:
            self.hscroll.set(d.view_start / d.duration, d.view_end / d.duration)

    def on_scroll(self, *args):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        vl = d.view_end - d.view_start
        if vl >= d.duration:
            return
        if args[0] == "moveto":
            d.view_start = float(args[1]) * d.duration
            d.view_end = d.view_start + vl
        elif args[0] == "scroll":
            delta = float(args[1]) * vl * 0.12
            d.view_start += delta
            d.view_end += delta
        d.clamp_view()
        self.draw()

    # ---------- Hit Testing & Mouse Handling ----------
    def _hit_test(self, x: float, y: float):
        if self.knob_center is not None:
            kx, ky, r = self.knob_center
            if math.hypot(x - kx, y - ky) <= r + 4:
                return "knob"

        d = self.doc
        if d and d.has_selection():
            sx0 = self._t_to_x(min(d.sel_start, d.sel_end))
            sx1 = self._t_to_x(max(d.sel_start, d.sel_end))
            if abs(x - sx0) <= 9:
                return "start"
            if abs(x - sx1) <= 9:
                return "end"

        return None

    def _update_tracker(self, x: float):
        d = self.doc
        if not d or self.tracker_id is None:
            return
        h = self.canvas.winfo_height()
        t = self._x_to_t(x)
        self.canvas.coords(self.tracker_id, x, 0, x, h)
        self.canvas.itemconfigure(self.tracker_id, state="normal")
        self.canvas.coords(self.tracker_txt_id, x + 6, 28)
        self.canvas.itemconfigure(self.tracker_txt_id, text=self._fmt_time(t), state="normal")

    def on_mouse_move(self, event):
        if self.recorder.is_recording:
            return
        self.hover_x = event.x
        self._update_tracker(event.x)

        hit = self._hit_test(event.x, event.y)
        if hit != self.hover_edge:
            self.hover_edge = hit
            if hit in ("start", "end"):
                self.canvas.config(cursor="sb_h_double_arrow")
            elif hit == "knob":
                self.canvas.config(cursor="sb_v_double_arrow")
            else:
                self.canvas.config(cursor="")

            if self.handle_start_id is not None:
                self.canvas.itemconfigure(self.handle_start_id, state="normal" if hit == "start" else "hidden")
            if self.handle_end_id is not None:
                self.canvas.itemconfigure(self.handle_end_id, state="normal" if hit == "end" else "hidden")

    def on_mouse_leave(self, event):
        self.hover_x = None
        self.hover_edge = None
        self.canvas.config(cursor="")
        if self.tracker_id is not None:
            self.canvas.itemconfigure(self.tracker_id, state="hidden")
            self.canvas.itemconfigure(self.tracker_txt_id, state="hidden")
        if self.handle_start_id is not None:
            self.canvas.itemconfigure(self.handle_start_id, state="hidden")
        if self.handle_end_id is not None:
            self.canvas.itemconfigure(self.handle_end_id, state="hidden")

    def on_left_press(self, event):
        self.menubar.close_popup()
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        self.drag_mouse_x = event.x

        hit = self._hit_test(event.x, event.y)
        if hit == "knob":
            self.drag_mode = "knob"
            self.knob_start_y = event.y
            self.knob_start_gain = d.sel_gain
            return

        if hit == "start":
            self.drag_mode = "handle_start"
            if d.sel_start > d.sel_end:
                d.sel_start, d.sel_end = d.sel_end, d.sel_start
            return

        if hit == "end":
            self.drag_mode = "handle_end"
            if d.sel_start > d.sel_end:
                d.sel_start, d.sel_end = d.sel_end, d.sel_start
            return

        if d.commit_sel_gain():
            self._rebuild_tabs()

        self.drag_mode = "select"
        t = self._x_to_t(event.x)
        d.cursor = t
        d.sel_start = d.sel_end = t
        d.sel_gain = 1.0
        self.time_var.set(self._fmt_time(t))
        self.draw()

    def on_left_drag(self, event):
        d = self.doc
        if not d or not self.drag_mode or self.recorder.is_recording:
            return
        self.drag_mouse_x = event.x

        if self.drag_mode == "knob":
            dy = self.knob_start_y - event.y
            d.sel_gain = max(0.0, min(2.0, self.knob_start_gain + dy * 0.01))
            self._apply_live_gain()
            self.draw()
            db_str = "-∞ dB" if d.sel_gain <= 1e-4 else f"{20*math.log10(d.sel_gain):+.1f} dB"
            self.status.set(f"Selection Amplitude: {int(round(d.sel_gain * 100))}% ({db_str})")
            return

        t = self._x_to_t(event.x)
        if self.drag_mode == "handle_start":
            d.sel_start = t
        elif self.drag_mode == "handle_end":
            d.sel_end = t
        elif self.drag_mode == "select":
            d.sel_end = t

        self.draw()
        s0, s1 = sorted((d.sel_start, d.sel_end))
        self.status.set(f"Selection: {s0:.3f}s → {s1:.3f}s  ({s1 - s0:.3f}s)")

    def on_left_release(self, event):
        d = self.doc
        mode = self.drag_mode
        self.drag_mode = None
        if not d or not mode:
            return

        if mode == "knob":
            if self.is_playing and (d.sel_gain > 1.0 or not self.playing_selection_only):
                self._start_playback_range(
                    self.play_start_sec,
                    self.play_end_sec,
                    resume_at=self.play_pos_sec,
                    selection_only=self.playing_selection_only,
                )
            return

        if d.sel_start is not None and d.sel_end is not None:
            if d.sel_start > d.sel_end:
                d.sel_start, d.sel_end = d.sel_end, d.sel_start
            if abs(d.sel_end - d.sel_start) < 0.005:
                d.sel_start = d.sel_end = None
                d.sel_gain = 1.0
                self.draw()
                return

            if self.is_playing:
                if mode == "select":
                    self._start_playback_range(d.sel_start, d.sel_end, selection_only=True)
                elif mode in ("handle_start", "handle_end"):
                    if d.sel_start <= self.play_pos_sec < d.sel_end - 0.03:
                        self._start_playback_range(d.sel_start, d.sel_end, resume_at=self.play_pos_sec, selection_only=True)
                    else:
                        self._start_playback_range(d.sel_start, d.sel_end, selection_only=True)

    def on_double_click(self, event):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        if self._hit_test(event.x, event.y) == "knob":
            d.sel_gain = 1.0
            self._apply_live_gain()
            self.draw()
            self.status.set("Selection amplitude reset to 100% (0.0 dB)")
            return
        self.drag_mode = None
        self.select_all()

    def on_pan_press(self, event):
        self.menubar.close_popup()
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        self.drag_mode = "pan"
        self.pan_start_px = event.x
        self.pan_view_start = d.view_start
        self.pan_view_end = d.view_end

    def on_pan_drag(self, event):
        d = self.doc
        if not d or self.drag_mode != "pan":
            return
        w = max(1, self.canvas.winfo_width())
        vl = self.pan_view_end - self.pan_view_start
        dt = -((event.x - self.pan_start_px) / w) * vl
        d.view_start = self.pan_view_start + dt
        d.view_end = self.pan_view_end + dt
        d.clamp_view()
        self.draw()

    def on_pan_release(self, event):
        if self.drag_mode == "pan":
            self.drag_mode = None

    def _dispatch_wheel(self, event, direction: int, shift_held: bool):
        if self.recorder.is_recording:
            return
        px = self.canvas.winfo_pointerx() - self.canvas.winfo_rootx()
        py = self.canvas.winfo_pointery() - self.canvas.winfo_rooty()
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if 0 <= px <= w and 0 <= py <= h:
            if self._hit_test(px, py) == "knob" and self.doc and self.doc.has_selection():
                self.doc.sel_gain = max(0.0, min(2.0, self.doc.sel_gain + (0.05 if direction > 0 else -0.05)))
                self._apply_live_gain()
                self.draw()
                return
            self.on_wheel(px, direction, shift_held)

    def on_wheel(self, px: float, direction: int, shift_held: bool):
        d = self.doc
        if not d:
            return
        vl = d.view_end - d.view_start

        if shift_held:
            shift = (-0.18 if direction > 0 else 0.18) * vl
            d.view_start += shift
            d.view_end += shift
            d.clamp_view()
            self.draw()
            return

        anchor_t = self._x_to_t(px)
        w = max(1, self.canvas.winfo_width())
        ratio = max(0.0, min(1.0, px / w))
        factor = 1.35
        new_len = max(0.01, vl / factor) if direction > 0 else min(d.duration, vl * factor)
        d.view_start = anchor_t - ratio * new_len
        d.view_end = d.view_start + new_len
        d.clamp_view()
        self.hover_x = px
        self.draw()

    def zoom_in(self):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        vl = d.view_end - d.view_start
        anchor = d.cursor if d.view_start <= d.cursor <= d.view_end else (d.view_start + d.view_end) / 2
        ratio = (anchor - d.view_start) / vl if vl > 0 else 0.5
        new_len = max(0.01, vl / 1.5)
        d.view_start = anchor - ratio * new_len
        d.view_end = d.view_start + new_len
        d.clamp_view()
        self.draw()

    def zoom_out(self):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        vl = d.view_end - d.view_start
        anchor = d.cursor if d.view_start <= d.cursor <= d.view_end else (d.view_start + d.view_end) / 2
        ratio = (anchor - d.view_start) / vl if vl > 0 else 0.5
        new_len = min(d.duration, vl * 1.5)
        d.view_start = anchor - ratio * new_len
        d.view_end = d.view_start + new_len
        d.clamp_view()
        self.draw()

    def fit(self):
        d = self.doc
        if d and not self.recorder.is_recording:
            d.view_start = 0.0
            d.view_end = max(d.duration, 0.05)
            self.draw()

    # ---------- Editing & Cross-File Clipboard ----------
    def _sel_ms(self):
        d = self.doc
        if not d or not d.has_selection():
            return None
        s = max(0, int(round(min(d.sel_start, d.sel_end) * 1000)))
        e = min(len(d.audio), int(round(max(d.sel_start, d.sel_end) * 1000)))
        return (s, e) if e > s else None

    def _update_clip_badge(self):
        if self.clipboard is None:
            self.clip_var.set("CLIPBOARD: EMPTY")
        else:
            sec = len(self.clipboard) / 1000.0
            self.clip_var.set(f"CLIPBOARD: {sec:.2f}s ({self.clipboard.frame_rate} Hz)")

    def copy_sel(self):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        if d.commit_sel_gain():
            self._rebuild_tabs()
        bounds = self._sel_ms()
        if not bounds:
            self.status.set("Select a region first to copy")
            return
        s, e = bounds
        self.clipboard = d.audio[s:e]
        self._update_clip_badge()
        self.status.set(f"Copied {(e - s) / 1000.0:.3f}s to clipboard")

    def cut_sel(self):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        d.commit_sel_gain()
        bounds = self._sel_ms()
        if not bounds:
            return
        self.stop()
        s, e = bounds
        self.clipboard = d.audio[s:e]
        self._update_clip_badge()
        new_audio = d.audio[:s] + d.audio[e:]
        d.cursor = s / 1000.0
        d.sel_start = d.sel_end = None
        d.push_history(new_audio)
        self._rebuild_tabs()
        self.draw()
        self.status.set(f"Cut {(e - s) / 1000.0:.3f}s to clipboard")

    def delete_sel(self):
        if self.recorder.is_recording:
            return
        bounds = self._sel_ms()
        if not bounds:
            return
        self.stop()
        s, e = bounds
        d = self.doc
        d.sel_gain = 1.0
        new_audio = d.audio[:s] + d.audio[e:]
        d.cursor = s / 1000.0
        d.sel_start = d.sel_end = None
        d.push_history(new_audio)
        self._rebuild_tabs()
        self.draw()
        self.status.set(f"Deleted {(e - s) / 1000.0:.3f}s")

    def paste_at_cursor(self):
        d = self.doc
        if not d or self.clipboard is None or self.recorder.is_recording:
            if self.clipboard is None:
                self.status.set("Clipboard is empty")
            return
        self.stop()
        d.commit_sel_gain()

        clip = (
            self.clipboard.set_frame_rate(d.audio.frame_rate)
            .set_channels(d.audio.channels)
            .set_sample_width(d.audio.sample_width)
        )

        bounds = self._sel_ms()
        if bounds:
            s, e = bounds
            new_audio = d.audio[:s] + clip + d.audio[e:]
            insert_ms = s
        else:
            insert_ms = max(0, min(len(d.audio), int(round(d.cursor * 1000))))
            new_audio = d.audio[:insert_ms] + clip + d.audio[insert_ms:]

        d.sel_start = insert_ms / 1000.0
        d.sel_end = (insert_ms + len(clip)) / 1000.0
        d.sel_gain = 1.0
        d.cursor = d.sel_end
        d.push_history(new_audio)
        self._rebuild_tabs()
        self.draw()
        self.status.set(f"Pasted {len(clip) / 1000.0:.3f}s into {d.name}")

    def paste_as_new_tab(self):
        if self.clipboard is None:
            self.status.set("Clipboard is empty")
            return
        self.stop()
        idx = len(self.docs) + 1
        new_doc = AudioDoc(self.clipboard, filepath=None, name=f"Clip_{idx}.wav")
        new_doc.dirty = True
        self.docs.append(new_doc)
        self.switch_tab(len(self.docs) - 1)
        self.status.set(f"Created new tab from clipboard ({new_doc.duration:.2f}s)")

    def crop(self):
        d = self.doc
        if not d or self.recorder.is_recording:
            return
        d.commit_sel_gain()
        bounds = self._sel_ms()
        if not bounds:
            return
        self.stop()
        s, e = bounds
        d.sel_start = d.sel_end = None
        d.cursor = 0.0
        d.view_start = 0.0
        d.push_history(d.audio[s:e])
        d.view_end = max(d.duration, 0.05)
        self._rebuild_tabs()
        self.draw()
        self.status.set(f"Cropped to {d.duration:.2f}s")

    def select_all(self):
        d = self.doc
        if d and not self.recorder.is_recording:
            if d.commit_sel_gain():
                self._rebuild_tabs()
            d.sel_start = 0.0
            d.sel_end = d.duration
            d.sel_gain = 1.0
            self.draw()
            self.status.set(f"Selected all: 0.000s → {d.duration:.3f}s ({d.duration:.3f}s)")

    def clear_sel(self):
        d = self.doc
        if d and not self.recorder.is_recording:
            if d.commit_sel_gain():
                self._rebuild_tabs()
            d.sel_start = d.sel_end = None
            d.sel_gain = 1.0
            self.draw()

    def undo(self):
        d = self.doc
        if d and not self.recorder.is_recording and d.undo():
            self.stop()
            self._rebuild_tabs()
            self.draw()
            self.status.set("Undo")

    def redo(self):
        d = self.doc
        if d and not self.recorder.is_recording and d.redo():
            self.stop()
            self._rebuild_tabs()
            self.draw()
            self.status.set("Redo")

    # ---------- Instant RAM Playback (Soft-Clipped + -1 dB Ceiling) ----------
    def _apply_live_gain(self):
        d = self.doc
        if d and self.playing_selection_only:
            self.channel.set_volume(min(1.0, max(0.0, d.sel_gain)))
        else:
            self.channel.set_volume(1.0)

    def toggle_play(self):
        if self.recorder.is_recording:
            self.stop_record()
            return
        if self.is_playing:
            self.stop()
        else:
            self.play()

    def play(self):
        if self.recorder.is_recording:
            self.stop_record()
        d = self.doc
        if not d or len(d.pcm48) == 0:
            return
        bounds = self._sel_ms()
        if bounds:
            s_sec, e_sec = bounds[0] / 1000.0, bounds[1] / 1000.0
            self._start_playback_range(s_sec, e_sec, selection_only=True)
        else:
            s_sec = d.cursor if d.cursor < d.duration - 0.02 else 0.0
            e_sec = d.duration
            self._start_playback_range(s_sec, e_sec, selection_only=False)

    def _start_playback_range(self, s_sec: float, e_sec: float, resume_at: float | None = None, selection_only: bool = False):
        d = self.doc
        if not d or len(d.pcm48) == 0:
            return

        total_frames = len(d.pcm48)
        start_from = resume_at if resume_at is not None else s_sec
        i0 = max(0, min(total_frames - 1, int(round(start_from * MIXER_RATE))))
        i1 = max(i0 + 1, min(total_frames, int(round(e_sec * MIXER_RATE))))

        pcm = d.pcm48[i0:i1].astype(np.float32) / 32768.0
        if selection_only:
            if d.sel_gain > 1.0:
                pcm = np.tanh(pcm * d.sel_gain)
        elif d.has_selection() and abs(d.sel_gain - 1.0) > 1e-3:
            sel_i0 = max(i0, int(round(min(d.sel_start, d.sel_end) * MIXER_RATE))) - i0
            sel_i1 = min(i1, int(round(max(d.sel_start, d.sel_end) * MIXER_RATE))) - i0
            if sel_i1 > sel_i0:
                pcm[sel_i0:sel_i1] = np.tanh(pcm[sel_i0:sel_i1] * d.sel_gain)

        pcm16 = (np.clip(pcm, -1.0, 1.0) * 32767.0 * 0.89).astype(np.int16)

        self.play_sound = pygame.mixer.Sound(buffer=np.ascontiguousarray(pcm16).tobytes())
        self.channel.stop()
        self.playing_selection_only = selection_only
        self._apply_live_gain()

        loops = -1 if (self.loop_var.get() and resume_at is None) else 0
        self.channel.play(self.play_sound, loops=loops)

        self.is_playing = True
        self.btn_play.set_lit(True)
        self.play_start_sec = s_sec
        self.play_end_sec = e_sec
        self.play_pos_sec = start_from
        self.play_wall_start = time.perf_counter() - (start_from - s_sec)
        self.status.set("Playing...")

    def stop(self):
        if self.recorder.is_recording:
            self.stop_record()
        self.is_playing = False
        self.btn_play.set_lit(False)
        try:
            self.channel.stop()
        except Exception:
            pass
        if self.playhead_id is not None:
            self.canvas.itemconfigure(self.playhead_id, state="hidden")

    def _tick(self):
        d = self.doc

        if self.jog_dir != 0 and d:
            self._jog_step(self.jog_dir)

        if d and self.drag_mode in ("select", "handle_start", "handle_end"):
            w = max(1, self.canvas.winfo_width())
            vl = d.view_end - d.view_start
            if vl < d.duration:
                edge = 28
                shift = 0.0
                if self.drag_mouse_x > w - edge and d.view_end < d.duration:
                    overshoot = min(150.0, self.drag_mouse_x - (w - edge))
                    shift = vl * (0.015 + (overshoot / 150.0) * 0.06)
                elif self.drag_mouse_x < edge and d.view_start > 0.0:
                    overshoot = min(150.0, edge - self.drag_mouse_x)
                    shift = -vl * (0.015 + (overshoot / 150.0) * 0.06)

                if shift != 0.0:
                    d.view_start += shift
                    d.view_end += shift
                    d.clamp_view()
                    clamped_x = max(0.0, min(float(w), self.drag_mouse_x))
                    new_t = self._x_to_t(clamped_x)
                    if self.drag_mode == "handle_start":
                        d.sel_start = new_t
                    else:
                        d.sel_end = new_t
                    self.draw()
                    s0, s1 = sorted((d.sel_start, d.sel_end))
                    self.status.set(f"Selection: {s0:.3f}s → {s1:.3f}s  ({s1 - s0:.3f}s)")

        if self.recorder.is_recording and d:
            new_chunk = self.recorder.drain_new_mono()
            if new_chunk is not None and len(new_chunk) > 0:
                self._rec_buf.append(new_chunk)
                d.samples = np.concatenate(self._rec_buf)
                rec_sec = len(d.samples) / float(d.sample_rate)
                d.cursor = rec_sec
                if rec_sec > d.view_end:
                    d.view_end = rec_sec + 2.0
                self.time_var.set(self._fmt_time(rec_sec))
                self.draw()

            target_db = amp_to_db(min(1.0, self.recorder.live_peak))
            if target_db >= self.vu_db:
                self.vu_db = target_db
            else:
                self.vu_db = max(target_db, self.vu_db - 1.5)
            if self.vu_db >= self.vu_peak_db:
                self.vu_peak_db = self.vu_db
                self.vu_peak_hold = time.perf_counter()

        elif self.is_playing and d:
            span = max(1e-4, self.play_end_sec - self.play_start_sec)
            elapsed = time.perf_counter() - self.play_wall_start

            if not self.channel.get_busy():
                if self.loop_var.get():
                    self._start_playback_range(
                        self.play_start_sec,
                        self.play_end_sec,
                        selection_only=self.playing_selection_only,
                    )
                    elapsed = 0.0
                else:
                    self.stop()

            if self.is_playing:
                if self.loop_var.get():
                    pos = self.play_start_sec + (elapsed % span)
                else:
                    pos = min(self.play_start_sec + elapsed, self.play_end_sec)
                self.play_pos_sec = pos
                self.time_var.set(self._fmt_time(pos))

                if self.playhead_id is not None:
                    if pos > d.view_end and (d.view_end - d.view_start) < d.duration and self.drag_mode is None:
                        vl = d.view_end - d.view_start
                        d.view_start = pos - vl * 0.1
                        d.view_end = d.view_start + vl
                        d.clamp_view()
                        self.draw()
                    else:
                        x = self._t_to_x(pos)
                        h = self.canvas.winfo_height()
                        self.canvas.coords(self.playhead_id, x, 0, x, h)
                        self.canvas.itemconfigure(self.playhead_id, state="normal")

                idx = int(pos * d.sample_rate)
                win = int(0.025 * d.sample_rate)
                chunk = d.samples[idx : idx + win]
                if len(chunk) > 0:
                    gain_now = 1.0
                    if d.has_selection():
                        s0, s1 = min(d.sel_start, d.sel_end), max(d.sel_start, d.sel_end)
                        if s0 <= pos <= s1:
                            gain_now = d.sel_gain
                    peak_amp = min(1.0, float(np.max(np.abs(chunk))) * gain_now)
                    target_db = amp_to_db(peak_amp)
                    if target_db >= self.vu_db:
                        self.vu_db = target_db
                    else:
                        self.vu_db = max(target_db, self.vu_db - 1.5)
                    if self.vu_db >= self.vu_peak_db:
                        self.vu_peak_db = self.vu_db
                        self.vu_peak_hold = time.perf_counter()
        else:
            self.vu_db = max(VU_MIN_DB, self.vu_db - 2.0)

        if time.perf_counter() - self.vu_peak_hold > 0.7:
            self.vu_peak_db = max(VU_MIN_DB, self.vu_peak_db - 1.2)

        self.vu_meter.set_levels(self.vu_db, self.vu_peak_db)
        self.root.after(20, self._tick)

    @staticmethod
    def _fmt_time(sec: float) -> str:
        m = int(sec // 60)
        s = sec % 60
        return f"{m:02d}:{s:06.3f}"

    def on_exit(self):
        self.menubar.close_popup()
        self.stop_record()
        self.stop()
        pygame.mixer.quit()
        self.root.quit()


if __name__ == "__main__":
    root = tk.Tk()
    app = AudioEditor(root)
    root.mainloop()
