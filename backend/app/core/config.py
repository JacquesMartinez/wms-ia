from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída del entorno o de .env (ver .env.example)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://wms:wms@localhost:5432/wms"
    jwt_secret: str = "cambia-esto-por-un-valor-largo-aleatorio"
    jwt_expire_minutes: int = 480
    cors_origins: str = "http://localhost:5173"
    llm_provider: str = "openrouter"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = ""
    llm_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    @field_validator("llm_provider")
    @classmethod
    def _proveedor_valido(cls, valor: str) -> str:
        if valor not in {"openrouter", "ollama", "mock"}:
            raise ValueError("LLM_PROVIDER debe ser openrouter, ollama o mock")
        return valor

    @property
    def cors_origins_lista(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
