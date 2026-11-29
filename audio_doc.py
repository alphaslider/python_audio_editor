import math
import os
import numpy as np
from pydub import AudioSegment

from config import MIXER_RATE


class AudioDoc:
    """Independent state for one open audio file/tab."""

    def __init__(self, audio: AudioSegment, filepath=None, name=None):
        self.audio = audio
        self.filepath = filepath
        self.name = name or (os.path.basename(filepath) if filepath else "Untitled.wav")
        self.dirty = False

        self.samples = None
        self.sample_rate = 44100
        self.pcm48 = None
        self._prepare()

        self.view_start = 0.0
        self.view_end = max(self.duration, 0.1)
        self.cursor = 0.0
        self.sel_start = None
        self.sel_end = None
        self.sel_gain = 1.0

        self.history = [self.audio]
        self.history_index = 0

    def _prepare(self):
        mono = self.audio.set_channels(1)
        arr = np.array(mono.get_array_of_samples(), dtype=np.float32)
        maxv = float(np.iinfo(mono.array_type).max) if len(arr) else 1.0
        self.samples = arr / maxv
        self.sample_rate = mono.frame_rate

        play_seg = self.audio.set_frame_rate(MIXER_RATE).set_channels(2).set_sample_width(2)
        raw = np.array(play_seg.get_array_of_samples(), dtype=np.int16)
        self.pcm48 = raw.reshape(-1, 2)

    @property
    def duration(self):
        return len(self.audio) / 1000.0 if self.audio is not None else 0.0

    def has_selection(self) -> bool:
        return (
            self.sel_start is not None
            and self.sel_end is not None
            and abs(self.sel_end - self.sel_start) > 1e-4
        )

    def push_history(self, new_audio: AudioSegment):
        self.audio = new_audio
        self._prepare()
        self.history = self.history[: self.history_index + 1]
        self.history.append(self.audio)
        self.history_index = len(self.history) - 1
        if len(self.history) > 25:
            self.history.pop(0)
            self.history_index -= 1
        self.dirty = True
        self.clamp_view()

    def commit_sel_gain(self):
        if not self.has_selection() or abs(self.sel_gain - 1.0) <= 1e-3:
            self.sel_gain = 1.0
            return False

        s_ms = max(0, int(round(min(self.sel_start, self.sel_end) * 1000)))
        e_ms = min(len(self.audio), int(round(max(self.sel_start, self.sel_end) * 1000)))
        if e_ms <= s_ms:
            self.sel_gain = 1.0
            return False

        seg = self.audio[s_ms:e_ms]
        if self.sel_gain <= 1e-4:
            seg = AudioSegment.silent(
                duration=len(seg), frame_rate=self.audio.frame_rate
            ).set_channels(self.audio.channels).set_sample_width(self.audio.sample_width)
        else:
            db = 20.0 * math.log10(self.sel_gain)
            seg = seg.apply_gain(db)

        new_audio = self.audio[:s_ms] + seg + self.audio[e_ms:]
        self.sel_gain = 1.0
        self.push_history(new_audio)
        return True

    def undo(self):
        if self.history_index > 0:
            self.history_index -= 1
            self.audio = self.history[self.history_index]
            self._prepare()
            self.sel_start = self.sel_end = None
            self.sel_gain = 1.0
            self.clamp_view()
            return True
        return False

    def redo(self):
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            self.audio = self.history[self.history_index]
            self._prepare()
            self.sel_start = self.sel_end = None
            self.sel_gain = 1.0
            self.clamp_view()
            return True
        return False

    def clamp_view(self):
        dur = max(self.duration, 0.05)
        vl = min(self.view_end - self.view_start, dur)
        vl = max(vl, min(0.01, dur))
        if self.view_start < 0:
            self.view_start = 0.0
            self.view_end = vl
        if self.view_end > dur:
            self.view_end = dur
            self.view_start = max(0.0, dur - vl)
        self.cursor = max(0.0, min(self.cursor, dur))
