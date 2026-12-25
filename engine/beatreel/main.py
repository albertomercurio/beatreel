"""Avvio del programma: server locale in un thread, finestra nel thread principale."""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

from . import paths, selftest

SPLASH = """<!doctype html><meta charset="utf-8"><style>
body{margin:0;height:100vh;display:grid;place-items:center;background:#f8f9fb;color:#17181b;font:600 22px system-ui}
i{display:block;width:120px;height:4px;margin:18px auto 0;border-radius:4px;background:linear-gradient(90deg,#c9472a 40%,#0000 0) 0/250% 100%,#8883;animation:m 1.2s infinite linear}
@keyframes m{from{background-position:125% 0}to{background-position:-42% 0}}
@media(prefers-color-scheme:dark){body{background:#101113;color:#eee}}
</style><div>Beatreel<i></i></div>"""


def _screen(webview) -> tuple[float, float]:
    """Schermo principale in punti, cioè già diviso per l'ingrandimento scelto nel sistema."""
    if os.name == "nt":
        import ctypes

        user32 = ctypes.windll.user32
        scale = user32.GetDpiForSystem() / 96
        return user32.GetSystemMetrics(0) / scale, user32.GetSystemMetrics(1) / scale
    return webview.screens[0].width, webview.screens[0].height


def window_shape(width: float, height: float) -> dict:
    """Se lo schermo è piccolo o molto ingrandito si apre a tutto schermo: i pulsanti in basso devono vedersi."""
    return {
        "width": int(min(1180, max(900, width - 40))),
        "height": int(min(820, max(640, height - 90))),
        "min_size": (900, 640),
        "maximized": width < 1220 or height < 910,
    }


def _start_server():
    import uvicorn

    from .server import create_app

    app = create_app()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", log_config=None))
    threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    return f"http://127.0.0.1:{port}", app.state.key


def main() -> int:
    if sys.stdout is None or sys.stderr is None:  # programma con finestra: nessuna console
        log = (paths.data_dir() / "beatreel.log").open("w", encoding="utf-8", buffering=1)
        sys.stdout, sys.stderr = sys.stdout or log, sys.stderr or log
    test = sys.argv[1] if len(sys.argv) == 4 else ""
    if test == "--selftest":
        url, key = _start_server()
        return selftest.headless(selftest.Api(url, key), sys.argv[2], Path(sys.argv[3]))

    import webview

    if test == "--uitest":
        url, key = _start_server()
        return selftest.in_window(webview, selftest.Api(url, key), sys.argv[2], Path(sys.argv[3]), _screen(webview), window_shape)

    def load(window):  # la finestra appare subito, il motore si carica dietro
        try:
            url, key = _start_server()
            window.load_url(f"{url}/?k={key}")
        except Exception as error:
            traceback.print_exc()
            window.load_html(f"<p style='font:16px system-ui;padding:40px'>Beatreel non è riuscito a partire.<br>{error}</p>")

    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    window = webview.create_window("Beatreel", html=SPLASH, **window_shape(*_screen(webview)))
    webview.start(load, window, debug=bool(os.environ.get("BEATREEL_DEBUG")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
