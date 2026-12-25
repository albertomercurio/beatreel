"""API locale usata dall'interfaccia. Ascolta solo su 127.0.0.1 e chiede una chiave."""

from __future__ import annotations

import io
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, analysis, caption, highlights, ingest, paths, render, settings

KEEP_DAYS = 10  # copie di lavoro dei video: dopo si riscaricano


@dataclass
class Project:
    id: str
    stage: str = "queued"
    progress: float | None = None
    error: str | None = None
    track: ingest.Track | None = None
    result: analysis.Analysis | None = None
    media: render.Source | None = None
    proxy: Path | None = None
    proxy_error: str | None = None


@dataclass
class Export:
    id: str
    total: int
    done: int = 0
    progress: float = 0.0
    stage: str = "running"
    error: str | None = None
    folder: str = ""
    caption: str = ""
    files: list[str] = field(default_factory=list)


class NewProject(BaseModel):
    source: str = Field(min_length=1)


class Tempo(BaseModel):
    bpm: float = Field(ge=50, le=220)


class Look(BaseModel):
    layout: Literal["full", "crop"] = "full"
    shift: float = Field(0.5, ge=0, le=1)
    title: str = Field("", max_length=80)
    subtitle: str = Field("", max_length=120)
    footer: str = Field("", max_length=120)
    wave: bool = True

    def style(self) -> render.Style:
        return render.Style(**self.model_dump(), color=settings.load().color)


class Reel(Look):
    start_bar: int = Field(ge=0)
    bars: int = Field(8, ge=1, le=32)


class ExportRequest(BaseModel):
    reels: list[Reel] = Field(min_length=1, max_length=10)
    caption: str = ""


class Caption(BaseModel):
    caption: str


class OpenRequest(BaseModel):
    path: str


def _clean_old(workdir: Path) -> None:
    for folder in [*workdir.glob("*"), *(workdir.parent / "uploads").glob("*")]:
        try:
            if folder.is_dir() and time.time() - folder.stat().st_mtime > KEEP_DAYS * 86400:
                shutil.rmtree(folder, ignore_errors=True)
        except OSError:
            pass


def _safe_name(text: str, size: int = 80) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", text).strip(" .")[:size].rstrip(" .") or "beat"


def _free_path(path: Path) -> Path:
    candidate, n = path, 2
    while candidate.exists():
        candidate, n = path.with_stem(f"{path.stem} ({n})"), n + 1
    return candidate


