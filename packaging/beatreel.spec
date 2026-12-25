# pyinstaller packaging/beatreel.spec --noconfirm
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH).parent
exe = ".exe" if os.name == "nt" else ""
deno = Path(sys.executable).parent / f"deno{exe}"

a = Analysis(
    [str(root / "packaging/launcher.py")],
    pathex=[str(root / "engine")],
    binaries=[(str(deno), "bin")],
    datas=[
        (str(root / "engine/beatreel/assets"), "beatreel/assets"),
        (str(root / "engine/beatreel/ui"), "beatreel/ui"),
        *collect_data_files("librosa"),
        *collect_data_files("imageio_ffmpeg", include_py_files=False),
    ],
    hiddenimports=["librosa", "uvicorn.lifespan.on", "uvicorn.loops.auto", "uvicorn.protocols.http.auto",
                   "uvicorn.protocols.websockets.auto"],
    excludes=["torch", "matplotlib", "tkinter", "IPython", "pytest", "beat_this", "onnx", "yt_dlp"],
)
pyz = PYZ(a.pure)
program = EXE(pyz, a.scripts, exclude_binaries=True, name="Beatreel", console=False, upx=False)
bundle = COLLECT(program, a.binaries, a.datas, name="Beatreel", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(bundle, name="Beatreel.app", bundle_identifier="io.github.albertomercurio.beatreel",
                 info_plist={"NSHighResolutionCapable": True})
