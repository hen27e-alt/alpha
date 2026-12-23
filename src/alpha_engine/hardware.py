"""Hardware detection — GPU, VRAM, CPU, RAM, FFmpeg, CUDA availability."""
from __future__ import annotations

import platform
import shutil
import subprocess
from functools import lru_cache
from typing import Any


@lru_cache(maxsize=1)
def detect() -> dict[str, Any]:
    """Return a snapshot of the current machine's capabilities."""
    info: dict[str, Any] = {
        "os": platform.system(),
        "os_version": platform.version(),
        "python": platform.python_version(),
        "cpu": _cpu_info(),
        "ram_gb": _ram_gb(),
        "gpu": _gpu_info(),
        "tools": _tool_versions(),
    }
    info["recommended_device"] = _recommend_device(info)
    return info


def _cpu_info() -> dict[str, Any]:
    try:
        import psutil
        return {
            "physical_cores": psutil.cpu_count(logical=False),
            "logical_cores": psutil.cpu_count(logical=True),
            "freq_mhz": round(psutil.cpu_freq().max) if psutil.cpu_freq() else None,
        }
    except Exception:
        return {"physical_cores": None, "logical_cores": None}


def _ram_gb() -> float | None:
    try:
        import psutil
        return round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:
        return None


def _gpu_info() -> list[dict[str, Any]]:
    gpus = []
    # Try nvidia-smi
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total,memory.free,driver_version",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
                timeout=10,
            )
            for line in out.strip().splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 3:
                    gpus.append({
                        "name": parts[0],
                        "vram_mb": int(parts[1]) if parts[1].isdigit() else None,
                        "vram_free_mb": int(parts[2]) if parts[2].isdigit() else None,
                        "driver": parts[3] if len(parts) > 3 else None,
                        "cuda": _cuda_version(),
                    })
        except Exception:
            pass
    # Try PyTorch as fallback
    if not gpus:
        try:
            import torch
            if torch.cuda.is_available():
                for i in range(torch.cuda.device_count()):
                    props = torch.cuda.get_device_properties(i)
                    gpus.append({
                        "name": props.name,
                        "vram_mb": props.total_memory // (1024 * 1024),
                        "cuda": torch.version.cuda,
                    })
        except Exception:
            pass
    return gpus


def _cuda_version() -> str | None:
    if shutil.which("nvcc"):
        try:
            out = subprocess.check_output(["nvcc", "--version"], text=True, timeout=5)
            for line in out.splitlines():
                if "release" in line.lower():
                    return line.split("release")[-1].strip().rstrip(",")
        except Exception:
            pass
    return None


def _tool_versions() -> dict[str, str | None]:
    tools = {}
    for cmd in ("ffmpeg", "ffprobe", "whisper", "piper"):
        path = shutil.which(cmd)
        if path:
            try:
                out = subprocess.check_output(
                    [cmd, "-version" if cmd in ("ffmpeg", "ffprobe") else "--version"],
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=5,
                )
                tools[cmd] = out.splitlines()[0]
            except Exception:
                tools[cmd] = "installed"
        else:
            tools[cmd] = None
    return tools


def _recommend_device(info: dict[str, Any]) -> str:
    gpus = info.get("gpu") or []
    if gpus and gpus[0].get("vram_mb", 0) >= 4096:
        return "cuda"
    return "cpu"


def engine_status() -> dict[str, Any]:
    """Return current engine availability for the capabilities endpoint."""
    h = detect()
    ffmpeg_ok = bool(h["tools"].get("ffmpeg"))
    gpu_ok = h["recommended_device"] == "cuda"
    return {
        "ffmpeg": {"available": ffmpeg_ok, "version": h["tools"].get("ffmpeg")},
        "gpu": {
            "available": gpu_ok,
            "device": h["recommended_device"],
            "gpus": h["gpu"],
        },
        "cpu_cores": (h["cpu"] or {}).get("logical_cores"),
        "ram_gb": h["ram_gb"],
    }