def create_app(key: str | None = None) -> FastAPI:
    app = FastAPI(title="Beatreel", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.key = key or secrets.token_urlsafe(24)
    projects: dict[str, Project] = {}
    exports: dict[str, Export] = {}
    one_render = threading.Lock()  # un video alla volta: ffmpeg usa già tutta la CPU
    workdir = paths.data_dir() / "projects"
    workdir.mkdir(exist_ok=True)
    threading.Thread(target=_clean_old, args=(workdir,), daemon=True).start()

    @app.middleware("http")
    async def only_our_window(request: Request, call_next):
        # senza chiave una pagina web qualsiasi potrebbe comandare il programma
        if request.url.path.startswith("/api/"):
            given = request.headers.get("x-beatreel") or request.query_params.get("k") or ""
            if not secrets.compare_digest(given.encode(), app.state.key.encode()):
                return JSONResponse({"detail": "Questa pagina funziona solo dentro il programma. Chiudila e apri Beatreel."}, status_code=403)
        return await call_next(request)

    def get(project_id: str) -> Project:
        if project_id not in projects:
            raise HTTPException(404, "Progetto non trovato")
        return projects[project_id]

    def ready(project_id: str) -> Project:
        project = get(project_id)
        if project.result is None or project.stage != "ready":
            raise HTTPException(409, "Analisi non ancora pronta")
        return project

    def window(project: Project, start_bar: int, bars: int) -> highlights.Highlight:
        g = project.result.grid
        if start_bar + bars > g.n_bars:
            raise HTTPException(422, "Il momento scelto supera la fine del pezzo")
        return highlights.Highlight(start_bar, bars, g.time(start_bar), g.time(start_bar + bars), 0, {})

    # --- progetti ---

    def process(project: Project, source: str) -> None:
        def step(stage):
            project.stage, project.progress = stage, None
            return lambda value: setattr(project, "progress", round(float(value), 3))

        try:
            report = step("download" if ingest.is_url(source) else "audio")
            project.track = ingest.load(source, workdir, report)
            result = analysis.analyze(project.track.wav, project.track.bpm, step("beats"))
            project.media = render.probe(project.track.video)
            project.result = result
            step("ready")
        except (ingest.IngestError, ValueError) as error:
            project.stage, project.error = "error", str(error)
            return
        except Exception as error:
            traceback.print_exc()
            project.stage, project.error = "error", f"Errore imprevisto: {error}"
            return
        try:
            target = Path(project.track.wav).with_name("proxy.mp4")
            if not target.exists() or target.stat().st_mtime < Path(project.track.wav).stat().st_mtime:
                render.make_proxy(project.media, project.track.wav, target)
            project.proxy = target
        except Exception as error:
            traceback.print_exc()
            project.proxy_error = str(error)

    @app.get("/api/health")
    def health():
        return {"version": __version__}

    @app.post("/api/upload")
    async def upload(request: Request, name: str):
        folder = paths.data_dir() / "uploads" / uuid.uuid4().hex[:12]
        folder.mkdir(parents=True)
        kind = re.sub(r"[^\w.]", "", Path(name).suffix)[:10]
        target = folder / (_safe_name(Path(name).stem, 150) + kind)
        with target.open("wb") as out:
            async for block in request.stream():
                out.write(block)
        return {"path": str(target)}

    @app.post("/api/projects")
    def create(body: NewProject):
        project = Project(uuid.uuid4().hex[:12])
        projects[project.id] = project
        threading.Thread(target=process, args=(project, body.source), daemon=True).start()
        return {"id": project.id}

    def describe(project: Project) -> dict:
        data = {
            "id": project.id, "stage": project.stage, "progress": project.progress, "error": project.error,
            "proxy": bool(project.proxy), "proxy_error": project.proxy_error,
        }
        if project.stage == "ready":
            g, prefs, loud = project.result.grid, settings.load(), project.result.features.loudness
            level = np.clip((loud - (loud.max() - 30)) / 30, 0.04, 1)
            data |= {
                "track": {k: v for k, v in asdict(project.track).items() if k in ("name", "artists", "key", "title")},
                "grid": asdict(g) | {"bar": g.bar, "n_bars": g.n_bars, "end_bar": project.result.end_bar},
                "levels": [round(float(v), 3) for v in level],
                "has_video": project.media.has_video,
                "texts": {
                    "title": project.track.name, "subtitle": caption.subtitle(project.track),
                    "footer": caption.footer(project.track, prefs),
                    "caption": caption.post_text(project.track, prefs, g.bpm),
                },
            }
        return data

    @app.get("/api/projects/{project_id}")
    def read(project_id: str):
        return describe(get(project_id))

    @app.put("/api/projects/{project_id}/tempo")
    def set_tempo(project_id: str, body: Tempo):
        project = ready(project_id)
        project.result = analysis.analyze(project.track.wav, body.bpm, force_bpm=True)
        return describe(project)

    @app.get("/api/projects/{project_id}/picks")
    def picks(project_id: str, bars: int = 8, count: int = 5):
        try:
            return [h.as_dict() for h in ready(project_id).result.pick(bars, count)]
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    # --- anteprima ---

    @app.get("/api/projects/{project_id}/media")
    def media(project_id: str):
        project = ready(project_id)
        if not project.proxy:
            raise HTTPException(409, "Anteprima in preparazione")
        return FileResponse(project.proxy, media_type="video/mp4")

    @app.get("/api/projects/{project_id}/overlay.png")
    def overlay(project_id: str, look: Look = Depends()):
        project = ready(project_id)
        image = render.overlay(project.media, look.style()).resize((540, 960))
        buffer = io.BytesIO()
        image.save(buffer, "PNG", compress_level=1)
        return Response(buffer.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/api/projects/{project_id}/layout")
    def layout(project_id: str, look: Look = Depends()):
        place = render.layout(ready(project_id).media, look.style())
        return {"video": place["video"], "wave": place["wave"]}

    @app.get("/api/projects/{project_id}/wave")
    def wave(project_id: str, start_bar: int, bars: int = 8):
        project = ready(project_id)
        h = window(project, start_bar, bars)
        levels = render.wave_levels(project.track.wav, h.start, h.end - h.start, 30)
        return {"fps": 30, "start": h.start, "end": h.end, "levels": np.round(levels, 2).tolist()}

    # --- esportazione ---

    def write_caption(job: Export) -> None:
        file = Path(job.folder) / "testo per Instagram.txt"
        # utf-8-sig: senza, il Blocco note dei Windows meno recenti sbaglia accenti ed emoji
        file.write_text(job.caption.strip() + "\n", encoding="utf-8-sig")

    def run_export(job: Export, project: Project, body: ExportRequest) -> None:
        try:
            folder = Path(settings.load().output) / _safe_name(project.track.name)
            folder.mkdir(parents=True, exist_ok=True)
            job.folder = str(folder)
            for number, reel in enumerate(body.reels, 1):
                h = window(project, reel.start_bar, reel.bars)
                clock = f"{int(h.start // 60)}.{int(h.start % 60):02d}"
                target = _free_path(folder / f"{_safe_name(project.track.name)} - reel da {clock}.mp4")

                def progress(value, before=number - 1):
                    job.progress = round((before + value) / job.total, 3)

                look = Look(**reel.model_dump(include=set(Look.model_fields)))
                with one_render:
                    render.render(project.media, project.track.wav, h, look.style(), target, progress)
                job.files.append(str(target))
                job.done = number
            write_caption(job)
            job.progress, job.stage = 1.0, "ready"
        except Exception as error:
            traceback.print_exc()
            job.stage, job.error = "error", str(getattr(error, "detail", error))

    @app.post("/api/projects/{project_id}/exports")
    def export(project_id: str, body: ExportRequest):
        project = ready(project_id)
        for reel in body.reels:
            window(project, reel.start_bar, reel.bars)
        job = Export(uuid.uuid4().hex[:12], len(body.reels), caption=body.caption)
        exports[job.id] = job
        threading.Thread(target=run_export, args=(job, project, body), daemon=True).start()
        return asdict(job)

    @app.get("/api/exports/{job_id}")
    def export_state(job_id: str):
        if job_id not in exports:
            raise HTTPException(404, "Esportazione non trovata")
        return asdict(exports[job_id])

    @app.put("/api/exports/{job_id}/caption")
    def change_caption(job_id: str, body: Caption):
        """Il testo si può ritoccare anche mentre i video si stanno creando."""
        export_state(job_id)
        job = exports[job_id]
        job.caption = body.caption
        if job.stage == "ready":
            write_caption(job)
        return {"ok": True}

    @app.post("/api/open")
    def open_folder(body: OpenRequest):
        """Mostra nel sistema un file o una cartella, ma solo tra quelli esportati."""
        path, root = Path(body.path).resolve(), Path(settings.load().output).resolve()
        if path == root:
            root.mkdir(parents=True, exist_ok=True)
        if not path.exists() or not (path == root or root in path.parents):
            raise HTTPException(404, "Cartella non trovata")
        if os.name == "nt":
            subprocess.Popen(["explorer", str(path)] if path.is_dir() else f'explorer /select,"{path}"')
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)] if path.is_dir() else ["open", "-R", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path if path.is_dir() else path.parent)])
        return {"ok": True}

    # --- preferenze ---

    @app.get("/api/settings")
    def read_settings():
        return settings.load()

    @app.put("/api/settings")
    def write_settings(body: settings.Settings):
        return settings.save(body.model_copy(update={"configured": True}))

    if (paths.UI / "index.html").exists():
        app.mount("/", StaticFiles(directory=paths.UI, html=True))
    return app
