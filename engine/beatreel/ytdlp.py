"""Official yt-dlp, downloaded and updated by the app.

YouTube changes often and yt-dlp follows: keeping it outside the app lets it be
updated on its own, without reinstalling everything.
"""

from __future__ import annotations

import hashlib
import json
import os
import ssl
import sys
import time
import urllib.request
from pathlib import Path

import certifi

from . import paths

RELEASES = "https://github.com/yt-dlp/yt-dlp/releases"
ASSET = {"win32": "yt-dlp.exe", "darwin": "yt-dlp_macos"}.get(sys.platform, "yt-dlp_linux")
CHECK_EVERY = 24 * 3600


def _tls() -> ssl.SSLContext:
    """System certificates plus the ones shipped with the app.

    On Mac the bundled Python can't find the system ones; on Windows they are needed,
    because some antivirus programs add their own there.
    """
    context = ssl.create_default_context()
    context.load_verify_locations(certifi.where())
    return context


def _get(url: str, timeout: int = 30):
    request = urllib.request.Request(url, headers={"User-Agent": "Beatreel"})
    return urllib.request.urlopen(request, timeout=timeout, context=_tls())


def _latest_tag() -> str:
    with _get(f"{RELEASES}/latest", 10) as reply:  # redirects to .../tag/<version>
        return reply.geturl().rstrip("/").rsplit("/", 1)[-1]


def _install(tag: str, target: Path, progress=None) -> None:
    base = f"{RELEASES}/download/{tag}"
    with _get(f"{base}/SHA2-256SUMS") as reply:
        sums = dict(reversed(line.split()) for line in reply.read().decode().splitlines() if line.strip())
    partial, digest = target.with_suffix(".part"), hashlib.sha256()
    with _get(f"{base}/{ASSET}", 60) as reply, partial.open("wb") as out:
        total, done = int(reply.headers.get("Content-Length") or 0), 0
        while block := reply.read(1 << 18):
            out.write(block)
            digest.update(block)
            done += len(block)
            if progress and total:
                progress(done / total)
    if digest.hexdigest() != sums.get(ASSET):
        partial.unlink()
        raise RuntimeError("The yt-dlp download is corrupted, try again.")
    partial.chmod(0o755)
    os.replace(partial, target)


def ensure(progress=None) -> Path:
    """Path of a working yt-dlp. Without a connection it uses the one already there."""
    folder = paths.data_dir() / "bin"
    folder.mkdir(exist_ok=True)
    target, state_file = folder / ("yt-dlp.exe" if os.name == "nt" else "yt-dlp"), folder / "yt-dlp.json"
    try:
        state = json.loads(state_file.read_text())
    except (OSError, ValueError):
        state = {}
    if target.exists() and time.time() - state.get("checked", 0) < CHECK_EVERY:
        return target
    try:
        tag = _latest_tag()
        if not target.exists() or tag != state.get("tag"):
            _install(tag, target, progress)
        state_file.write_text(json.dumps({"tag": tag, "checked": time.time()}))
    except Exception:
        if not target.exists():
            raise
    return target
