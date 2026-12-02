"""NoDiabeto backend. Run from backend/:  uvicorn app.main:app --reload"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import auth, config, predictions
from .db import init_db
from .model_service import model_service

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if not config.MODEL_PATH.exists():
        raise RuntimeError(
            f"Model file not found: {config.MODEL_PATH}. "
            "Run `python ml/train_model.py` in backend/ to create it.")
    model_service.load(config.MODEL_PATH)
    yield


app = FastAPI(title="NoDiabeto API", version="1.0.0", lifespan=lifespan)

if config.CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=True,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    """Turn pydantic's error list into one readable sentence the frontend can show as-is."""
    first = exc.errors()[0]
    field = ".".join(str(p) for p in first["loc"] if p != "body")
    message = first["msg"].removeprefix("Value error, ")
    detail = f"{field}: {message}" if field else message
    return JSONResponse(status_code=422, content={"detail": detail, "errors": [
        {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]} for e in exc.errors()]})


app.include_router(auth.router)
app.include_router(predictions.router)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "modelLoaded": model_service.ready}


@app.get("/api/model/info", tags=["meta"])
def model_info():
    return model_service.info()


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/login.html")


# Serve the website itself from the same origin, so cookies just work.
# Mounted last so it never shadows /api routes.
if config.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
