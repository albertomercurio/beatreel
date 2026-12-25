"""Server per lavorare sull'interfaccia nel browser: http://127.0.0.1:8765/?k=dev"""

import uvicorn

from beatreel.server import create_app

uvicorn.run(create_app("dev"), host="127.0.0.1", port=8765, log_level="warning")
