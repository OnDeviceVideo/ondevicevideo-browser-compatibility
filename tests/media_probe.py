"""Independent FFprobe and marker checks for compatibility runs."""
from __future__ import annotations

import json
import math
import struct
import subprocess
from pathlib import Path
from typing import Any


def _run(*args: object, input_bytes: bytes | None = None) -> bytes:
    return subprocess.check_output(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", *map(str, args)],
        input=input_bytes,
    )


def inspect_media(path: Path) -> dict[str, Any]:
    doc = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ],
            text=True,
        )
    )
    streams = doc.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = [stream for stream in streams if stream.get("codec_type") == "audio"]
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "duration": float(doc["format"]["duration"]),
        "container": doc["format"].get("format_name"),
        "video": {
            "codec": video.get("codec_name") if video else None,
            "width": video.get("width") if video else None,
            "height": video.get("height") if video else None,
        },
        "audio": [stream.get("codec_name") for stream in audio],
        "audio_count": len(audio),
    }


def _gray_frame(path: Path, at_seconds: float, width: int, height: int) -> bytes:
    return _run(
        "-ss",
        f"{at_seconds:.3f}",
        "-i",
        path,
        "-frames:v",
        "1",
        "-vf",
        f"scale={width}:{height}",
        "-pix_fmt",
        "gray",
        "-f",
        "rawvideo",
        "-",
    )


def _picture_stamp(frame: bytes, width: int = 480) -> int:
    # The fixture writes five bits at x=25,69,113,157,201 and y=18.
    return sum((1 << bit) for bit in range(5) if frame[18 * width + 25 + bit * 44] > 128)


def _tone_frequency(path: Path, at_seconds: float) -> float | None:
    raw = _run(
        "-ss",
        f"{at_seconds:.3f}",
        "-i",
        path,
        "-map",
        "0:a:0",
        "-t",
        "0.12",
        "-ac",
        "1",
        "-ar",
        "48000",
        "-f",
        "f32le",
        "-",
    )
    if len(raw) < 1024:
        return None
    values = struct.unpack("<" + "f" * (len(raw) // 4), raw[: len(raw) - len(raw) % 4])
    sample_rate = 48000.0
    best_frequency = None
    best_power = -1.0
    # The fixture uses 320 + n*40 Hz. Goertzel avoids a third-party numeric dependency.
    for frequency in range(240, 1401, 20):
        omega = 2.0 * math.pi * frequency / sample_rate
        coeff = 2.0 * math.cos(omega)
        prev = 0.0
        prev2 = 0.0
        for index, value in enumerate(values):
            window = 0.5 - 0.5 * math.cos(2.0 * math.pi * index / max(1, len(values) - 1))
            current = value * window + coeff * prev - prev2
            prev2, prev = prev, current
        power = prev2 * prev2 + prev * prev - coeff * prev * prev2
        if power > best_power:
            best_power = power
            best_frequency = float(frequency)
    return best_frequency


def verify_trim_markers(path: Path, source_start: float, expected_duration: float) -> dict[str, Any]:
    meta = inspect_media(path)
    errors: list[str] = []
    if abs(meta["duration"] - expected_duration) >= 0.2:
        errors.append(f"duration {meta['duration']:.3f}s != {expected_duration:.3f}s")
    if (meta["video"]["width"], meta["video"]["height"]) != (480, 270):
        errors.append(f"dimensions {meta['video']['width']}x{meta['video']['height']} != 480x270")
    if meta["video"]["codec"] != "h264":
        errors.append(f"video codec {meta['video']['codec']} != h264")
    if meta["audio"] != ["aac"]:
        errors.append(f"audio streams {meta['audio']} != ['aac']")

    markers: list[dict[str, Any]] = []
    for at_seconds in (0.2, expected_duration / 2.0, expected_duration - 0.3):
        expected_second = math.floor(source_start + at_seconds)
        frame = _gray_frame(path, at_seconds, 480, 270)
        stamp = _picture_stamp(frame)
        frequency = _tone_frequency(path, at_seconds)
        entry = {
            "output_s": round(at_seconds, 3),
            "picture_second": stamp,
            "tone_hz": frequency,
            "source_second": expected_second,
        }
        markers.append(entry)
        if stamp != expected_second:
            errors.append(f"picture marker at {at_seconds:.3f}s: {stamp} != {expected_second}")
        if frequency is not None and abs(frequency - (320 + expected_second * 40)) > 25:
            errors.append(f"tone at {at_seconds:.3f}s: {frequency} Hz")

    return {"pass": not errors, "errors": errors, "media": meta, "markers": markers}
