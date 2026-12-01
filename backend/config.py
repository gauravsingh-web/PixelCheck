from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    frontend_origin: str = Field(
        default="http://localhost:3000,https://pixel-check-smoky.vercel.app",
        validation_alias="FRONTEND_ORIGIN",
    )
    local_model_id: str = Field(
        default="",
        validation_alias="LOCAL_MODEL_ID",
    )
    enable_local_model: bool = Field(
        default=False,
        validation_alias="ENABLE_LOCAL_MODEL",
    )
    hf_api_token: str = Field(default="", validation_alias="HF_API_TOKEN")
    hf_api_model_id: str = Field(
        default="prithivMLmods/deepfake-detector-model-v1",
        validation_alias="HF_API_MODEL_ID",
    )
    reality_defender_api_key: str = Field(
        default="",
        validation_alias="REALITY_DEFENDER_API_KEY",
    )
    sightengine_user: str = Field(default="", validation_alias="SIGHTENGINE_USER")
    sightengine_secret: str = Field(default="", validation_alias="SIGHTENGINE_SECRET")
    external_api_url: str = Field(default="", validation_alias="EXTERNAL_API_URL")
    external_api_key: str = Field(default="", validation_alias="EXTERNAL_API_KEY")
    external_api_auth_header: str = Field(
        default="Authorization",
        validation_alias="EXTERNAL_API_AUTH_HEADER",
    )
    external_api_auth_prefix: str = Field(
        default="Bearer",
        validation_alias="EXTERNAL_API_AUTH_PREFIX",
    )
    external_api_score_path: str = Field(
        default="score",
        validation_alias="EXTERNAL_API_SCORE_PATH",
    )
    provider_weights: str = Field(
        default="reality_defender:0.6,forensics:0.2,external:0.2",
        validation_alias="PROVIDER_WEIGHTS",
    )

    max_file_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    provider_timeout_seconds: float = 20.0
    rate_limit: str = "20/minute"

    @property
    def allowed_origins(self) -> list[str]:
        origins = [
            item.strip().rstrip("/")
            for item in self.frontend_origin.split(",")
            if item.strip()
        ]
        return origins or ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
