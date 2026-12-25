"""Avvio del programma: server locale in un thread, finestra nel thread principale."""

from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn

from . import paths


def _start_server():
    from .server import create_app

    app = create_app()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", log_config=None))
    threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    return f"http://127.0.0.1:{port}", app.state.key, server


def _selftest(source: str, report: Path) -> int:
    """Percorre il flusso vero via HTTP e scrive l'esito. Lo usa la verifica automatica dell'installer."""
    url, key, _ = _start_server()

    def call(path, body=None):
        request = urllib.request.Request(
            url + path, json.dumps(body).encode() if body else None,
            {"X-Beatreel": key, "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=300) as reply:
            return json.load(reply)

    outcome: dict = {"ok": False}
    try:
        began = time.time()
        project = call("/api/projects", {"source": source})["id"]
        while (state := call(f"/api/projects/{project}"))["stage"] not in ("ready", "error"):
            time.sleep(0.2)
        if state["stage"] == "error":
            raise RuntimeError(state["error"])
        outcome |= {"bpm": state["grid"]["bpm"], "analysis_seconds": round(time.time() - began, 1)}
        picks = call(f"/api/projects/{project}/picks")
        outcome["picks"] = [p["start_bar"] for p in picks]
        began = time.time()
        reels = [
            {"start_bar": p["start_bar"], "bars": 8, "layout": look, **{k: state["texts"][k] for k in ("title", "footer")}}
            for p, look in zip(picks, ("full", "crop"))
        ]
        job = call(f"/api/projects/{project}/exports", {"reels": reels, "caption": state["texts"]["caption"]})
        while job["stage"] == "running":
            time.sleep(0.3)
            job = call(f"/api/exports/{job['id']}")
        if job["stage"] == "error":
            raise RuntimeError(job["error"])
        outcome |= {"export_seconds": round(time.time() - began, 1), "files": job["files"]}
        outcome["ok"] = len(job["files"]) == 2 and all(Path(f).stat().st_size > 100_000 for f in job["files"])
    except Exception as error:
        outcome["error"] = repr(error)
    report.write_text(json.dumps(outcome, indent=1), encoding="utf-8")
    return 0 if outcome["ok"] else 1


def main() -> int:
    if sys.stdout is None or sys.stderr is None:  # programma con finestra: nessuna console
        log = (paths.data_dir() / "beatreel.log").open("w", encoding="utf-8", buffering=1)
        sys.stdout, sys.stderr = sys.stdout or log, sys.stderr or log
    if len(sys.argv) == 4 and sys.argv[1] == "--selftest":
        return _selftest(sys.argv[2], Path(sys.argv[3]))

    import webview

    url, key, server = _start_server()
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    webview.create_window("Beatreel", f"{url}/?k={key}", width=1180, height=820, min_size=(900, 640))
    webview.start(debug=bool(os.environ.get("BEATREEL_DEBUG")))
    server.should_exit = True
    return 0


if __name__ == "__main__":
    sys.exit(main())
