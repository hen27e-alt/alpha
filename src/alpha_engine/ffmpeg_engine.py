"""FFmpeg engine — audio/video processing, conversion, extraction and analysis."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

_FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
_FFPROBE = shutil.which("ffprobe") or "ffprobe"


class FFmpegUnavailable(RuntimeError):
    """Raised when FFmpeg is not installed or not in PATH."""


class FFmpegError(RuntimeError):
    """Raised when an FFmpeg operation fails."""


def _require_ffmpeg() -> None:
    if not shutil.which("ffmpeg"):
        raise FFmpegUnavailable(
            "FFmpeg not found. Install it and ensure it is in PATH. "
            "Windows: winget install Gyan.FFmpeg | Linux: apt install ffmpeg"
        )


def _run(args: list[str], input_data: bytes | None = None, timeout: int = 300) -> bytes:
    result = subprocess.run(
        args,
        input=input_data,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        raise FFmpegError(result.stderr.decode(errors="replace").strip()[-800:])
    return result.stdout


# ---------------------------------------------------------------------------
# Probe / analysis
# ---------------------------------------------------------------------------

def probe(audio: bytes, filename: str = "input.bin") -> dict[str, Any]:
    """Return stream metadata for a media blob using ffprobe."""
    _require_ffmpeg()
    with tempfile.NamedTemporaryFile(suffix=Path(filename).suffix or ".bin", delete=False) as tmp:
        tmp.write(audio)
        tmp_path = tmp.name
    try:
        raw = _run([
            _FFPROBE, "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams", tmp_path,
        ])
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise FFmpegError("ffprobe returned invalid JSON") from exc
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def duration_seconds(audio: bytes, filename: str = "input.bin") -> float:
    """Return media duration in seconds."""
    info = probe(audio, filename)
    fmt = info.get("format", {})
    return float(fmt.get("duration", 0))


# ---------------------------------------------------------------------------
# Conversion / extraction
# ---------------------------------------------------------------------------

def convert_to_wav(audio: bytes, sample_rate: int = 16000, channels: int = 1) -> bytes:
    """Convert any audio/video to 16-bit PCM WAV optimised for speech recognition."""
    _require_ffmpeg()
    return _run([
        _FFMPEG, "-y",
        "-i", "pipe:0",
        "-vn",                          # drop video
        "-ar", str(sample_rate),
        "-ac", str(channels),
        "-acodec", "pcm_s16le",
        "-f", "wav",
        "pipe:1",
    ], input_data=audio)


def convert_to_mp3(audio: bytes, bitrate: str = "192k") -> bytes:
    """Convert audio to MP3 at the requested bitrate."""
    _require_ffmpeg()
    return _run([
        _FFMPEG, "-y",
        "-i", "pipe:0",
        "-vn",
        "-acodec", "libmp3lame",
        "-b:a", bitrate,
        "-f", "mp3",
        "pipe:1",
    ], input_data=audio)


def extract_audio_from_video(video: bytes, format: str = "mp3") -> bytes:
    """Strip audio track from a video file."""
    _require_ffmpeg()
    return _run([
        _FFMPEG, "-y",
        "-i", "pipe:0",
        "-vn",
        "-acodec", "libmp3lame" if format == "mp3" else "copy",
        "-f", format,
        "pipe:1",
    ], input_data=video)


def trim_audio(audio: bytes, start: float, end: float) -> bytes:
    """Trim audio to [start, end] in seconds."""
    _require_ffmpeg()
    return _run([
        _FFMPEG, "-y",
        "-i", "pipe:0",
        "-ss", str(start),
        "-to", str(end),
        "-acodec", "copy",
        "-f", "mp3",
        "pipe:1",
    ], input_data=audio)


def concatenate(segments: list[bytes]) -> bytes:
    """Join audio segments into a single file."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-concat-") as folder:
        folder_path = Path(folder)
        filelist = folder_path / "files.txt"
        for i, seg in enumerate(segments):
            seg_path = folder_path / f"seg_{i:04d}.mp3"
            seg_path.write_bytes(seg)
        with open(filelist, "w", encoding="utf-8") as f:
            for i in range(len(segments)):
                f.write(f"file 'seg_{i:04d}.mp3'\n")
        out_path = folder_path / "out.mp3"
        _run([
            _FFMPEG, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(filelist),
            "-acodec", "libmp3lame",
            "-b:a", "192k",
            str(out_path),
        ])
        return out_path.read_bytes()


# ---------------------------------------------------------------------------
# Processing
# ---------------------------------------------------------------------------

def remove_silence(audio: bytes, threshold_db: float = -40.0, duration: float = 0.5) -> bytes:
    """Remove silent gaps longer than *duration* seconds below *threshold_db*."""
    _require_ffmpeg()
    filter_str = (
        f"silenceremove=stop_periods=-1"
        f":stop_duration={duration}"
        f":stop_threshold={threshold_db}dB"
    )
    return _run([
        _FFMPEG, "-y",
        "-i", "pipe:0",
        "-af", filter_str,
        "-f", "mp3",
        "pipe:1",
    ], input_data=audio)


def normalize_loudness(audio: bytes, target_lufs: float = -16.0) -> bytes:
    """Loudness-normalize audio to broadcast standard (default: -16 LUFS)."""
    _require_ffmpeg()
    return _run([
        _FFMPEG, "-y",
        "-i", "pipe:0",
        "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
        "-ar", "44100",
        "-f", "mp3",
        "pipe:1",
    ], input_data=audio)


