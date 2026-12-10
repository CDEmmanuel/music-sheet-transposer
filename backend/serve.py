"""Container entrypoint: FastAPI API + built frontend-v2 static files on one port."""
import os
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from app.main import app

WEB = Path(os.environ.get("WEB_DIR", "/app/web"))
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
