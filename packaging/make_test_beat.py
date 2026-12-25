"""Scrive un beat sintetico con un video di prova, per collaudare il programma senza musica vera."""

import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parents[1] / "tests"))
from conftest import BPM, SR, make_beat  # noqa: E402

out = Path(sys.argv[1])
wav = out.with_suffix(".wav")
y = make_beat()
sf.write(wav, y, SR)
subprocess.run([
    imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
    "-f", "lavfi", "-i", f"testsrc2=s=1280x720:r=30:d={len(y) / SR}", "-i", str(wav),
    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(out),
], check=True)
wav.unlink()
print(out, BPM)
