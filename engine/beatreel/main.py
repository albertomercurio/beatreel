"""Avvio del programma: server locale in un thread, finestra nel thread principale."""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

import uvicorn

from . import paths, selftest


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


def main() -> int:
    if sys.stdout is None or sys.stderr is None:  # programma con finestra: nessuna console
        log = (paths.data_dir() / "beatreel.log").open("w", encoding="utf-8", buffering=1)
        sys.stdout, sys.stderr = sys.stdout or log, sys.stderr or log
    test = sys.argv[1] if len(sys.argv) == 4 else ""
    url, key, server = _start_server()
    if test == "--selftest":
        return selftest.headless(selftest.Api(url, key), sys.argv[2], Path(sys.argv[3]))

    import webview

    if test == "--uitest":
        return selftest.in_window(webview, selftest.Api(url, key), sys.argv[2], Path(sys.argv[3]))
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    webview.create_window("Beatreel", f"{url}/?k={key}", width=1180, height=820, min_size=(900, 640))
    webview.start(debug=bool(os.environ.get("BEATREEL_DEBUG")))
    server.should_exit = True
    return 0


if __name__ == "__main__":
    sys.exit(main())
