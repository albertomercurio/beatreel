"""API locale usata dall'interfaccia. Ascolta solo su 127.0.0.1 e chiede una chiave."""

from __future__ import annotations

import secrets
import threading
import traceback
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, analysis, ingest, paths


@dataclass
class Project:
    id: str
    stage: str = "queued"
    progress: float | None = None
    error: str | None = None
    track: ingest.Track | None = None
    result: analysis.Analysis | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


class NewProject(BaseModel):
    source: str


def create_app(key: str | None = None) -> FastAPI:
    app = FastAPI(title="Beatreel", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.key = key or secrets.token_urlsafe(24)
    projects: dict[str, Project] = {}
    workdir = paths.data_dir() / "projects"

    @app.middleware("http")
    async def only_our_window(request: Request, call_next):
        # senza chiave una pagina web qualsiasi potrebbe comandare il programma
        if request.url.path.startswith("/api/"):
            given = request.headers.get("x-beatreel") or request.query_params.get("k") or ""
            if not secrets.compare_digest(given, app.state.key):
                return JSONResponse({"detail": "Accesso non autorizzato"}, status_code=403)
        return await call_next(request)

    def get(project_id: str) -> Project:
        if project_id not in projects:
            raise HTTPException(404, "Progetto non trovato")
        return projects[project_id]

    def ready(project_id: str) -> Project:
        project = get(project_id)
        if project.result is None:
            raise HTTPException(409, "Analisi non ancora pronta")
        return project

    def process(project: Project, source: str) -> None:
        def step(stage):
            project.stage, project.progress = stage, None
            return lambda value: setattr(project, "progress", round(float(value), 3))

        try:
            report = step("download" if ingest.is_url(source) else "audio")
            project.track = ingest.load(source, workdir, report)
            project.result = analysis.analyze(project.track.wav, project.track.bpm, step("beats"))
            step("ready")
        except (ingest.IngestError, ValueError) as error:
            project.stage, project.error = "error", str(error)
        except Exception as error:
            traceback.print_exc()
            project.stage, project.error = "error", f"Errore imprevisto: {error}"

    @app.get("/api/health")
    def health():
        return {"version": __version__}

    @app.post("/api/projects")
    def create(body: NewProject):
        project = Project(uuid.uuid4().hex[:12])
        projects[project.id] = project
        threading.Thread(target=process, args=(project, body.source), daemon=True).start()
        return {"id": project.id}

    @app.get("/api/projects/{project_id}")
    def read(project_id: str):
        project = get(project_id)
        data = {"id": project.id, "stage": project.stage, "progress": project.progress, "error": project.error}
        if project.result and project.track:
            g = project.result.grid
            data |= {"track": asdict(project.track), "grid": asdict(g) | {"bar": g.bar, "n_bars": g.n_bars}}
        return data

    @app.get("/api/projects/{project_id}/picks")
    def picks(project_id: str, bars: int = 8, count: int = 5):
        try:
            return [h.as_dict() for h in ready(project_id).result.pick(bars, count)]
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    if (paths.UI / "index.html").exists():
        app.mount("/", StaticFiles(directory=paths.UI, html=True))
    return app
