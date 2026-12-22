"""WAV feature extraction and optional local acoustic-call template matching.

The default implementation extracts compact MFCC and spectral features using
the Python standard library. Species identification is only enabled when a
local, documented feature-template JSON library is configured; no call labels
or distress claims are fabricated.
"""

from __future__ import annotations

import json
import math
import os
import struct
import wave
from io import BytesIO
from pathlib import Path
from typing import Any


class AcousticLibraryUnavailable(RuntimeError):
    """Raised when a configured acoustic model/library cannot be used."""


def _fft(values: list[float]) -> list[complex]:
    size = len(values)
    if size == 0 or size & (size - 1):
        raise ValueError("FFT input length must be a non-zero power of two.")
    output = [complex(value, 0) for value in values]
    reversed_index = 0
    for index in range(1, size):
        bit = size >> 1
        while reversed_index & bit:
            reversed_index ^= bit
            bit >>= 1
        reversed_index ^= bit
        if index < reversed_index:
            output[index], output[reversed_index] = output[reversed_index], output[index]

    length = 2
    while length <= size:
        angle = -2 * math.pi / length
        root = complex(math.cos(angle), math.sin(angle))
        for start in range(0, size, length):
            factor = 1 + 0j
            half = length // 2
            for offset in range(half):
                even = output[start + offset]
                odd = factor * output[start + offset + half]
                output[start + offset] = even + odd
                output[start + offset + half] = even - odd
                factor *= root
        length *= 2
    return output


def _hz_to_mel(frequency: float) -> float:
    return 2595.0 * math.log10(1.0 + frequency / 700.0)


def _mel_to_hz(mel: float) -> float:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def _cosine_similarity(first: list[float], second: list[float]) -> float:
    if len(first) != len(second) or not first:
        return 0.0
    dot = sum(left * right for left, right in zip(first, second))
    first_norm = math.sqrt(sum(value * value for value in first))
    second_norm = math.sqrt(sum(value * value for value in second))
    if first_norm == 0 or second_norm == 0:
        return 0.0
    return max(0.0, min(1.0, (dot / (first_norm * second_norm) + 1.0) / 2.0))


