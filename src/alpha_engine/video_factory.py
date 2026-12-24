"""R-8: Video Factory — assemble audio + images → video with subtitles."""
from __future__ import annotations
import logging, shutil, subprocess, tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

logger = logging.getLogger("alpha.video_factory")


class FFmpegUnavailable(RuntimeError):
    pass


def _require_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise FFmpegUnavailable("FFmpeg not found.")


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg error: {r.stderr.decode()[:400]}")


@dataclass
class VideoResult:
    video_bytes: bytes
    duration_seconds: float
    width: int
    height: int
    format: str = "mp4"


def assemble_slideshow(
    audio: bytes,
    images: list[bytes],
    subtitles_srt: Optional[str] = None,
    fps: int = 24,
    width: int = 1920,
    height: int = 1080,
    image_duration_s: float = 5.0,
    transition_s: float = 0.5,
    title: str = "",
) -> VideoResult:
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-video-") as folder:
        fp = Path(folder)
        audio_path = fp / "audio.mp3"
        audio_path.write_bytes(audio)

        probe = subprocess.run(["ffmpeg", "-i", str(audio_path)], capture_output=True)
        duration = 0.0
        for line in probe.stderr.decode().split("\n"):
            if "Duration:" in line:
                parts = line.strip().split(",")[0].split("Duration:")[1].strip().split(":")
                try:
                    duration = float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
                except Exception:
                    pass

        if not images:
            bg = fp / "bg.png"
            _run(["ffmpeg", "-y", "-f", "lavfi",
                  "-i", f"color=c=black:s={width}x{height}:d=1",
                  "-frames:v", "1", str(bg)])
            images = [bg.read_bytes()]

        image_paths = []
        for i, img_bytes in enumerate(images):
            ext = "jpg" if img_bytes[:3] == b"\xff\xd8\xff" else "png"
            ip = fp / f"img_{i:03d}.{ext}"
            ip.write_bytes(img_bytes)
            image_paths.append(str(ip))

        concat_file = fp / "images.txt"
        lines = []
        for path in image_paths:
            lines.append(f"file '{path}'")
            lines.append(f"duration {image_duration_s}")
        lines.append(f"file '{image_paths[-1]}'")
        concat_file.write_text("\n".join(lines))

        raw_video = fp / "raw.mp4"
        _run([
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                   f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black",
            "-r", str(fps), "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-t", str(max(duration, len(images) * image_duration_s)),
            str(raw_video),
        ])

        with_audio = fp / "with_audio.mp4"
        _run([
            "ffmpeg", "-y",
            "-i", str(raw_video), "-i", str(audio_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-shortest",
            str(with_audio),
        ])

        if subtitles_srt:
            srt_path = fp / "subs.srt"
            srt_path.write_text(subtitles_srt, encoding="utf-8")
            final = fp / "final.mp4"
            _run([
                "ffmpeg", "-y", "-i", str(with_audio),
                "-vf", f"subtitles={srt_path}:force_style="
                       "'FontSize=24,PrimaryColour=&Hffffff,OutlineColour=&H000000,BorderStyle=3'",
                "-c:a", "copy", str(final),
            ])
        else:
            final = with_audio

        return VideoResult(
            video_bytes=final.read_bytes(),
            duration_seconds=duration,
            width=width,
            height=height,
        )


def create_audio_visualizer(audio: bytes, width: int = 1280, height: int = 720) -> VideoResult:
    _require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="alpha-viz-") as folder:
        fp = Path(folder)
        audio_path = fp / "audio.mp3"
        audio_path.write_bytes(audio)
        out = fp / "out.mp4"
        _run([
            "ffmpeg", "-y", "-i", str(audio_path),
            "-filter_complex",
            f"[0:a]showwaves=s={width}x{height}:mode=cline:rate=25:colors=0x7b5ea7|0x10B981[v]",
            "-map", "[v]", "-map", "0:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(out),
        ])
        return VideoResult(video_bytes=out.read_bytes(), duration_seconds=0, width=width, height=height)
