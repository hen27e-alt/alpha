"""R-7: Music Composer — procedural background music via FFmpeg sine synthesis."""
from __future__ import annotations
import logging, shutil, subprocess, tempfile
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("alpha.music")

GENRES = {
    "ambient":       {"tempo": 60,  "root": 220.0, "scale": "pentatonic", "layers": 3, "reverb": 0.7},
    "podcast":       {"tempo": 90,  "root": 261.6, "scale": "major",      "layers": 2, "reverb": 0.3},
    "drama":         {"tempo": 72,  "root": 246.9, "scale": "minor",      "layers": 4, "reverb": 0.6},
    "news":          {"tempo": 120, "root": 293.7, "scale": "major",      "layers": 2, "reverb": 0.1},
    "meditation":    {"tempo": 50,  "root": 174.6, "scale": "pentatonic", "layers": 3, "reverb": 0.9},
    "advertisement": {"tempo": 130, "root": 329.6, "scale": "major",      "layers": 2, "reverb": 0.2},
}

SCALES = {
    "major":      [0, 2, 4, 5, 7, 9, 11],
    "minor":      [0, 2, 3, 5, 7, 8, 10],
    "pentatonic": [0, 2, 4, 7, 9],
    "blues":      [0, 3, 5, 6, 7, 10],
}


class FFmpegUnavailable(RuntimeError):
    pass


def _require_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise FFmpegUnavailable("FFmpeg not found.")


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg error: {r.stderr.decode()[:300]}")


def _freq(root: float, semitone: int) -> float:
    return root * (2 ** (semitone / 12))


def compose(
    duration_seconds: float,
    genre: str = "ambient",
    volume_db: float = -20.0,
    fade_in_s: float = 2.0,
    fade_out_s: float = 3.0,
) -> bytes:
    _require_ffmpeg()
    cfg = GENRES.get(genre, GENRES["ambient"])
    root = cfg["root"]
    scale_intervals = SCALES[cfg["scale"]]
    layers = cfg["layers"]
    reverb_wet = cfg["reverb"]

    freqs = [_freq(root, scale_intervals[i % len(scale_intervals)]) for i in range(layers * 4)]

    with tempfile.TemporaryDirectory(prefix="alpha-music-") as folder:
        fp = Path(folder)
        layer_files = []

        for i, freq in enumerate(freqs[:layers]):
            out = fp / f"layer_{i}.wav"
            vol = max(0.05, 0.3 - i * 0.05)
            af_chain = f"volume={vol}"
            if fade_in_s > 0:
                af_chain += f",afade=t=in:st=0:d={fade_in_s}"
            if fade_out_s > 0:
                af_chain += f",afade=t=out:st={max(0, duration_seconds - fade_out_s)}:d={fade_out_s}"
            _run([
                "ffmpeg", "-y",
                "-f", "lavfi",
                "-i", f"sine=frequency={freq:.2f}:duration={duration_seconds}",
                "-af", af_chain,
                "-ar", "44100", "-ac", "2",
                str(out),
            ])
            layer_files.append(str(out))

        mixed = fp / "mixed.wav"
        inputs = []
        for f in layer_files:
            inputs += ["-i", f]
        mix_filter = f"amix=inputs={len(layer_files)}:duration=longest:normalize=0"
        _run(["ffmpeg", "-y"] + inputs + ["-filter_complex", mix_filter, str(mixed)])

        final = fp / "final.mp3"
        af_final = f"volume={volume_db}dB"
        if reverb_wet > 0.2:
            delay = int(60 + reverb_wet * 100)
            decay = round(reverb_wet * 0.4, 2)
            af_final = f"aecho=0.8:{1 - reverb_wet}:{delay}:{decay}," + af_final
        _run([
            "ffmpeg", "-y", "-i", str(mixed),
            "-af", af_final,
            "-b:a", "128k",
            str(final),
        ])
        return final.read_bytes()


def list_genres() -> list[dict]:
    return [
        {"genre": k, "tempo": v["tempo"], "scale": v["scale"], "layers": v["layers"]}
        for k, v in GENRES.items()
    ]
