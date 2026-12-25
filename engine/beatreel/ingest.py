"""Dal link YouTube (o dal file originale) a video, wav e metadati."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

import imageio_ffmpeg

from . import paths, ytdlp

SAMPLE_RATE = 44100


class IngestError(RuntimeError):
    """Errore da mostrare all'utente così com'è."""


@dataclass
class Track:
    source: str
    video: str
    wav: str
    title: str
    name: str = ""
    artists: str = ""
    producer: str = ""
    bpm: float | None = None
    key: str | None = None
    description: str = ""
    tags: list[str] = field(default_factory=list)


def ffmpeg() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=flags
    )


# --- metadati ---------------------------------------------------------------

_KEY = r"[A-G](?:#|b|♯|♭)?\s?(?:maj(?:or)?|min(?:or)?|m)?"
_BPM_PATTERNS = [
    re.compile(r"(?<!\d)(\d{2,3})(?:[.,]\d+)?\s*bpm\b", re.I),
    re.compile(r"\bbpm\s*[:\-]?\s*(\d{2,3})(?!\d)", re.I),
    # forma compatta usata nelle descrizioni: "(C#m 130)" oppure "(130 C#m)"
    re.compile(rf"\(\s*{_KEY}\s*[,\-/|]?\s*(\d{{2,3}})\s*\)"),
    re.compile(rf"\(\s*(\d{{2,3}})\s*[,\-/|]?\s*{_KEY}\s*\)"),
]
_KEY_PATTERNS = [
    # "Gmin 135bpm", "C#m 130 BPM"
    re.compile(r"(?<![\w#])([A-G](?:#|b|♯|♭)?\s?(?:maj(?:or)?|min(?:or)?|m)?)\s*[,\-/|]?\s*\d{2,3}\s*bpm", re.I),
    re.compile(rf"\(\s*({_KEY})\s*[,\-/|]?\s*\d{{2,3}}(?:\s*bpm)?\s*\)", re.I),
    re.compile(rf"\(\s*\d{{2,3}}(?:\s*bpm)?\s*[,\-/|]?\s*({_KEY})\s*\)", re.I),
    re.compile(rf"\b(?:key|tonalit[àa])\s*[:\-]?\s*({_KEY})(?!\w)", re.I),
]


def parse_bpm(text: str) -> float | None:
    for pattern in _BPM_PATTERNS:
        for match in pattern.finditer(text):
            value = float(match.group(1))
            if 50 <= value <= 220:
                return value
    return None


def parse_key(text: str) -> str | None:
    for pattern in _KEY_PATTERNS:
        if match := pattern.search(text):
            return match.group(1).replace(" ", "")
    return None


def parse_title(title: str) -> tuple[str, str, str]:
    """Titolo da type beat -> (nome del beat, artisti, producer)."""
    text = title.strip()
    producer = ""
    if match := re.search(r"[\(\[]\s*prod\.?\s*(?:by\s+)?([^\)\]]+)[\)\]]", text, re.I):
        producer = match.group(1).strip()
        text = text.replace(match.group(0), " ")
    text = re.sub(r"[\*\[\(]\s*free[^\*\]\)]*[\*\]\)]", " ", text, flags=re.I)

    name = ""
    if match := re.search(r"[\"“”«]([^\"“”»]+)[\"“”»]", text):
        name = match.group(1).strip()
        text = text.replace(match.group(0), " ")
    parts = [p.strip(" -–—|") for p in re.split(r"\s[-–—|]\s*", text)]
    parts = [p for p in parts if p]
    if not name and len(parts) > 1:
        name = parts.pop()
    artists = re.sub(r"\btype\s+beat\b.*", "", " ".join(parts), flags=re.I).strip(" -–—|")
    artists = re.sub(r"\s+", " ", re.sub(r"\s+x\s+", " x ", artists, flags=re.I))
    if not name:
        name, artists = artists or title.strip(), ""
    return name, artists, producer


# --- sorgenti ---------------------------------------------------------------


def is_url(source: str) -> bool:
    return bool(re.match(r"https?://", source.strip(), re.I))


def download_problem(detail: str) -> str:
    """Traduce i motivi più comuni; per gli altri lascia il dettaglio, utile a chi aiuta."""
    if re.search(r"video (is )?(unavailable|private)|private video|not available|been removed", detail, re.I):
        return "Questo video non esiste, è privato o non è disponibile. Controlla il link."
    if re.search(r"getaddrinfo|name resolution|nodename nor servname|timed out|connection", detail, re.I):
        return "Non riesco a collegarmi a YouTube. Controlla la connessione e riprova."
    return f"YouTube non mi lascia scaricare questo video. Riprova più tardi o usa il file originale.\n{detail}"


def ytdlp_command(progress=None) -> list[str]:
    """In sviluppo quello dell'ambiente, nel programma quello scaricato dall'app."""
    if not paths.FROZEN and (local := paths.bundled_binary("yt-dlp")):
        return [str(local)]
    try:
        return [str(ytdlp.ensure(progress))]
    except Exception as error:
        raise IngestError(f"Non riesco a preparare il download da YouTube. Usa il file originale.\n{error}") from error


def _download(url: str, folder: Path, progress=None) -> tuple[Path, dict]:
    info_path = folder / "source.info.json"
    existing = [p for p in folder.glob("source.*") if p.suffix in {".mkv", ".mp4", ".webm"}]
    if not (existing and info_path.exists()):
        cmd = ytdlp_command(progress) + [
            "--no-playlist", "--no-progress", "--no-warnings",
            "--ffmpeg-location", ffmpeg(),
            "-f", "bv*[height<=1080][vcodec^=avc1]+ba/bv*[height<=1080]+ba/b",
            "--merge-output-format", "mkv",
            "--write-info-json",
            "-o", str(folder / "source.%(ext)s"),
        ]
        if deno := paths.bundled_binary("deno"):
            cmd += ["--js-runtimes", f"deno:{deno}"]
        result = run(cmd + ["--", url])
        existing = [p for p in folder.glob("source.*") if p.suffix in {".mkv", ".mp4", ".webm"}]
        if result.returncode or not existing:
            lines = [l for l in result.stderr.splitlines() if l.startswith("ERROR")]
            detail = lines[-1] if lines else result.stderr[-300:]
            raise IngestError(download_problem(detail))
    return existing[0], json.loads(info_path.read_text(encoding="utf-8"))


def extract_wav(video: Path, wav: Path) -> None:
    result = run([
        ffmpeg(), "-y", "-hide_banner", "-i", str(video), "-vn", "-map", "0:a:0",
        "-ac", "2", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(wav),
    ])
    if result.returncode or not wav.exists():
        raise IngestError(f"Non riesco a leggere l'audio di {video.name}.")


def load(source: str, workdir: Path, progress=None) -> Track:
    source = source.strip().strip('"')
    if is_url(source):
        match = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([\w-]{11})", source)
        folder = workdir / (match.group(1) if match else re.sub(r"\W+", "_", source)[-60:])
        folder.mkdir(parents=True, exist_ok=True)
        video, info = _download(source, folder, progress)
        title, description, tags = info.get("title", ""), info.get("description") or "", info.get("tags") or []
    else:
        video = Path(source).expanduser()
        if not video.is_file():
            raise IngestError(f"File non trovato: {video}")
        stat = video.stat()  # due file diversi con lo stesso nome non devono mescolarsi
        mark = hashlib.sha1(f"{video.resolve()}{stat.st_size}{stat.st_mtime_ns}".encode()).hexdigest()[:8]
        folder = workdir / f"{re.sub(r'\W+', '_', video.stem)[:50]}-{mark}"
        folder.mkdir(parents=True, exist_ok=True)
        title, description, tags = video.stem, "", []

    wav = folder / "audio.wav"
    if not wav.exists() or wav.stat().st_mtime < video.stat().st_mtime:
        extract_wav(video, wav)

    name, artists, producer = parse_title(title)
    text = f"{title}\n{description}"
    track = Track(
        source=source, video=str(video), wav=str(wav), title=title, name=name, artists=artists,
        producer=producer, bpm=parse_bpm(text), key=parse_key(text), description=description, tags=tags,
    )
    (folder / "track.json").write_text(json.dumps(asdict(track), ensure_ascii=False, indent=1), encoding="utf-8")
    return track
