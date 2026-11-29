"""
Lo-Fi Crunch Plugin (SP-style Downsample + Bitcrush + Tape Drive)
Drop this file into ./plugins/ and click FX -> Rescan Plugins.
"""

import numpy as np

NAME = "Lo-Fi Crunch"

PARAMS = [
    {"name": "downsample", "label": "Rate Divider (Aliasing)", "min": 1.0, "max": 12.0, "default": 3.0, "step": 1.0},
    {"name": "bits", "label": "Bit Depth", "min": 4.0, "max": 16.0, "default": 12.0, "step": 1.0},
    {"name": "drive", "label": "Tape Drive", "min": 1.0, "max": 8.0, "default": 2.0, "step": 0.1},
    {"name": "mix", "label": "Dry / Wet Mix", "min": 0.0, "max": 1.0, "default": 1.0, "step": 0.05},
]


def process(samples: np.ndarray, sample_rate: int, params: dict) -> np.ndarray:
    """
    samples: float32 array of shape (N, channels) in range -1.0 .. 1.0
    returns: processed float32 array of same shape
    """
    dry = samples
    wet = samples.copy()

    # 1. Sample-and-hold downsampling (classic hardware sampler grit)
    step = max(1, int(round(params.get("downsample", 1.0))))
    if step > 1:
        held = wet[::step]
        wet = np.repeat(held, step, axis=0)[: len(wet)]

    # 2. Bit depth quantization
    bits = max(2.0, float(params.get("bits", 16.0)))
    if bits < 16.0:
        levels = float(2 ** (bits - 1))
        wet = np.round(wet * levels) / levels

    # 3. Soft tanh tape saturation
    drive = float(params.get("drive", 1.0))
    if drive > 1.0:
        wet = np.tanh(wet * drive) / np.tanh(drive)

    # 4. Dry/Wet blend
    mix = float(params.get("mix", 1.0))
    out = dry * (1.0 - mix) + wet * mix
    return np.clip(out, -1.0, 1.0).astype(np.float32)