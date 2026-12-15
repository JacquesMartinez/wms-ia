from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES
from app.schemas.dashboard import AlertaOut, DashboardOut
from app.services import dashboard_service as svc

router = APIRouter(tags=["dashboard"], dependencies=[Depends(require_roles(*ROLES))])


@router.get("/alertas/stock-minimo", response_model=list[AlertaOut])
def alertas_stock_minimo(db: Session = Depends(get_db)) -> list[AlertaOut]:
    return svc.alertas_stock_minimo(db)


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    return svc.dashboard(db)
