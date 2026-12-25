"""Server per lavorare sull'interfaccia nel browser: http://127.0.0.1:8765"""

import uvicorn
from fastapi import Request
from fastapi.responses import RedirectResponse

from beatreel.server import create_app

app = create_app("dev")


@app.middleware("http")
async def add_key(request: Request, call_next):
    # nel programma vero la chiave cambia a ogni avvio e la passa la finestra
    if request.url.path == "/" and "k" not in request.query_params:
        return RedirectResponse("/?k=dev")
    return await call_next(request)


uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
