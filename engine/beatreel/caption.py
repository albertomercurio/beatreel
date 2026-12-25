"""Text on the video and post caption, built from metadata and preferences."""

from __future__ import annotations

import re

from .ingest import Track
from .settings import Settings

MAX_HASHTAGS = 5  # few and relevant: Instagram discourages long lists


def subtitle(track: Track) -> str:
    return f"{track.artists} type beat" if track.artists else ""


def footer(track: Track, settings: Settings) -> str:
    producer = settings.producer or track.producer
    return "  ·  ".join(p for p in (settings.handle, f"Prod. {producer}" if producer else "") if p)


def _tag(text: str) -> str:
    return re.sub(r"[^\w]", "", text.lower())


def hashtags(track: Track, settings: Settings) -> list[str]:
    artists = [f"{a}typebeat" for a in re.split(r"\s+x\s+|,|&", track.artists, flags=re.I)[:2] if a.strip()]
    own = re.split(r"[\s,#]+", settings.hashtags)
    unique = dict.fromkeys(t for t in map(_tag, [*artists, *own]) if t)
    return [f"#{t}" for t in list(unique)[:MAX_HASHTAGS]]


def post_text(track: Track, settings: Settings, bpm: float) -> str:
    producer = settings.producer or track.producer
    head = " | ".join(p for p in (track.name, subtitle(track)) if p)
    facts = " · ".join(p for p in (f"{bpm:g} BPM", track.key or "", f"Prod. {producer}" if producer else "") if p)
    blocks = [f"{head}\n{facts}"]
    if settings.link:
        blocks.append(f"Full beat and licenses: {settings.link}")
    blocks.append(" ".join(hashtags(track, settings)))
    return "\n\n".join(b for b in blocks if b)
