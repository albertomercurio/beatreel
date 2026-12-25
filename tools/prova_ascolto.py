"""Crea una pagina unica, apribile offline, per ascoltare e votare i candidati.

uv run python tools/prova_ascolto.py prova-ascolto.html <link o file> [altri...]
"""

import base64
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from beatreel import analysis, ingest, render


def prepare(source: str) -> dict:
    track = ingest.load(source, Path("work"))
    result = analysis.analyze(track.wav, track.bpm)
    loud = result.features.loudness
    level = np.clip((loud - (loud.max() - 30)) / 30, 0.04, 1)
    clips = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, h in enumerate(result.pick()):
            data = render.cut_audio(track.wav, h, Path(tmp) / f"{i}.m4a").read_bytes()
            clips.append({
                "bar": h.start_bar, "bars": h.bars, "start": h.start, "end": h.end,
                "why": ", ".join(h.reasons), "audio": base64.b64encode(data).decode(),
            })
    return {
        "name": track.name, "artists": track.artists, "bpm": result.grid.bpm, "key": track.key or "",
        "level": [round(float(v), 3) for v in level], "clips": clips,
    }


def main() -> None:
    out, sources = Path(sys.argv[1]), sys.argv[2:]
    with ThreadPoolExecutor(3) as pool:
        tracks = list(pool.map(prepare, sources))
    template = Path(__file__).with_name("prova_ascolto.html").read_text(encoding="utf-8")
    data = json.dumps(tracks, ensure_ascii=False).replace("</", "<\\/")
    out.write_text(template.replace("/*DATA*/[]", data), encoding="utf-8")
    print(out, round(out.stat().st_size / 1e6, 1), "MB")


main()
