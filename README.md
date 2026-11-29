Audio Editor — Gunmetal MK-IIA lightweight, modular, multi-tab desktop audio editor built in Python. It features a 100% procedural Gunmetal & Amber hardware interface (zero external image sprites), a frosted-glass menu bar, live microphone recording with real-time waveform painting, and a drop-in VST-style Python FX plugin host.FeaturesPure-Python Hardware UI: Brushed gunmetal faceplate, recessed button bays, tactile matte rubber pads with amber/crimson LED indicators, and a frosted-glass top menu bar with translucent dropdowns.Live Microphone Recording: Hit Rec (or R) to open a new tab and watch the waveform paint live from left to right while the VU meter tracks your input level.Multi-Tab Workflow & Cross-File Clipboard: Open multiple audio files at once, switch tabs seamlessly, and copy/cut/paste selections across different files—or paste a clip straight into a brand-new tab.Interactive Waveform & Gain Knob: Drag selection handles, zoom into sample-level detail, and adjust selection volume live (0%–200%) using the on-canvas gain knob.Math-Accurate Metering: Left-hand dBFS waveform axis and a right-hand segmented dBFS VU meter with peak hold.48 kHz RAM Playback: Instant, glitch-free looping playback via pygame with soft-clipping headroom (-1 dB ceiling).Drop-In FX Plugin Host: Add custom .py DSP scripts to ./plugins/ and audition them in real time with live sliders, bypass toggle, and non-destructive preview before printing to your selection. Includes a Fade In / Fade Out plugin out of the box.RequirementsPython 3.10+System libraries (Linux / Debian / Ubuntu / Crostini):python3-tk (Tkinter GUI toolkit)libportaudio2 (required for microphone recording)ffmpeg (required by pydub for MP3, FLAC, OGG, and M4A support)Python packages: numpy, pygame, pydub, sounddeviceInstallation & Running1. Clone the repositorygit clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
2. Install system dependencies (Linux / Debian / Ubuntu)sudo apt update
sudo apt install -y python3-tk libportaudio2 ffmpeg
(On macOS, install via Homebrew: brew install portaudio ffmpeg. On Windows, sounddevice bundles PortAudio automatically; install ffmpeg and add it to your PATH for non-WAV formats.)3. Install Python dependenciespip install numpy pygame pydub sounddevice
(If your Linux distro warns about an "externally managed environment", use a virtual environment or add --break-system-packages.)4. Run the editorpython3 main.py
Project Structureaudio_editor/
├── main.py            # Entry point, window, tabs, waveform canvas, playback, bindings
├── config.py          # Gunmetal & amber theme palette, constants, audio/dB math helpers
├── ui_widgets.py      # Procedural RubberButton, FrostedMenuBar, DbAxis, VUMeter
├── audio_doc.py       # Per-tab audio state, 48 kHz RAM buffer, undo/redo history
├── recorder.py        # Non-blocking background microphone recorder (sounddevice)
├── fx_host.py         # Plugin folder scanner and live FX Rack popup dialog
└── plugins/           # Drop-in Python FX plugins
    └── fade_in_out.py # Built-in Fade In / Fade Out plugin
Controls & ShortcutsShortcut / ActionFunctionCtrl+OOpen audio file(s) (WAV, MP3, OGG, FLAC, M4A, AAC)R or Rec buttonStart / Stop live microphone recording into a new tabSpacePlay / Stop (or finish recording)HomeJump to start of selection / trackCtrl+S / Ctrl+Shift+SSave / Save AsCtrl+Z / Ctrl+YUndo / Redo (up to 25 steps per tab)Ctrl+C / Ctrl+X / Ctrl+VCopy / Cut / Paste at cursorCtrl+Shift+VPaste clipboard as a new tabCtrl+K / DelCrop to selection / Delete selectionCtrl+ASelect allCtrl+WClose current tabCtrl+Tab / Ctrl+1..9Switch between open tabsMouse Wheel or + / - / 0Zoom in / Zoom out / Fit to windowShift + Wheel or Right-Click DragPan left / rightDrag on-canvas knob / Double-click knobAdjust selection gain live / Reset to 100%F11 / EscToggle / Exit fullscreenWriting Custom FX PluginsAny .py file dropped into the plugins/ folder (that doesn't start with _) is automatically detected when you launch the app or click FX → Rescan Plugins Folder.A plugin only needs NAME, PARAMS, and a process(samples, sample_rate, params) function operating on a float32 NumPy array in the range [-1.0, 1.0]:import numpy as np

NAME = "Simple Gain"

PARAMS = [
    {"name": "gain", "label": "Gain", "min": 0.0, "max": 2.0, "default": 1.0, "step": 0.05},
]

def process(samples: np.ndarray, sample_rate: int, params: dict) -> np.ndarray:
    return samples * float(params.get("gain", 1.0))
