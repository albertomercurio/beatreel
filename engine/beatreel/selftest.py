"""Prove automatiche del programma installato, usate dalla verifica su Windows e Mac.

--selftest SORGENTE ESITO.json   flusso completo senza finestra
--uitest SORGENTE ESITO.json     apre la finestra vera e la usa: ascolto ed esportazione
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

from . import ytdlp
from .ingest import run


class Api:
    def __init__(self, url: str, key: str):
        self.url, self.key = url, key

    def __call__(self, path: str, body=None, method=None):
        request = urllib.request.Request(
            self.url + path, json.dumps(body).encode() if body else None,
            {"X-Beatreel": self.key, "Content-Type": "application/json"}, method=method,
        )
        with urllib.request.urlopen(request, timeout=300) as reply:
            return json.load(reply)

    def analyze(self, source: str, proxy: bool = False) -> dict:
        project = self("/api/projects", {"source": source})["id"]
        while True:
            state = self(f"/api/projects/{project}")
            if state["stage"] == "error" or state["proxy_error"]:
                raise RuntimeError(state["error"] or state["proxy_error"])
            if state["stage"] == "ready" and (state["proxy"] or not proxy):
                return state
            time.sleep(0.2)


def _report(path: Path, outcome: dict) -> int:
    path.write_text(json.dumps(outcome, indent=1), encoding="utf-8")
    return 0 if outcome["ok"] else 1


def headless(api: Api, source: str, report: Path) -> int:
    outcome: dict = {"ok": False}
    try:
        began = time.time()
        state = api.analyze(source)
        outcome |= {"bpm": state["grid"]["bpm"], "analysis_seconds": round(time.time() - began, 1)}
        picks = api(f"/api/projects/{state['id']}/picks")
        outcome["picks"] = [p["start_bar"] for p in picks]
        began = time.time()
        texts = {k: state["texts"][k] for k in ("title", "subtitle", "footer")}
        reels = [{"start_bar": p["start_bar"], "layout": look, **texts} for p, look in zip(picks, ("full", "crop"))]
        job = api(f"/api/projects/{state['id']}/exports", {"reels": reels, "caption": state["texts"]["caption"]})
        while job["stage"] == "running":
            time.sleep(0.3)
            job = api(f"/api/exports/{job['id']}")
        if job["stage"] == "error":
            raise RuntimeError(job["error"])
        outcome["yt_dlp"] = run([str(ytdlp.ensure()), "--version"]).stdout.strip()
        outcome |= {"export_seconds": round(time.time() - began, 1), "files": job["files"]}
        outcome["ok"] = bool(outcome["yt_dlp"]) and len(job["files"]) == 2 and all(Path(f).stat().st_size > 100_000 for f in job["files"])
    except Exception as error:
        outcome["error"] = repr(error)
    return _report(report, outcome)


def in_window(webview, api: Api, source: str, report: Path, screen, shape) -> int:
    outcome: dict = {"ok": False}

    def drive(window):
        def until(script: str, what: str, seconds: float = 40):
            limit = time.time() + seconds
            while time.time() < limit:
                if value := window.evaluate_js(script):
                    return value
                time.sleep(0.25)
            raise RuntimeError(f"{what}: {window.evaluate_js('document.body.innerText')!r}")

        def click(text: str):
            window.evaluate_js(f"[...document.querySelectorAll('button')].find(b => b.innerText.trim() === {text!r}).click()")

        try:
            until("document.querySelector('video')?.readyState >= 2", "il video non si carica")
            outcome["engine"] = window.evaluate_js("navigator.userAgent")
            window.evaluate_js("document.querySelector('video').muted = true")  # senza clic vero l'audio è bloccato
            before = window.evaluate_js("document.querySelector('video').currentTime")
            window.evaluate_js("document.querySelector('[aria-label=\"Ascolta il reel\"]').click()")
            until(f"document.querySelector('video').currentTime > {before} + 1", "il video non parte")
            outcome["plays"] = True
            outcome["screen"] = screen
            outcome["page"] = window.evaluate_js("[innerWidth, innerHeight, devicePixelRatio]")
            time.sleep(3)  # tempo per la foto della finestra
            click("Esporta questo reel")
            outcome["dialog"] = until(
                "/Reel pronto|non è riuscito/.test(document.querySelector('[role=dialog]')?.innerText)"
                " && document.querySelector('[role=dialog]').innerText", "il reel non si esporta", 120)
            outcome["ok"] = "Reel pronto" in outcome["dialog"]
            time.sleep(3)
        except Exception as error:
            outcome["error"] = repr(error)
        window.destroy()

    api("/api/settings", api("/api/settings"), "PUT")  # come dopo la prima configurazione
    project = api.analyze(source, proxy=True)["id"]
    window = webview.create_window("Beatreel", f"{api.url}/?k={api.key}&p={project}", **shape(*screen))
    webview.start(drive, window)
    return _report(report, outcome)
