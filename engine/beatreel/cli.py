"""Command line: beatreel <link or file> [--bars 8] [--count 5] [--bpm 130]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import analysis, ingest


def clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:05.2f}"


def main() -> int:
    parser = argparse.ArgumentParser(prog="beatreel", description="Finds the best moments of a beat")
    parser.add_argument("source", help="YouTube link, or a video/audio file")
    parser.add_argument("--bars", type=int, default=8, choices=[4, 8, 12, 16])
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--bpm", type=float, help="overrides the BPM read from the description")
    parser.add_argument("--workdir", type=Path, default=Path("work"))
    args = parser.parse_args()
    try:
        track = ingest.load(args.source, args.workdir)
        result = analysis.analyze(track.wav, args.bpm or track.bpm)
        picks = result.pick(args.bars, args.count)
    except (ingest.IngestError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    g = result.grid
    print(f"{track.name} - {track.artists} | {g.bpm:g} BPM {track.key or ''} | {g.n_bars} bars of {g.bar:.3f} s")
    for i, h in enumerate(picks, 1):
        detail = " ".join(f"{k[:4]}={v:.2f}" for k, v in h.parts.items())
        rule = "  [opening rule]" if h.opening_rule else ""
        print(f"{i}. {clock(h.start)}-{clock(h.end)}  bar {h.start_bar + 1:<3} {h.score:.2f}  "
              f"{', '.join(h.reasons)}{rule}\n     {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