def reduce_noise(audio: bytes, noise_reduction_db: float = 20.0) -> bytes:
    """Apply spectral noise gate for background noise reduction."""
    _require_ffmpeg()
    return _run([
        _FFMPEG, "-y",
        "-i", "pipe:0",
        "-af", f"anlmdn=s=7:p=0.002:r=0.002:m={noise_reduction_db}",
        "-f", "mp3",
        "pipe:1",
    ], input_data=audio)


def mix_audio(voice: bytes, music: bytes, music_volume: float = 0.15) -> bytes:
    """Mix voice track with background music at reduced volume."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-mix-") as folder:
        folder_path = Path(folder)
        voice_path = folder_path / "voice.mp3"
        music_path = folder_path / "music.mp3"
        out_path = folder_path / "mixed.mp3"
        voice_path.write_bytes(voice)
        music_path.write_bytes(music)
        _run([
            _FFMPEG, "-y",
            "-i", str(voice_path),
            "-i", str(music_path),
            "-filter_complex",
            f"[1:a]volume={music_volume}[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2[out]",
            "-map", "[out]",
            "-acodec", "libmp3lame",
            "-b:a", "192k",
            str(out_path),
        ])
        return out_path.read_bytes()


def add_subtitles_to_video(video: bytes, srt: str, font_size: int = 24) -> bytes:
    """Burn SRT subtitles into a video file."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-sub-") as folder:
        folder_path = Path(folder)
        video_path = folder_path / "input.mp4"
        srt_path = folder_path / "subs.srt"
        out_path = folder_path / "output.mp4"
        video_path.write_bytes(video)
        srt_path.write_text(srt, encoding="utf-8")
        _run([
            _FFMPEG, "-y",
            "-i", str(video_path),
            "-vf", f"subtitles={srt_path}:force_style='FontSize={font_size}'",
            "-acodec", "copy",
            str(out_path),
        ])
        return out_path.read_bytes()


def merge_audio_video(video: bytes, audio: bytes) -> bytes:
    """Replace video's audio track with a new audio stream."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-merge-") as folder:
        folder_path = Path(folder)
        video_path = folder_path / "video.mp4"
        audio_path = folder_path / "audio.mp3"
        out_path = folder_path / "out.mp4"
        video_path.write_bytes(video)
        audio_path.write_bytes(audio)
        _run([
            _FFMPEG, "-y",
            "-i", str(video_path),
            "-i", str(audio_path),
            "-c:v", "copy",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-shortest",
            str(out_path),
        ])
        return out_path.read_bytes()


def equalize(
    audio: bytes,
    low_gain_db: float = 0.0,
    mid_gain_db: float = 0.0,
    high_gain_db: float = 0.0,
) -> bytes:
    """3-band equalizer: low (<250Hz), mid (250Hz–4kHz), high (>4kHz)."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-eq-") as folder:
        folder_path = Path(folder)
        in_path = folder_path / "in.wav"
        out_path = folder_path / "out.wav"
        in_path.write_bytes(audio)
        eq_filter = (
            f"equalizer=f=100:width_type=o:width=2:g={low_gain_db},"
            f"equalizer=f=1000:width_type=o:width=2:g={mid_gain_db},"
            f"equalizer=f=8000:width_type=o:width=2:g={high_gain_db}"
        )
        _run([_FFMPEG, "-y", "-i", str(in_path), "-af", eq_filter, str(out_path)])
        return out_path.read_bytes()


def compress_dynamics(audio: bytes, threshold_db: float = -20.0, ratio: float = 4.0) -> bytes:
    """Dynamic range compression via acompressor filter."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-comp-") as folder:
        folder_path = Path(folder)
        in_path = folder_path / "in.wav"
        out_path = folder_path / "out.wav"
        in_path.write_bytes(audio)
        af = (
            f"acompressor=threshold={threshold_db}dB:ratio={ratio}:"
            "attack=20:release=250:makeup=auto"
        )
        _run([_FFMPEG, "-y", "-i", str(in_path), "-af", af, str(out_path)])
        return out_path.read_bytes()


def add_reverb(audio: bytes, room_scale: float = 0.5, wet_level: float = 0.3) -> bytes:
    """Convolution-free reverb simulation via aecho filter."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-reverb-") as folder:
        folder_path = Path(folder)
        in_path = folder_path / "in.wav"
        out_path = folder_path / "out.wav"
        in_path.write_bytes(audio)
        delay = int(50 + room_scale * 150)
        decay = round(wet_level * 0.6, 2)
        af = f"aecho=0.8:{1 - wet_level}:{delay}|{delay * 2}:{decay}|{decay * 0.5}"
        _run([_FFMPEG, "-y", "-i", str(in_path), "-af", af, str(out_path)])
        return out_path.read_bytes()


def noise_gate(audio: bytes, threshold_db: float = -40.0) -> bytes:
    """Gate: mute signal below threshold to remove background hiss."""
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-gate-") as folder:
        folder_path = Path(folder)
        in_path = folder_path / "in.wav"
        out_path = folder_path / "out.wav"
        in_path.write_bytes(audio)
        af = f"agate=threshold={threshold_db}dB:attack=10:release=100"
        _run([_FFMPEG, "-y", "-i", str(in_path), "-af", af, str(out_path)])
        return out_path.read_bytes()


def is_available() -> bool:
    return bool(shutil.which("ffmpeg"))
