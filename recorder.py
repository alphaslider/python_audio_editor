import threading
import numpy as np

from config import MIXER_RATE

try:
    import sounddevice as sd
except ImportError:
    sd = None


class AudioRecorder:
    """Non-blocking microphone recorder that streams float32 chunks for live drawing."""

    def __init__(self, sample_rate: int = MIXER_RATE, channels: int = 1):
        self.sample_rate = sample_rate
        self.channels = channels
        self.is_recording = False
        self._lock = threading.Lock()
        self._chunks: list[np.ndarray] = []
        self._stream = None
        self.live_peak = 0.0

    def start(self):
        if sd is None:
            raise RuntimeError(
                "The 'sounddevice' library is not installed.\n\n"
                "Run in terminal:\n"
                "  sudo apt install libportaudio2\n"
                "  pip install sounddevice"
            )
        if self.is_recording:
            return
        with self._lock:
            self._chunks.clear()
            self.live_peak = 0.0

        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="float32",
            blocksize=1024,
            callback=self._callback,
        )
        self._stream.start()
        self.is_recording = True

    def _callback(self, indata, frames, time_info, status):
        chunk = indata.copy()
        peak = float(np.max(np.abs(chunk))) if len(chunk) else 0.0
        with self._lock:
            self._chunks.append(chunk)
            self.live_peak = peak

    def drain_new_mono(self) -> np.ndarray | None:
        """Pop any newly recorded audio as a 1D float32 mono array."""
        with self._lock:
            if not self._chunks:
                return None
            data = np.concatenate(self._chunks, axis=0)
            self._chunks.clear()
        return data[:, 0] if data.ndim > 1 else data

    def stop(self):
        if not self.is_recording:
            return
        self.is_recording = False
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self.live_peak = 0.0
