import numpy as np

NAME = "Fade In / Fade Out"

PARAMS = [
    {
        "name": "fade_in",
        "label": "Fade In (% of selection)",
        "min": 0.0,
        "max": 100.0,
        "default": 15.0,
        "step": 1.0,
    },
    {
        "name": "fade_out",
        "label": "Fade Out (% of selection)",
        "min": 0.0,
        "max": 100.0,
        "default": 15.0,
        "step": 1.0,
    },
    {
        "name": "curve",
        "label": "Curve (0.3=Fast, 1.0=Linear, 3.0=Smooth)",
        "min": 0.25,
        "max": 4.0,
        "default": 1.0,
        "step": 0.05,
    },
]


def process(samples: np.ndarray, sample_rate: int, params: dict) -> np.ndarray:
    n = len(samples)
    if n == 0:
        return samples

    fade_in_pct = float(params.get("fade_in", 15.0))
    fade_out_pct = float(params.get("fade_out", 15.0))
    curve = max(0.05, float(params.get("curve", 1.0)))

    env = np.ones(n, dtype=np.float32)

    in_len = max(0, min(n, int(round(n * (fade_in_pct / 100.0)))))
    if in_len > 0:
        env[:in_len] *= np.linspace(0.0, 1.0, in_len, dtype=np.float32) ** curve

    out_len = max(0, min(n, int(round(n * (fade_out_pct / 100.0)))))
    if out_len > 0:
        env[n - out_len :] *= np.linspace(1.0, 0.0, out_len, dtype=np.float32) ** curve

    if samples.ndim == 2:
        return samples * env[:, np.newaxis]
    return samples * env
