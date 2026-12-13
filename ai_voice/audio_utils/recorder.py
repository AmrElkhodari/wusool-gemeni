import os
from collections import deque
from typing import Optional
import numpy as np
import sounddevice as sd
from scipy.io import wavfile
from ai_voice.audio_utils.noise_filter import NoiseFilter


def find_best_mic_index() -> Optional[int]:
    """Finds the real built-in WASAPI microphone index on Windows."""
    devices = sd.query_devices()
    for idx, dev in enumerate(devices):
        name = dev["name"].lower()
        if dev["max_input_channels"] > 0 and "microphone array" in name and "wasapi" in name:
            return idx
    for idx, dev in enumerate(devices):
        name = dev["name"].lower()
        if dev["max_input_channels"] > 0 and any(k in name for k in ["microphone array", "realtek", "mic"]):
            if "mapper" not in name and "primary" not in name:
                return idx
    default_in = sd.default.device[0]
    return default_in if default_in is not None and default_in >= 0 else None


class AutoAudioRecorder:
    """
    Low-latency hands-free voice activity recorder for children.
    Uses device 12 (Windows WASAPI Microphone Array) + 30ms frames + pre-speech ring buffer
    for crystal-clear, WhatsApp-fast recording.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        silence_threshold: float = 0.004,
        silence_duration: float = 0.85,
        max_duration: float = 12.0,
        device_index: Optional[int] = 12,
    ):
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration
        self.max_duration = max_duration
        self.device_index = device_index
        self.noise_filter = NoiseFilter(sample_rate=sample_rate)

    def _open_stream(self):
        try:
            return sd.InputStream(
                device=self.device_index,
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
            )
        except Exception:
            fallback_idx = find_best_mic_index()
            return sd.InputStream(
                device=fallback_idx,
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
            )

    def record(self, output_path: str = "temp_input.wav", apply_noise_filter: bool = False) -> str:
        print("Listening... (Speak now)")
        chunk_duration = 0.03  # 30ms ultra-fast frames
        chunk_samples = int(self.sample_rate * chunk_duration)

        # Keep 300ms of audio before speech triggers so first word is never clipped
        pre_buffer = deque(maxlen=int(0.3 / chunk_duration))
        recorded_chunks = []
        speech_started = False
        silent_chunks = 0
        max_rms_seen = 0.0
        max_silent_chunks = int(self.silence_duration / chunk_duration)
        max_total_chunks = int(self.max_duration / chunk_duration)

        with self._open_stream() as stream:
            for _ in range(max_total_chunks):
                chunk, _ = stream.read(chunk_samples)
                rms = float(np.sqrt(np.mean(chunk ** 2)))
                if rms > max_rms_seen:
                    max_rms_seen = rms

                if rms > self.silence_threshold:
                    if not speech_started:
                        print("Speech detected, recording...")
                        speech_started = True
                        recorded_chunks.extend(pre_buffer)
                    silent_chunks = 0
                    recorded_chunks.append(chunk.copy())
                elif speech_started:
                    recorded_chunks.append(chunk.copy())
                    silent_chunks += 1
                    if silent_chunks >= max_silent_chunks:
                        print("Silence detected, stopping recording.")
                        break
                else:
                    pre_buffer.append(chunk.copy())

        if not recorded_chunks:
            print(f"No speech detected (max mic level: {max_rms_seen:.4f}, threshold: {self.silence_threshold}).")
            return ""

        full_audio = np.concatenate(recorded_chunks, axis=0).flatten()

        if apply_noise_filter:
            processed_audio = self.noise_filter.clean_audio(full_audio, self.sample_rate)
        else:
            processed_audio = np.clip(full_audio * 32767, -32768, 32767).astype(np.int16)

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        wavfile.write(output_path, self.sample_rate, processed_audio)
        return output_path


if __name__ == "__main__":
    recorder = AutoAudioRecorder()
    saved_file = recorder.record("test_mic.wav")
    if saved_file:
        print(f"Saved fast recording to: {saved_file}")