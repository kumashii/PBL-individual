import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.dictionary import router as dictionary_router
from app.api.errors import ApiError, error_body
from app.api.health import router as health_router
from app.api.katakana import router as katakana_router
from app.api.profile import router as profile_router
from app.api.translation import router as translation_router
from app.api.sources import router as sources_router
from app.api.vocabulary import router as vocabulary_router
from app.config import get_settings

settings = get_settings()


def configure_logging(level_name: str) -> None:
    level = getattr(logging, level_name.upper(), logging.INFO)
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    for name in (
        "main",
        "health",
        "sources",
        "subtitle_parser",
        "youtube_transcript",
        "dictionary",
        "vocabulary",
        "auth",
        "katakana",
        "translation",
        "profile",
        "groq",
    ):
        named = logging.getLogger(name)
        named.handlers.clear()
        named.setLevel(level)
        named.addHandler(handler)
        named.propagate = False


configure_logging(settings.log_level)
logger = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("backend starting")
    yield
    logger.info("backend stopping")


app = FastAPI(title="英語字幕学習アプリ API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    # API へは Cookie を送らず、Authorization: Bearer だけで通行証を渡す。allow_credentials は付けない（issue #37）。
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(health_router, prefix="/api")
app.include_router(sources_router, prefix="/api")
app.include_router(dictionary_router, prefix="/api")
app.include_router(vocabulary_router, prefix="/api")
app.include_router(katakana_router, prefix="/api")
app.include_router(translation_router, prefix="/api")
app.include_router(profile_router, prefix="/api")


@app.exception_handler(ApiError)
async def api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.code, exc.message),
    )


@app.exception_handler(RequestValidationError)
async def invalid_request_handler(
    _request: Request,
    _exc: RequestValidationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content=error_body("INVALID_REQUEST", "入力内容を確認してください。"),
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content=error_body("INTERNAL_ERROR", "処理に失敗しました。"),
    )
