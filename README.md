# Audio Editor — Gunmetal MK-II

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![GUI](https://img.shields.io/badge/UI-Tkinter%20Procedural-orange)
![Audio](https://img.shields.io/badge/Audio-48kHz%20RAM%20Playback-brightgreen)

A lightweight, modular, multi-tab desktop audio editor built in Python. It features a 100% procedural **Gunmetal & Amber** hardware interface (no external image sprites), a frosted-glass menu bar, live microphone recording with real-time waveform painting, and a drop-in Python FX plugin host.

## Features

- **Pure-Python Hardware UI:** Brushed gunmetal faceplate, recessed button bays, tactile matte rubber pads with amber/crimson LEDs, and a frosted-glass menu bar with translucent dropdowns.
- **Live Microphone Recording:** Press **Rec** (or `R`) to open a new tab and watch the waveform paint live from left to right while the VU meter tracks your input level.
- **Multi-Tab Workflow & Cross-File Clipboard:** Open multiple audio files at once and copy, cut, or paste selections across different tabs—or paste straight into a new tab.
- **Interactive Waveform & Gain Knob:** Drag selection handles, zoom down to sample level, and adjust selection volume live (`0%`–`200%`) with the on-canvas gain knob.
- **Math-Accurate Metering:** Left-hand `dBFS` waveform axis and a right-hand segmented `dBFS` VU meter with peak hold.
- **48 kHz RAM Playback:** Instant looping playback via `pygame` with soft-clipping headroom (`-1 dB` ceiling).
- **Drop-In FX Plugin Host:** Drop `.py` DSP scripts into `./plugins/` and audition them in real time with live sliders and a bypass toggle before printing to your selection. Includes a **Fade In / Fade Out** plugin.

## Requirements

- **Python 3.10+**
- **System libraries (Linux / Debian / Ubuntu / Crostini):**
  - `python3-tk` — Tkinter GUI toolkit
  - `libportaudio2` — required by `sounddevice` for microphone recording
  - `ffmpeg` — required by `pydub` for MP3, FLAC, OGG, and M4A support
- **Python packages:** `numpy`, `pygame`, `pydub`, `sounddevice`

## Installation & Running

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
```

### 2. Install system dependencies

**Linux (Debian / Ubuntu / Crostini):**

```bash
sudo apt update
sudo apt install -y python3-tk libportaudio2 ffmpeg
```

**macOS (Homebrew):**

```bash
brew install portaudio ffmpeg
```

> **Windows:** `sounddevice` bundles PortAudio automatically. Install `ffmpeg` and add it to your `PATH` for non-WAV formats.

### 3. Install Python dependencies

```bash
pip install numpy pygame pydub sounddevice
```

> If Linux reports an *"externally managed environment"* error, use a virtual environment (`python3 -m venv .venv && source .venv/bin/activate`) or add `--break-system-packages`.

### 4. Run the app

```bash
python3 main.py
```

## Project Structure

```text
audio_editor/
├── main.py            # Entry point, window, tabs, waveform canvas, playback, bindings
├── config.py          # Gunmetal & amber theme palette, constants, audio/dB math helpers
├── ui_widgets.py      # Procedural RubberButton, FrostedMenuBar, DbAxis, VUMeter
├── audio_doc.py       # Per-tab audio state, 48 kHz RAM buffer, undo/redo history
├── recorder.py        # Non-blocking background microphone recorder (sounddevice)
├── fx_host.py         # Plugin folder scanner and live FX Rack popup dialog
└── plugins/           # Drop-in Python FX plugins
    └── fade_in_out.py # Built-in Fade In / Fade Out plugin
```

## Controls & Shortcuts

| Shortcut / Action | Function |
| :--- | :--- |
| `Ctrl+O` | Open audio file(s) (`WAV`, `MP3`, `OGG`, `FLAC`, `M4A`, `AAC`) |
| `R` or **Rec** button | Start / Stop live microphone recording into a new tab |
| `Space` | Play / Stop (or finish recording) |
| `Home` | Jump to start of selection / track |
| `Ctrl+S` / `Ctrl+Shift+S` | Save / Save As |
| `Ctrl+Z` / `Ctrl+Y` | Undo / Redo (up to 25 steps per tab) |
| `Ctrl+C` / `Ctrl+X` / `Ctrl+V` | Copy / Cut / Paste at cursor |
| `Ctrl+Shift+V` | Paste clipboard as a new tab |
| `Ctrl+K` / `Del` | Crop to selection / Delete selection |
| `Ctrl+A` | Select all |
| `Ctrl+W` | Close current tab |
| `Ctrl+Tab` / `Ctrl+1..9` | Switch between open tabs |
| `Mouse Wheel` or `+` / `-` / `0` | Zoom in / Zoom out / Fit to window |
| `Shift + Wheel` or Right-Click Drag | Pan left / right |
| Drag knob / Double-click knob | Adjust selection gain live / Reset to `100%` |
| `F11` / `Esc` | Toggle / Exit fullscreen |

## Writing Custom FX Plugins

Drop any `.py` file into the `plugins/` folder (as long as the filename doesn't start with `_`) and click **FX → Rescan Plugins Folder** (or restart the app).

Every plugin defines `NAME`, `PARAMS`, and a `process(samples, sample_rate, params)` function working on a `float32` NumPy array in `[-1.0, 1.0]`:

```python
import numpy as np

NAME = "Simple Gain"

PARAMS = [
    {"name": "gain", "label": "Gain", "min": 0.0, "max": 2.0, "default": 1.0, "step": 0.05},
]


def process(samples: np.ndarray, sample_rate: int, params: dict) -> np.ndarray:
    return samples * float(params.get("gain", 1.0))
```
