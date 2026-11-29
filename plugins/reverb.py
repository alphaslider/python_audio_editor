
"""
Stereo Room / Hall Reverb Plugin (Pure NumPy FFT Convolution)
Drop this file into ./plugins/ and click FX -> Rescan Plugins Folder.
"""

import numpy as np

NAME = "Stereo Reverb"

PARAMS = [
    {"name": "room_size", "label": "Room Size", "min": 0.1, "max": 1.0, "default": 0.55, "step": 0.05},
    {"name": "damping", "label": "Damping (Darkness)", "min": 0.0, "max": 1.0, "default": 0.45, "step": 0.05},
    {"name": "wet", "label": "Wet / Dry Mix", "min": 0.0, "max": 1.0, "default": 0.35, "step": 0.05},
]


def _make_ir(sample_rate: int, channels: int, room_size: float, damping: float) -> np.ndarray:
    """Generate a warm stereo impulse response with early reflections + decaying tail."""
    decay_sec = 0.25 + room_size * 2.75
    ir_len = max(64, int(sample_rate * decay_sec))
    t = np.linspace(0.0, 1.0, ir_len, dtype=np.float32)

    # Exponential decay envelope with a tiny fade-in to avoid clicky attacks
    env = np.exp(-6.5 * t)
    fade_in = min(int(0.008 * sample_rate), ir_len)
    if fade_in > 1:
        env[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)

    # Fixed seed keeps the room texture consistent while dragging sliders
    rng = np.random.default_rng(42)
    ir = rng.standard_normal((ir_len, channels)).astype(np.float32) * env[:, None]

    # Add a few early reflection taps for realistic room depth
    for tap_ms, gain in ((11, 0.45), (19, 0.35), (29, 0.28), (43, 0.20)):
        idx = int((tap_ms / 1000.0) * sample_rate * (0.6 + 0.6 * room_size))
        if idx < ir_len:
            ir[idx] += gain * rng.choice([-1.0, 1.0], size=channels)

    # Spectral low-pass damping (higher damping = warmer/darker tail)
    if damping > 0.01:
        freqs = np.fft.rfftfreq(ir_len, d=1.0 / sample_rate)
        cutoff = 16000.0 * ((1.0 - damping * 0.92) ** 2) + 450.0
        lp = 1.0 / np.sqrt(1.0 + (freqs / cutoff) ** 4)
        for ch in range(channels):
            spec = np.fft.rfft(ir[:, ch]) * lp
            ir[:, ch] = np.fft.irfft(spec, n=ir_len)

    # Normalize IR energy so volume stays balanced across room sizes
    energy = float(np.sqrt(np.mean(np.sum(ir ** 2, axis=0))))
    if energy > 1e-6:
        ir /= energy * 1.4

    return ir


def process(samples: np.ndarray, sample_rate: int, params: dict) -> np.ndarray:
    """
    samples: float32 array of shape (N, channels) in range -1.0 .. 1.0
    returns: processed float32 array of same shape
    """
    room_size = float(params.get("room_size", 0.55))
    damping = float(params.get("damping", 0.45))
    wet_mix = float(params.get("wet", 0.35))

    if wet_mix <= 0.001 or len(samples) == 0:
        return samples.astype(np.float32)

    n_samples, channels = samples.shape
    ir = _make_ir(sample_rate, channels, room_size, damping)

    # Fast FFT convolution (next power of 2 for speed)
    conv_len = n_samples + len(ir) - 1
    fft_len = 1 << (conv_len - 1).bit_length()

    wet = np.zeros_like(samples, dtype=np.float32)
    for ch in range(channels):
        sig_fft = np.fft.rfft(samples[:, ch], n=fft_len)
        ir_fft = np.fft.rfft(ir[:, ch], n=fft_len)
        wet[:, ch] = np.fft.irfft(sig_fft * ir_fft, n=fft_len)[:n_samples]

    out = samples * (1.0 - wet_mix) + wet * wet_mix
    return np.clip(out, -1.0, 1.0).astype(np.float32)
