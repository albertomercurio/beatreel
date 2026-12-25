"""Taglio dell'audio. Il render verticale arriva nel prossimo passo."""

from __future__ import annotations

from pathlib import Path

from .highlights import Highlight
from .ingest import ffmpeg, run

LEAD = 0.010  # si taglia un soffio prima dell'"uno", per non mangiare l'attacco della cassa


def cut_audio(wav: str | Path, h: Highlight, out: Path, bitrate: str = "160k") -> Path:
    start, length = max(0.0, h.start - LEAD), h.end - h.start
    result = run([
        ffmpeg(), "-y", "-hide_banner", "-ss", f"{start:.4f}", "-t", f"{length:.4f}", "-i", str(wav),
        "-af", f"afade=t=in:d=0.004,afade=t=out:st={length - 0.015:.4f}:d=0.015",
        "-c:a", "aac", "-b:a", bitrate, "-movflags", "+faststart", str(out),
    ])
    if result.returncode:
        raise RuntimeError(result.stderr[-400:])
    return out
