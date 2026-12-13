import numpy as np
import noisereduce as nr
from scipy.io import wavfile


class NoiseFilter:
    """
    Cleans background noise and normalizes audio volume before STT processing.
    """

    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate

    def clean_audio(self, audio_data: np.ndarray, sample_rate: int = None) -> np.ndarray:
        sr = sample_rate or self.sample_rate

        # Flatten to 1D mono if needed
        if audio_data.ndim > 1:
            audio_data = audio_data.flatten()

        # Convert to float32 for processing
        audio_float = audio_data.astype(np.float32)

        # Apply stationary noise reduction
        reduced_noise = nr.reduce_noise(y=audio_float, sr=sr, prop_decrease=0.8)

        # Normalize amplitude to prevent clipping or overly quiet speech
        max_val = np.max(np.abs(reduced_noise))
        if max_val > 0:
            reduced_noise = (reduced_noise / max_val) * 0.9

        return (reduced_noise * 32767).astype(np.int16)

    def clean_file(self, input_path: str, output_path: str) -> str:
        sr, data = wavfile.read(input_path)
        cleaned = self.clean_audio(data, sr)
        wavfile.write(output_path, sr, cleaned)
        return output_path