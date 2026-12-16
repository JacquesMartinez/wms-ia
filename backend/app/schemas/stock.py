from pydantic import BaseModel

from app.schemas.comun import DecimalJson
from app.schemas.ubicaciones import NivelOut, ProductoRef


class StockOut(BaseModel):
    producto: ProductoRef
    nivel: NivelOut
    cantidad: DecimalJson


class UbicacionStock(BaseModel):
    nivel_id: int
    zona: str
    pasillo: str
    estante: str
    nivel: int
    ruta: str
    cantidad: DecimalJson


class StockProductoOut(BaseModel):
    producto: ProductoRef
    total: DecimalJson
    sin_stock: bool
    ubicaciones: list[UbicacionStock]
