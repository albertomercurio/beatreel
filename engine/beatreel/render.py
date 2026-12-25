"""Dal momento scelto al reel verticale 1080x1920.

Le scritte sono un PNG trasparente (Pillow), l'onda è disegnata fotogramma per
fotogramma e passata a ffmpeg, che compone tutto in un solo passaggio.
L'anteprima nell'interfaccia usa le stesse funzioni, così coincide con il video.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont

from . import paths
from .highlights import Highlight
from .ingest import ffmpeg, run

W, H = 1080, 1920
LEAD = 0.010  # si taglia un soffio prima dell'"uno", per non mangiare l'attacco della cassa
MARGIN = 84
# Instagram copre la fascia alta e quella bassa: lì non si scrive niente
SAFE_TOP, SAFE_BOTTOM = 230, 1500
WAVE_W, WAVE_H, BANDS = 640, 110, 17


@dataclass(frozen=True)
class Style:
    layout: str = "full"  # "full": video intero su sfondo sfocato, "crop": pieno schermo tagliato
    shift: float = 0.5  # solo per "crop": 0 = sinistra, 1 = destra
    title: str = ""
    subtitle: str = ""
    footer: str = ""
    wave: bool = True
    color: str = "#ffffff"


# --- sorgente ---------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    path: str
    width: int = 0
    height: int = 0
    fps: float = 30.0
    crop: tuple[int, int, int, int] | None = None  # w, h, x, y senza bande nere

    @property
    def has_video(self) -> bool:
        return self.width > 0

    @property
    def size(self) -> tuple[int, int]:
        return self.crop[:2] if self.crop else (self.width, self.height)


@lru_cache(maxsize=32)
def probe(path: str) -> Source:
    text = run([ffmpeg(), "-hide_banner", "-i", path]).stderr
    line = next((l for l in text.splitlines() if "Video:" in l and "attached pic" not in l), None)
    if not line or not (size := re.search(r"\b(\d{2,5})x(\d{2,5})\b", line)):
        return Source(path)
    width, height = int(size[1]), int(size[2])
    rate = re.search(r"([\d.]+) fps", line)
    fps = float(rate[1]) if rate else 30.0
    while fps > 31:
        fps /= 2
    fps = fps if fps >= 10 else 30.0

    # bande nere incorporate nel video: si guardano solo i fotogrammi chiave
    found = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", run([
        ffmpeg(), "-hide_banner", "-skip_frame", "nokey", "-i", path, "-an",
        "-vf", "cropdetect=limit=20:round=2:reset=0", "-f", "null", "-",
    ]).stderr)
    crop = None
    if found:
        w, h, x, y = map(int, found[-1])
        if w >= width * 0.5 and h >= height * 0.5 and (w < width * 0.985 or h < height * 0.985):
            crop = (w, h, x, y)
    return Source(path, width, height, fps, crop)


# --- disposizione e scritte -------------------------------------------------


def _font(size: int, weight: int, width: int = 100) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(paths.ASSETS / "Archivo.ttf"), size)
    font.set_variation_by_axes([weight, width])
    return font


def _fit(text: str, size: int, smallest: int, weight: int, width: int) -> tuple[list[str], ImageFont.FreeTypeFont]:
    """Rimpicciolisce finché sta in una riga; se non basta, va a capo su due."""
    room = W - 2 * MARGIN
    for px in range(size, smallest - 1, -4):
        font = _font(px, weight, width)
        if font.getlength(text) <= room:
            return [text], font
    words, font = text.split(), _font(smallest, weight, width)
    options = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    if options:
        lines = list(min(options, key=lambda pair: max(map(font.getlength, pair))))
    else:
        lines = [text]
    for i, line in enumerate(lines):
        while font.getlength(line) > room and len(line) > 1:
            line = line[:-2].rstrip() + "…"
        lines[i] = line
    return lines, font


def layout(source: Source, style: Style) -> dict:
    """Posizioni in pixel, condivise da video finale e anteprima."""
    title, title_font = _fit(style.title, 132, 72, 820, 78) if style.title else ([], None)
    sub, sub_font = _fit(style.subtitle, 46, 34, 520, 100) if style.subtitle else ([], None)
    title_step = int(title_font.size * 0.98) if title_font else 0
    sub_step = int(sub_font.size * 1.3) if sub_font else 0
    text_height = len(title) * title_step + (18 if title and sub else 0) + len(sub) * sub_step
    wave_height = WAVE_H if style.wave else 0

    video = None
    if style.layout == "full" and source.has_video:
        w, h = source.size
        scale = min(W / w, H / h)
        vw, vh = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
        video = {"x": (W - vw) // 2, "y": (H - vh) // 2, "w": vw, "h": vh}

    if video and video["h"] <= 1000:  # c'è posto sopra e sotto il video
        text_y = max(SAFE_TOP, video["y"] - 64 - text_height)
        wave_y = video["y"] + video["h"] + 56
    else:  # scritte sopra le immagini, in basso
        block = text_height + 40 + (wave_height + 34 if wave_height else 0) + 44
        text_y = SAFE_BOTTOM - block
        wave_y = text_y + text_height + 40
    footer_y = wave_y + (wave_height + 34 if wave_height else 0)
    return {
        "video": video, "over_video": not (video and video["h"] <= 1000),
        "title": (title, title_font, text_y, title_step),
        "sub": (sub, sub_font, text_y + len(title) * title_step + (18 if title and sub else 0), sub_step),
        "footer_y": footer_y,
        "wave": {"x": (W - WAVE_W) // 2, "y": wave_y, "w": WAVE_W, "h": WAVE_H} if style.wave else None,
    }


def overlay(source: Source, style: Style) -> Image.Image:
    place = layout(source, style)
    text = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(text)
    for key, color in (("title", "#ffffff"), ("sub", "#ffffffe0")):
        lines, font, y, step = place[key]
        for i, line in enumerate(lines):
            draw.text((W / 2, y + i * step + step / 2), line, font=font, fill=color, anchor="mm")
    if style.footer:
        lines, font = _fit(style.footer, 38, 28, 600, 100)
        draw.text((W / 2, place["footer_y"] + 22), lines[0], font=font, fill="#ffffff", anchor="mm")

    base = Image.new("RGBA", (W, H))
    if place["over_video"]:  # sfuma in basso perché il testo si legga su qualsiasi immagine
        top = place["title"][2] - 260
        ramp = np.clip((np.arange(H) - top) / 420, 0, 1) ** 1.4 * 175
        alpha = np.repeat(ramp[:, None], W, axis=1).astype(np.uint8)
        base.putalpha(Image.fromarray(alpha))
    shadow = Image.new("RGBA", (W, H))
    shadow.putalpha(text.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.55)))
    return Image.alpha_composite(Image.alpha_composite(base, shadow), text)


# --- onda -------------------------------------------------------------------


def wave_levels(wav: str | Path, start: float, length: float, fps: float) -> np.ndarray:
    """(fotogrammi, barre) in 0..1. I bassi stanno al centro, gli acuti ai lati."""
    with sf.SoundFile(str(wav)) as file:
        sr = file.samplerate
        pad = 4096
        first = int(start * sr) - pad
        file.seek(max(0, first))
        y = file.read(int(length * sr) + 2 * pad, dtype="float32", always_2d=True).mean(axis=1)
    if first < 0:
        y = np.concatenate([np.zeros(-first, np.float32), y])
    count, size = round(length * fps), 2048
    window = np.hanning(size)
    edges = np.geomspace(35, 11000, BANDS + 1) * size / sr
    bins = [(int(a), max(int(np.ceil(b)), int(a) + 1)) for a, b in zip(edges[:-1], edges[1:])]
    raw = np.zeros((count, BANDS))
    for i in range(count):
        at = pad + int((i + 0.5) / fps * sr) - size // 2
        chunk = y[at : at + size]
        if len(chunk) < size:
            chunk = np.pad(chunk, (0, size - len(chunk)))
        spectrum = np.abs(np.fft.rfft(chunk * window))
        raw[i] = [spectrum[a:b].mean() for a, b in bins]
    db = 20 * np.log10(raw + 1e-4)
    top = np.percentile(db, 97, axis=0)
    level = np.clip((db - (top - 30)) / 30, 0, 1) ** 1.6
    for i in range(1, count):  # salita immediata, discesa morbida
        level[i] = np.maximum(level[i], level[i - 1] - 3.2 / fps)
    return np.concatenate([level[:, :0:-1], level], axis=1)


def _wave_frame(levels: np.ndarray, color: tuple[int, int, int]) -> bytes:
    scale = 2  # disegnata al doppio e ridotta: bordi puliti
    image = Image.new("L", (WAVE_W * scale, WAVE_H * scale))
    draw = ImageDraw.Draw(image)
    step = WAVE_W * scale / len(levels)
    bar = step * 0.5
    for i, value in enumerate(levels):
        half = max(bar / 2, value * WAVE_H * scale / 2)
        x, middle = i * step + (step - bar) / 2, WAVE_H * scale / 2
        draw.rounded_rectangle((x, middle - half, x + bar, middle + half - 1), bar / 2, fill=255)
    frame = Image.new("RGBA", (WAVE_W, WAVE_H), color + (0,))
    frame.putalpha(image.resize((WAVE_W, WAVE_H), Image.Resampling.BOX))
    return frame.tobytes()


# --- video finale -----------------------------------------------------------


def _filters(source: Source, style: Style, place: dict) -> str:
    if not source.has_video:
        return "[0:v]null[v0];"
    clean = "crop={}:{}:{}:{},".format(*source.crop) if source.crop else ""
    # start_time: se il taglio cade tra due fotogrammi il primo mancherebbe (lampo nero nel loop)
    # tpad: se le immagini finiscono un attimo prima della musica, resta l'ultima
    head = f"[0:v]{clean}fps={source.fps:g}:start_time=0,tpad=stop_mode=clone:stop_duration=1,setsar=1"
    if style.layout == "crop":
        # prima si ritaglia, poi si ingrandisce solo quello che resta
        w, h = source.size
        cw, ch = min(w, h * W / H), min(h, w * H / W)
        x, y = (w - cw) * min(1.0, max(0.0, style.shift)), (h - ch) / 2
        return f"{head},crop={int(cw)}:{int(ch)}:{int(x)}:{int(y)},scale={W}:{H}:flags=lanczos[v0];"
    box = place["video"]
    # lo sfondo si sfoca in piccolo: stesso risultato, molto più veloce
    return (
        f"{head},split[a][b];"
        f"[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=14,"
        f"eq=brightness=-0.10:saturation=1.15,scale={W}:{H}:flags=bicubic[bg];"
        f"[b]scale={box['w']}:{box['h']}:flags=lanczos[fg];[bg][fg]overlay={box['x']}:{box['y']}[v0];"
    )


def render(source: Source, wav: str | Path, h: Highlight, style: Style, out: Path, progress=None) -> Path:
    start, length = max(0.0, h.start - LEAD), h.end - h.start
    fps, place = source.fps, layout(source, style)
    frames = round(length * fps)
    color = ImageColor.getrgb(style.color)[:3]
    levels = wave_levels(wav, start, length, fps) if style.wave else np.zeros((frames, 1))
    blank = bytes(4)
    wave_box = place["wave"] or {"x": 0, "y": 0}
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        picture, log_path = Path(tmp) / "scritte.png", Path(tmp) / "log.txt"
        overlay(source, style).save(picture)
        video_input = (
            ["-ss", f"{start:.4f}", "-t", f"{length + 0.2:.4f}", "-i", source.path] if source.has_video
            else ["-f", "lavfi", "-t", f"{length + 0.2:.4f}", "-i", f"color=0x17181a:s={W}x{H}:r={fps:g}"]
        )
        size = f"{WAVE_W}x{WAVE_H}" if style.wave else "1x1"
        cmd = [
            ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", *video_input,
            "-ss", f"{start:.4f}", "-t", f"{length:.4f}", "-i", str(wav),
            "-i", str(picture),  # un solo fotogramma: overlay lo ripete. Con -loop ffmpeg a volte non finisce
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", size, "-framerate", f"{fps:g}", "-i", "pipe:0",
            "-filter_complex",
            _filters(source, style, place)
            + "[v0][2:v]overlay=0:0:format=auto[v1];"
            + f"[v1][3:v]overlay={wave_box['x']}:{wave_box['y']}:format=auto,setsar=1,format=yuv420p[v];"
            + f"[1:a]afade=t=in:d=0.004,afade=t=out:st={length - 0.015:.4f}:d=0.015[a]",
            "-map", "[v]", "-map", "[a]", "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-profile:v", "high",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", str(out),
        ]
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        with log_path.open("wb") as log:
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=log, stderr=log, creationflags=flags)
            try:
                for i in range(frames):
                    row = levels[min(i, len(levels) - 1)]
                    process.stdin.write(_wave_frame(row, color) if style.wave else blank)
                    if progress and i % 10 == 0:
                        progress(i / frames)
                process.stdin.close()
            except OSError:
                pass  # ffmpeg si è fermato: il motivo è nel log
            code = process.wait()
        if code:
            out.unlink(missing_ok=True)
            raise RuntimeError("Creazione del video non riuscita: " + log_path.read_text(errors="replace")[-400:])
    return out


def make_proxy(source: Source, wav: str | Path, out: Path) -> Path:
    """Copia leggera che la finestra sa riprodurre, qualunque sia il formato originale."""
    if not source.has_video:
        cmd = ["-i", str(wav), "-c:a", "aac", "-b:a", "192k"]
    else:
        clean = "crop={}:{}:{}:{},".format(*source.crop) if source.crop else ""
        cmd = [
            "-i", source.path, "-i", str(wav), "-map", "0:v:0", "-map", "1:a:0",
            "-vf", f"{clean}fps={source.fps:g}:start_time=0,scale=-2:480,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-g", "15", "-c:a", "aac", "-b:a", "192k",
        ]
    partial = out.with_name("partial-" + out.name)
    result = run([ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", *cmd, "-movflags", "+faststart", str(partial)])
    if result.returncode:
        raise RuntimeError("Anteprima non riuscita: " + result.stderr[-300:])
    partial.replace(out)
    return out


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
