from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from config import Settings, get_settings
from ensemble import EnsembleEngine, EnsembleUnavailableError, parse_provider_weights
from image_utils import ImageValidationError, validate_and_inspect_image
from providers import (
    DetectorProvider,
    ExternalApiProvider,
    MetadataForensicsProvider,
    RealityDefenderProvider,
)
from schemas import DetectResponse, HealthProviderInfo, HealthResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("pixelcheck")


def build_providers(settings: Settings) -> list[DetectorProvider]:
    reality_defender_provider = RealityDefenderProvider(
        api_key=settings.reality_defender_api_key,
    )
    forensics_provider = MetadataForensicsProvider()
    external_provider = ExternalApiProvider(
        external_api_url=settings.external_api_url,
        external_api_key=settings.external_api_key,
        external_api_auth_header=settings.external_api_auth_header,
        external_api_auth_prefix=settings.external_api_auth_prefix,
        external_api_score_path=settings.external_api_score_path,
        hf_api_token=settings.hf_api_token,
        hf_model_id=settings.hf_api_model_id or "prithivMLmods/deepfake-detector-model-v1",
        sightengine_user=settings.sightengine_user,
        sightengine_secret=settings.sightengine_secret,
    )
    return [reality_defender_provider, forensics_provider, external_provider]


def create_app(
    settings: Settings | None = None,
    providers: list[DetectorProvider] | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    active_providers = providers if providers is not None else build_providers(cfg)
    weights = parse_provider_weights(cfg.provider_weights)
    engine = EnsembleEngine(
        providers=active_providers,
        weights=weights,
        timeout_seconds=cfg.provider_timeout_seconds,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        for provider in active_providers:
            if provider.enabled:
                await provider.warmup()
        yield

    limiter = Limiter(key_func=get_remote_address)
    app = FastAPI(
        title="PixelCheck API",
        version="1.0.0",
        description="In-memory AI-generated and manipulated image screening service.",
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.state.settings = cfg
    app.state.providers = active_providers
    app.state.engine = engine

    cors_origins = list(
        dict.fromkeys(
            [
                *cfg.allowed_origins,
                "https://pixel-check-smoky.vercel.app",
                "http://localhost:3000",
            ]
        )
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.add_middleware(SlowAPIMiddleware)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(_request: Request, _exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(
            status_code=429,
            content={
                "code": "RATE_LIMITED",
                "error": "Too many checks in a short time. Please wait a minute and try again.",
            },
        )

    @app.exception_handler(ImageValidationError)
    async def image_validation_handler(_request: Request, exc: ImageValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "error": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "code": "MISSING_FILE",
                "error": "Please attach an image file (JPG, PNG, or WEBP) under 'file'.",
            },
        )

    @app.exception_handler(EnsembleUnavailableError)
    async def ensemble_unavailable_handler(
        _request: Request, exc: EnsembleUnavailableError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"code": "SERVICE_UNAVAILABLE", "error": str(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "code": "INTERNAL_ERROR",
                "error": "Something went wrong while analyzing the image. Please try again.",
            },
        )

    @app.get("/api/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="PixelCheck",
            providers=[
                HealthProviderInfo(
                    name=p.name,
                    enabled=p.enabled,
                    ready=p.is_ready,
                    detail=p.status_detail,
                )
                for p in app.state.providers
            ],
            maxFileSizeMb=cfg.max_file_size_bytes // (1024 * 1024),
            allowedFormats=["JPG", "PNG", "WEBP"],
        )

    @app.post("/api/detect", response_model=DetectResponse)
    @limiter.limit(cfg.rate_limit)
    async def detect_image(request: Request, file: UploadFile = File(...)) -> DetectResponse:
        max_bytes = cfg.max_file_size_bytes

        # Stream in chunks so oversized payloads abort early without loading unbounded memory
        chunks: list[bytes] = []
        total_bytes = 0
        chunk_size = 512 * 1024
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                raise ImageValidationError(
                    code="FILE_TOO_LARGE",
                    message=(
                        f"This file is larger than the {max_bytes // (1024 * 1024)} MB limit. "
                        "Please upload a smaller image."
                    ),
                    status_code=413,
                )
            chunks.append(chunk)

        image_bytes = b"".join(chunks)
        await file.close()

        metadata = validate_and_inspect_image(image_bytes, max_bytes=max_bytes)
        return await app.state.engine.evaluate(image_bytes, metadata)

    return app


app = create_app()
