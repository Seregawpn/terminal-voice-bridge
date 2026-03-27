from __future__ import annotations

import io
import threading
import wave

import numpy as np
import sounddevice as sd


class AudioCaptureController:
    def __init__(self, *, sample_rate: int = 16000, channels: int = 1, dtype: str = "int16") -> None:
        self.sample_rate = sample_rate
        self.channels = channels
        self.dtype = dtype
        self._stream = None
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._recording = False

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    def start(self) -> None:
        with self._lock:
            if self._recording:
                return
            self._chunks = []
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype=self.dtype,
                callback=self._callback,
            )
            self._stream.start()
            self._recording = True

    def stop(self) -> bytes:
        with self._lock:
            if not self._recording:
                return b""
            stream = self._stream
            self._stream = None
            self._recording = False
        assert stream is not None
        stream.stop()
        stream.close()
        return self._chunks_to_wav_bytes()

    def _callback(self, indata, frames, time_info, status) -> None:
        _ = frames, time_info, status
        self._chunks.append(indata.copy())

    def _chunks_to_wav_bytes(self) -> bytes:
        if not self._chunks:
            return b""
        audio = np.concatenate(self._chunks, axis=0)
        raw = audio.astype(np.int16).tobytes()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            wav_file.setnchannels(self.channels)
            wav_file.setsampwidth(2)
            wav_file.setframerate(self.sample_rate)
            wav_file.writeframes(raw)
        return buf.getvalue()