class AcousticProcessor:
    """Extract MFCC/spectral features and optionally match known call templates."""

    def __init__(
        self,
        library_path: str | Path | None = None,
        max_duration_seconds: int = 30,
        frame_duration_ms: int = 25,
        hop_duration_ms: int = 10,
        mel_filter_count: int = 26,
        coefficient_count: int = 13,
    ) -> None:
        configured_path = library_path or os.getenv("WILDTRACE_ACOUSTIC_LIBRARY")
        self.library_path = Path(configured_path) if configured_path else None
        self.max_duration_seconds = max_duration_seconds
        self.frame_duration_ms = frame_duration_ms
        self.hop_duration_ms = hop_duration_ms
        self.mel_filter_count = mel_filter_count
        self.coefficient_count = coefficient_count

    @staticmethod
    def _filter_noise(samples: list[float], sample_rate: int) -> tuple[list[float], float]:
        """Apply a low-frequency wind rumble filter and conservative RMS gate."""
        cutoff_hz = 80.0
        alpha = math.exp(-2 * math.pi * cutoff_hz / sample_rate)
        filtered = []
        previous_input = 0.0
        previous_output = 0.0
        for value in samples:
            output = alpha * (previous_output + value - previous_input)
            filtered.append(output)
            previous_input = value
            previous_output = output

        block_size = max(1, round(sample_rate * 0.01))
        block_levels = [
            math.sqrt(
                sum(value * value for value in filtered[start : start + block_size])
                / len(filtered[start : start + block_size])
            )
            for start in range(0, len(filtered), block_size)
        ]
        ordered_levels = sorted(block_levels)
        noise_floor = ordered_levels[max(0, len(ordered_levels) // 5 - 1)]
        gate = min(0.03, max(0.002, noise_floor * 1.8))
        cleaned = list(filtered)
        for block_index, level in enumerate(block_levels):
            if level < gate:
                start = block_index * block_size
                cleaned[start : start + block_size] = [0.0] * len(
                    cleaned[start : start + block_size]
                )
        return cleaned, gate

    def _read_wav(self, audio_bytes: bytes) -> tuple[list[float], int]:
        try:
            with wave.open(BytesIO(audio_bytes), "rb") as audio_file:
                channels = audio_file.getnchannels()
                sample_width = audio_file.getsampwidth()
                sample_rate = audio_file.getframerate()
                frame_count = audio_file.getnframes()
                if sample_rate < 1000:
                    raise ValueError("The WAV sample rate must be at least 1000 Hz.")
                if frame_count / sample_rate > self.max_duration_seconds:
                    raise ValueError(
                        f"Audio duration cannot exceed {self.max_duration_seconds} seconds."
                    )
                raw = audio_file.readframes(frame_count)
        except (wave.Error, EOFError) as error:
            raise ValueError("Upload an uncompressed PCM WAV file.") from error

        if channels < 1 or sample_rate < 1000 or sample_width not in (1, 2, 3, 4):
            raise ValueError("The WAV file has unsupported channel, rate, or sample-width settings.")
        values: list[float] = []
        bytes_per_frame = channels * sample_width
        for frame_start in range(0, len(raw), bytes_per_frame):
            channel_values = []
            for channel in range(channels):
                offset = frame_start + channel * sample_width
                sample = raw[offset : offset + sample_width]
                if len(sample) != sample_width:
                    continue
                if sample_width == 1:
                    number = (sample[0] - 128) / 128.0
                elif sample_width == 2:
                    number = struct.unpack("<h", sample)[0] / 32768.0
                elif sample_width == 3:
                    integer = int.from_bytes(sample, "little", signed=False)
                    if integer & 0x800000:
                        integer -= 1 << 24
                    number = integer / 8388608.0
                else:
                    number = struct.unpack("<i", sample)[0] / 2147483648.0
                channel_values.append(number)
            if channel_values:
                values.append(sum(channel_values) / len(channel_values))
        if not values:
            raise ValueError("The WAV file contains no audio samples.")
        return values, sample_rate

    def _mel_filters(self, sample_rate: int, fft_size: int) -> list[list[float]]:
        low_mel = _hz_to_mel(40.0)
        high_mel = _hz_to_mel(sample_rate / 2)
        mel_points = [
            low_mel + (high_mel - low_mel) * index / (self.mel_filter_count + 1)
            for index in range(self.mel_filter_count + 2)
        ]
        bins = [
            max(0, min(fft_size // 2, int(_mel_to_hz(point) * fft_size / sample_rate)))
            for point in mel_points
        ]
        filters = []
        for filter_index in range(self.mel_filter_count):
            left, center, right = bins[filter_index : filter_index + 3]
            row = [0.0] * (fft_size // 2 + 1)
            for bin_index in range(left, center):
                if center > left:
                    row[bin_index] = (bin_index - left) / (center - left)
            for bin_index in range(center, right):
                if right > center:
                    row[bin_index] = (right - bin_index) / (right - center)
            filters.append(row)
        return filters

    def _features(self, samples: list[float], sample_rate: int) -> dict[str, Any]:
        frame_size = max(64, round(sample_rate * self.frame_duration_ms / 1000))
        hop_size = max(1, round(sample_rate * self.hop_duration_ms / 1000))
        fft_size = 1 << (frame_size - 1).bit_length()
        filters = self._mel_filters(sample_rate, fft_size)
        mel_frames: list[list[float]] = []
        spectral_centroids: list[float] = []
        spectral_flatness: list[float] = []
        rms_values: list[float] = []
        zero_crossings: list[float] = []
        spectrogram: list[list[float]] = []

        for start in range(0, max(1, len(samples) - frame_size + 1), hop_size):
            frame = samples[start : start + frame_size]
            if len(frame) < frame_size:
                frame = frame + [0.0] * (frame_size - len(frame))
            windowed = [
                value * (0.5 - 0.5 * math.cos(2 * math.pi * index / (frame_size - 1)))
                for index, value in enumerate(frame)
            ]
            padded = windowed + [0.0] * (fft_size - len(windowed))
            spectrum = [abs(value) for value in _fft(padded)[: fft_size // 2 + 1]]
            power = [value * value for value in spectrum]
            frame_rms = math.sqrt(sum(value * value for value in frame) / len(frame))
            rms_values.append(frame_rms)
            zero_crossings.append(
                sum(
                    1
                    for first, second in zip(frame, frame[1:])
                    if (first < 0 <= second) or (second < 0 <= first)
                )
                / max(1, len(frame) - 1)
            )
            spectral_centroids.append(
                sum(index * sample_rate / fft_size * magnitude for index, magnitude in enumerate(spectrum))
                / max(sum(spectrum), 1e-12)
            )
            nonzero_power = [value for value in power if value > 1e-12]
            spectral_flatness.append(
                math.exp(sum(math.log(value) for value in nonzero_power) / len(nonzero_power))
                / max(sum(nonzero_power) / max(1, len(power)), 1e-12)
                if nonzero_power
                else 0.0
            )
            energies = [
                max(1e-12, sum(value * weight for value, weight in zip(power, filter_row)))
                for filter_row in filters
            ]
            logs = [math.log(value) for value in energies]
            coefficients = [
                sum(
                    logs[index] * math.cos(math.pi * coefficient * (index + 0.5) / len(logs))
                    for index in range(len(logs))
                )
                * math.sqrt(2 / len(logs))
                for coefficient in range(self.coefficient_count)
            ]
            mel_frames.append(coefficients)
            if len(spectrogram) < 80:
                stride = max(1, len(power) // 100)
                spectrogram.append([math.log10(value + 1e-12) for value in power[::stride][:100]])

        if not mel_frames:
            raise ValueError("The WAV file is too short to analyze.")
        mfcc = [
            sum(frame[index] for frame in mel_frames) / len(mel_frames)
            for index in range(self.coefficient_count)
        ]
        rms_peak = max(rms_values, default=0.0)
        rms_mean = sum(rms_values) / len(rms_values)
        active_frame_fraction = (
            sum(value >= max(0.015, rms_mean * 1.8) for value in rms_values)
            / len(rms_values)
        )
        flatness_mean = sum(spectral_flatness) / len(spectral_flatness)
        distress_score = max(
            0.0,
            min(1.0, 0.55 * active_frame_fraction + 0.45 * flatness_mean),
        )
        return {
            "mfcc": mfcc,
            "spectral_centroid_hz": sum(spectral_centroids) / len(spectral_centroids),
            "spectral_flatness": flatness_mean,
            "zero_crossing_rate": sum(zero_crossings) / len(zero_crossings),
            "rms_mean": rms_mean,
            "rms_peak": rms_peak,
            "frame_count": len(mel_frames),
            "spectrogram": spectrogram,
            "distress_candidate_score": distress_score,
        }

    def _match_call(self, mfcc: list[float]) -> dict[str, Any]:
        if not self.library_path or not self.library_path.is_file():
            return {
                "species_call": None,
                "confidence": None,
                "library_status": "unavailable",
            }
        try:
            with self.library_path.open("r", encoding="utf-8") as library_file:
                library = json.load(library_file)
        except (OSError, json.JSONDecodeError) as error:
            raise AcousticLibraryUnavailable("The configured acoustic library is invalid.") from error
        if not isinstance(library, dict):
            raise AcousticLibraryUnavailable("The acoustic library must be a JSON object of call prototypes.")

        matches = []
        for call_name, prototype in library.items():
            if not isinstance(prototype, list) or not all(
                isinstance(value, (int, float)) for value in prototype
            ):
                raise AcousticLibraryUnavailable(
                    f"Acoustic prototype '{call_name}' must be an MFCC feature array."
                )
            matches.append((call_name, _cosine_similarity(mfcc, prototype)))
        if not matches:
            return {"species_call": None, "confidence": None, "library_status": "empty"}
        call_name, confidence = max(matches, key=lambda match: match[1])
        return {
            "species_call": call_name if confidence >= 0.8 else None,
            "confidence": confidence,
            "library_status": "ready",
        }

    def analyze(
        self,
        audio_bytes: bytes,
        x: float | None = None,
        y: float | None = None,
    ) -> dict[str, Any]:
        if not audio_bytes:
            raise ValueError("The uploaded audio is empty.")
        samples, sample_rate = self._read_wav(audio_bytes)
        samples, gate_threshold = self._filter_noise(samples, sample_rate)
        features = self._features(samples, sample_rate)
        call_match = self._match_call(features["mfcc"])
        features.update(call_match)
        features.update(
            {
                "sample_rate_hz": sample_rate,
                "duration_seconds": len(samples) / sample_rate,
                "noise_gate_rms_threshold": gate_threshold,
                "noise_filter": (
                    "80 Hz high-pass and adaptive RMS gate; rain/fire-crackle "
                    "classification is not validated."
                ),
                "x": x,
                "y": y,
                "distress_call_status": "unvalidated_candidate",
            }
        )
        return features
