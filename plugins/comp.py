"""
Fast Pumping Compressor Plugin (Vectorized NumPy — No Python Loop)
Drop this file into ./plugins/ and click FX -> Rescan Plugins Folder.
"""

import numpy as np

NAME = "Fast Pumping Comp"

PARAMS = [
    {"name": "threshold", "label": "Threshold (dB)", "min": -40.0, "max": 0.0, "default": -18.0, "step": 1.0},
    {"name": "ratio", "label": "Ratio (:1)", "min": 1.0, "max": 20.0, "default": 8.0, "step": 0.5},
    {"name": "attack", "label": "Attack (ms)", "min": 1.0, "max": 100.0, "default": 10.0, "step": 1.0},
    {"name": "release", "label": "Release (ms)", "min": 20.0, "max": 600.0, "default": 160.0, "step": 10.0},
    {"name": "makeup", "label": "Makeup Gain (dB)", "min": 0.0, "max": 24.0, "default": 8.0, "step": 0.5},
    {"name": "mix", "label": "Dry / Wet (Parallel)", "min": 0.0, "max": 1.0, "default": 1.0, "step": 0.05},
]


def _smooth_decay(peaks: np.ndarray, hop_ms: float, release_ms: float) -> np.ndarray:
    """Fast vectorized envelope smoothing without a Python sample loop."""
    if len(peaks) == 0:
        return peaks.astype(np.float32)
    rel_sec = max(0.005, release_ms / 1000.0)
    hop_sec = max(0.001, hop_ms / 1000.0)
    decay_per_hop = float(np.exp(-hop_sec / rel_sec))

    # Exponentially decayed baseline, then take running max so transients jump fast
    idx = np.arange(len(peaks), dtype=np.float32)
    decayed = peaks * (decay_per_hop ** (-idx))
    running_max = np.maximum.accumulate(decayed)
    env = running_max * (decay_per_hop ** idx)
    return env.astype(np.float32)


def process(samples: np.ndarray, sample_rate: int, params: dict) -> np.ndarray:
    """
    samples: float32 array of shape (N, channels) in range -1.0 .. 1.0
    returns: processed float32 array of same shape
    """
    if len(samples) == 0:
        return samples.astype(np.float32)

    thresh_db = float(params.get("threshold", -18.0))
    ratio = max(1.0, float(params.get("ratio", 8.0)))
    attack_ms = max(1.0, float(params.get("attack", 10.0)))
    release_ms = max(10.0, float(params.get("release", 160.0)))
    makeup_db = float(params.get("makeup", 8.0))
    mix = float(params.get("mix", 1.0))

    n_samples = len(samples)

    # 8ms hop (~125 Hz envelope rate) is plenty fast and smooth for pumping dynamics
    hop_ms = 8.0
    hop = max(1, int(sample_rate * (hop_ms / 1000.0)))
    n_hops = (n_samples + hop - 1) // hop

    det = np.max(np.abs(samples), axis=1)
    padded = np.pad(det, (0, n_hops * hop - n_samples))
    hop_peaks = padded.reshape(n_hops, hop).max(axis=1)

    # Light attack smoothing across hops, then fast release tail
    att_hops = max(1, int(round(attack_ms / hop_ms)))
    if att_hops > 1:
        kernel = np.ones(att_hops, dtype=np.float32) / float(att_hops)
        hop_peaks = np.convolve(np.pad(hop_peaks, (att_hops - 1, 0), mode="edge"), kernel, mode="valid")

    env = _smooth_decay(hop_peaks, hop_ms, release_ms)

    env_db = 20.0 * np.log10(np.maximum(env, 1e-6))
    over_db = np.maximum(0.0, env_db - thresh_db)
    gr_db = -over_db * (1.0 - 1.0 / ratio)

    hop_gain = (10.0 ** ((gr_db + makeup_db) / 20.0)).astype(np.float32)
    hop_x = np.arange(n_hops, dtype=np.float32) * hop
    sample_x = np.arange(n_samples, dtype=np.float32)
    gain_curve = np.interp(sample_x, hop_x, hop_gain).astype(np.float32)

    wet = np.tanh(samples * gain_curve[:, None])
    out = samples * (1.0 - mix) + wet * mix
    return np.clip(out, -1.0, 1.0).astype(np.float32)