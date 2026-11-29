import math
import os
import numpy as np
from pydub import AudioSegment

# Gunmetal & Amber Industrial Hardware Palette
BG = "#111317"
BG2 = "#1c2026"
BG3 = "#282e36"
CANVAS_BG = "#0e1014"
GRID = "#1c222a"
FG = "#e6e9ef"
MUTED = "#8792a0"
ACCENT = "#ff9f1c"       # Primary amber
AMBER_GLOW = "#ffc46b"   # Hot amber LED core
AMBER_DIM = "#3d2912"    # Unlit amber lens
WAVE_FILL = "#b86b14"    # Warm amber waveform fill
WAVE_OUTLINE = "#ffba52" # Crisp amber waveform edge
SEL_FILL = "#ff9f1c"
HANDLE_COLOR = "#ffd27d"
PLAYHEAD = "#ff3b4e"     # Crimson playhead & rec LED
CURSOR = "#ffe082"
TRACKER = "#647282"

# Frosted Glass Menu Palette
GLASS_BG = "#1f2630"
GLASS_TOP = "#3b4656"
GLASS_BORDER = "#5a687a"
GLASS_HOVER = "#303b4a"
GLASS_TEXT = "#eef2f7"

MIXER_RATE = 48000
BTN_W, BTN_H = 78, 64
DECK_H = BTN_H + 28
VU_MIN_DB = -60.0

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGINS_DIR = os.path.join(BASE_DIR, "plugins")


def amp_to_db(amp: float, floor_db: float = VU_MIN_DB) -> float:
    """Convert linear amplitude (0..1) to dBFS."""
    if amp <= 1e-6:
        return floor_db
    return max(floor_db, 20.0 * math.log10(amp))


def db_to_amp(db: float) -> float:
    """Convert dBFS to linear amplitude."""
    return 10.0 ** (db / 20.0)


def segment_to_float(seg: AudioSegment) -> np.ndarray:
    """Convert AudioSegment to float32 numpy array of shape (N, channels) in -1..1."""
    raw = np.array(seg.get_array_of_samples(), dtype=np.float32)
    maxv = float(np.iinfo(seg.array_type).max) if len(raw) else 32768.0
    return (raw / maxv).reshape(-1, seg.channels)


def float_to_segment(arr: np.ndarray, sample_rate: int, channels: int) -> AudioSegment:
    """Convert float32 numpy array (N, channels) back to 16-bit AudioSegment."""
    clipped = np.clip(arr, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    return AudioSegment(
        pcm16.tobytes(),
        frame_rate=sample_rate,
        sample_width=2,
        channels=channels,
    )
