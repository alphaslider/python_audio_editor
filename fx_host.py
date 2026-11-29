import glob
import importlib.util
import os
import tkinter as tk
from tkinter import messagebox, ttk

import numpy as np
import pygame
from pydub import AudioSegment

from config import (
    ACCENT, AMBER_GLOW, BG, BG2, BG3, FG, MIXER_RATE, MUTED, SEL_FILL,
    float_to_segment, segment_to_float,
)


def scan_plugins_dir(plugins_dir: str) -> list:
    """Load all valid .py FX modules from plugins_dir."""
    os.makedirs(plugins_dir, exist_ok=True)
    loaded = []
    for path in sorted(glob.glob(os.path.join(plugins_dir, "*.py"))):
        fname = os.path.basename(path)
        if fname.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"fx_plugin_{fname[:-3]}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if callable(getattr(mod, "process", None)):
                loaded.append(mod)
        except Exception as e:
            print(f"Failed loading plugin {fname}: {e}")
    return loaded


class FXDialog(tk.Toplevel):
    """Real-time VST-style gunmetal & amber popup for live-auditioning and printing a plugin."""

    def __init__(self, editor, plugin_mod):
        super().__init__(editor.root)
        self.editor = editor
        self.plugin = plugin_mod
        self.doc = editor.doc
        self.preview_sound = None
        self.is_previewing = False
        self._debounce_id = None
        self.bypass_var = tk.BooleanVar(value=False)

        name = getattr(plugin_mod, "NAME", os.path.basename(plugin_mod.__file__))
        self.title(f"FX Rack — {name}")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(editor.root)

        self.doc.commit_sel_gain()
        bounds = editor._sel_ms()
        if bounds:
            self.s_ms, self.e_ms = bounds
            range_lbl = f"Target: Selection ({self.s_ms/1000:.2f}s → {self.e_ms/1000:.2f}s)"
        else:
            self.s_ms, self.e_ms = 0, len(self.doc.audio)
            range_lbl = f"Target: Full Track (0.00s → {self.doc.duration:.2f}s)"

        self.target_seg = self.doc.audio[self.s_ms : self.e_ms]
        self.target_float = segment_to_float(self.target_seg)

        hdr = tk.Frame(self, bg=BG2, padx=14, pady=10, highlightbackground="#3a4350", highlightthickness=1)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=name.upper(), bg=BG2, fg=ACCENT, font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        tk.Label(hdr, text=range_lbl, bg=BG2, fg=MUTED, font=("TkDefaultFont", 8)).pack(anchor="w", pady=(2, 0))

        body = tk.Frame(self, bg=BG, padx=14, pady=10)
        body.pack(fill=tk.BOTH, expand=True)

        self.param_vars: dict[str, tk.DoubleVar] = {}
        params_spec = getattr(plugin_mod, "PARAMS", [])
        for p in params_spec:
            row = tk.Frame(body, bg=BG)
            row.pack(fill=tk.X, pady=5)

            lbl_frame = tk.Frame(row, bg=BG)
            lbl_frame.pack(fill=tk.X)
            tk.Label(lbl_frame, text=p.get("label", p["name"]), bg=BG, fg=FG, font=("TkDefaultFont", 9)).pack(side=tk.LEFT)
            val_lbl = tk.Label(lbl_frame, text=f"{p['default']:.2f}", bg=BG, fg=AMBER_GLOW, font=("TkDefaultFont", 9, "bold"))
            val_lbl.pack(side=tk.RIGHT)

            var = tk.DoubleVar(value=float(p["default"]))
            self.param_vars[p["name"]] = var

            def _make_cb(vl=val_lbl):
                def _on_slide(v):
                    vl.config(text=f"{float(v):.2f}")
                    self._schedule_live_update()
                return _on_slide

            scale = tk.Scale(
                row,
                from_=float(p["min"]),
                to=float(p["max"]),
                resolution=float(p.get("step", 0.01)),
                orient=tk.HORIZONTAL,
                variable=var,
                showvalue=False,
                bg=BG,
                fg=FG,
                troughcolor=BG3,
                activebackground=ACCENT,
                highlightthickness=0,
                length=340,
                command=_make_cb(),
            )
            scale.pack(fill=tk.X, pady=(2, 0))

        if not params_spec:
            tk.Label(body, text="This plugin has no adjustable parameters.", bg=BG, fg=MUTED).pack(pady=10)

        foot = tk.Frame(self, bg=BG2, padx=14, pady=10, highlightbackground="#3a4350", highlightthickness=1)
        foot.pack(fill=tk.X)

        ttk.Button(foot, text="Preview", style="Accent.TButton", command=self.preview).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(foot, text="Stop", command=self.stop_preview).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Checkbutton(foot, text="Bypass", variable=self.bypass_var, command=self._schedule_live_update).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Button(foot, text="Print to Selection", command=self.print_fx).pack(side=tk.RIGHT)
        ttk.Button(foot, text="Cancel", command=self.on_close).pack(side=tk.RIGHT, padx=(0, 6))

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _collect_params(self) -> dict:
        return {k: v.get() for k, v in self.param_vars.items()}

    def _run_dsp(self) -> AudioSegment | None:
        if self.bypass_var.get():
            return self.target_seg
        try:
            out_arr = self.plugin.process(
                self.target_float.copy(),
                self.target_seg.frame_rate,
                self._collect_params(),
            )
            return float_to_segment(out_arr, self.target_seg.frame_rate, self.target_seg.channels)
        except Exception as e:
            messagebox.showerror("Plugin Error", str(e), parent=self)
            return None

    def _schedule_live_update(self):
        if not self.is_previewing:
            return
        if self._debounce_id is not None:
            self.after_cancel(self._debounce_id)
        self._debounce_id = self.after(60, self.preview)

    def preview(self):
        self._debounce_id = None
        self.editor.stop()
        processed = self._run_dsp()
        if processed is None:
            return
        play_seg = processed.set_frame_rate(MIXER_RATE).set_channels(2).set_sample_width(2)
        raw = np.array(play_seg.get_array_of_samples(), dtype=np.float32) / 32768.0
        pcm = (np.clip(raw, -1.0, 1.0) * 32767.0 * 0.89).astype(np.int16)
        self.preview_sound = pygame.mixer.Sound(buffer=np.ascontiguousarray(pcm).tobytes())
        self.editor.channel.stop()
        self.editor.channel.set_volume(1.0)
        loops = -1 if self.editor.loop_var.get() else 0
        self.editor.channel.play(self.preview_sound, loops=loops)
        self.is_previewing = True
        state = "Bypassed" if self.bypass_var.get() else getattr(self.plugin, "NAME", "FX")
        self.editor.status.set(f"Live Preview: {state}")

    def stop_preview(self):
        self.is_previewing = False
        if self._debounce_id is not None:
            self.after_cancel(self._debounce_id)
            self._debounce_id = None
        self.editor.channel.stop()

    def print_fx(self):
        self.stop_preview()
        self.bypass_var.set(False)
        processed = self._run_dsp()
        if processed is None:
            return
        new_audio = self.doc.audio[: self.s_ms] + processed + self.doc.audio[self.e_ms :]
        self.doc.push_history(new_audio)
        self.editor._rebuild_tabs()
        self.editor.draw()
        self.editor.status.set(f"Printed {getattr(self.plugin, 'NAME', 'FX')} to selection")
        self.destroy()

    def on_close(self):
        self.stop_preview()
        self.destroy()
