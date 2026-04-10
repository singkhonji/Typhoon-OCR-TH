from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from core.config import settings
from core.job_store import init_db
from core.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    init_db()
    logger.info("Thai OCR Web App started")
    logger.info(f"Ollama URL: {settings.ollama_url}")
    logger.info(f"Model:      {settings.ollama_model}")
    yield
    logger.info("Thai OCR Web App stopped")


app = FastAPI(
    title="Thai/English OCR Web App",
    description="OCR engineering documents (Thai/English) using Typhoon OCR 1.5 via Ollama",
    version="1.0.0",
    lifespan=lifespan,
)

# API routers
from api.routes_health import router as health_router
from api.routes_upload import router as upload_router
from api.routes_jobs import router as jobs_router
from api.routes_download import router as download_router

app.include_router(health_router, prefix="/api")
app.include_router(upload_router, prefix="/api")
app.include_router(jobs_router, prefix="/api")
app.include_router(download_router, prefix="/api")

# Static frontend
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/static/index.html")
