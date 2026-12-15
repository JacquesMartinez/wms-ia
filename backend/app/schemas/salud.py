from typing import Literal

from pydantic import BaseModel


class SaludOut(BaseModel):
    estado: Literal["ok", "degradado"]
    bd: Literal["ok", "error"]
    llm_proveedor: str
