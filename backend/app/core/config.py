import logging
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

JWT_SECRET_POR_DEFECTO = "cambia-esto-por-un-valor-largo-aleatorio"
logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Configuración leída del entorno o de .env (ver .env.example).

    Se busca el .env de la raíz del repo (al correr desde backend/) y el del directorio
    actual; las variables de entorno reales siempre tienen prioridad.
    """

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    entorno: str = "desarrollo"
    database_url: str = "postgresql+psycopg://wms:wms@localhost:5432/wms"
    mcp_database_url: str = ""
    jwt_secret: str = "cambia-esto-por-un-valor-largo-aleatorio"
    jwt_expira_min: int = 480
    cors_origins: str = "http://localhost:5173"
    llm_provider: str = "openrouter"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_timeout_s: int = 30
    ollama_base_url: str = "http://localhost:11434"
    chat_limite_por_minuto: int = 20
    app_url: str = "http://localhost:5173"
    log_level: str = "INFO"
    zona_horaria: str = "America/Panama"

    @field_validator("llm_provider")
    @classmethod
    def _proveedor_valido(cls, valor: str) -> str:
        if valor not in {"openrouter", "ollama", "mock"}:
            raise ValueError("LLM_PROVIDER debe ser openrouter, ollama o mock")
        return valor

    @field_validator("zona_horaria")
    @classmethod
    def _zona_valida(cls, valor: str) -> str:
        try:
            ZoneInfo(valor)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(
                "ZONA_HORARIA debe ser una zona IANA, p. ej. America/Panama"
            ) from error
        return valor

    @field_validator("entorno")
    @classmethod
    def _entorno_valido(cls, valor: str) -> str:
        if valor not in {"desarrollo", "pruebas", "produccion"}:
            raise ValueError("ENTORNO debe ser desarrollo, pruebas o produccion")
        return valor

    @model_validator(mode="after")
    def _secreto_jwt_seguro(self) -> "Settings":
        debil = self.jwt_secret == JWT_SECRET_POR_DEFECTO or len(self.jwt_secret.encode()) < 32
        if debil and self.entorno == "produccion":
            raise ValueError(
                "JWT_SECRET debe ser un valor propio de al menos 32 bytes en producción"
            )
        if debil:
            logger.warning("JWT_SECRET es débil o el valor por defecto: úsalo solo en desarrollo")
        return self

    @field_validator("cors_origins")
    @classmethod
    def _sin_comodin(cls, valor: str) -> str:
        if "*" in valor:
            raise ValueError("CORS_ORIGINS no admite '*': indica los dominios separados por coma")
        return valor

    @property
    def cors_origins_lista(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
