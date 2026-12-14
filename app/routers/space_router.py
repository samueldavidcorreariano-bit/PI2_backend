import uuid
from datetime import time
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from typing import Annotated
from app.database import get_db  
from app.schemas.space_schema import SpaceCreate, SpaceResponse, SpaceUpdate
from app.security import CurrentUser, get_current_user, require_mfa_aal2 
from app.services.space_service import (
    create_space,
    delete_space,
    get_space_by_id,
    get_spaces_by_host,
    update_space,
    search_spaces
)

router = APIRouter(prefix="/spaces", tags=["Spaces"])


@router.post(
    "",
    response_model=SpaceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_space_endpoint(
    space_in: SpaceCreate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_mfa_aal2),
) -> SpaceResponse:
    """Crea un espacio nuevo. Requiere sesión autenticada con MFA (AAL2)."""
    return create_space(db=db, host_id=current_user.user_id, space_in=space_in)

@router.get("/search", response_model=list[SpaceResponse])
def search_spaces_endpoint(
    city: Annotated[str | None, Query(description="Filtrar por ciudad (búsqueda parcial)")] = None,
    days_of_week: Annotated[
        list[int] | None,
        Query(description="Días disponibles (0=Lunes ... 6=Domingo). Ej: ?days_of_week=0&days_of_week=2"),
    ] = None,
    start_time: Annotated[time | None, Query(description="Hora inicio de la franja (HH:MM[:SS])")] = None,
    end_time: Annotated[time | None, Query(description="Hora fin de la franja (HH:MM[:SS])")] = None,
    min_capacity: Annotated[int | None, Query(ge=1, description="Capacidad mínima del espacio")] = None,
    db: Session = Depends(get_db),
):
    return search_spaces(
        db=db,
        city=city,
        days_of_week=days_of_week,
        start_time=start_time,
        end_time=end_time,
        min_capacity=min_capacity,
    )

@router.get("/my-spaces", response_model=list[SpaceResponse])
def list_my_spaces_endpoint(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[SpaceResponse]:
    """Devuelve los espacios publicados por el usuario autenticado."""
    return get_spaces_by_host(db=db, host_id=current_user.user_id)


@router.get("/host/{host_id}", response_model=list[SpaceResponse])
def list_spaces_by_host_endpoint(
    host_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[SpaceResponse]:
    """Devuelve los espacios públicos de un host específico."""
    return get_spaces_by_host(db=db, host_id=host_id)


@router.get("/{space_id}", response_model=SpaceResponse)
def read_space_endpoint(
    space_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SpaceResponse:
    """Obtiene el detalle de un espacio por su ID."""
    return get_space_by_id(db=db, space_id=space_id)


@router.patch("/{space_id}", response_model=SpaceResponse)
def patch_space_endpoint(
    space_id: uuid.UUID,
    space_in: SpaceUpdate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_mfa_aal2),
) -> SpaceResponse:
    """Actualiza un espacio propio. Requiere MFA (AAL2) y ser el host."""
    return update_space(
        db=db,
        space_id=space_id,
        host_id=current_user.user_id,
        space_in=space_in,
    )

@router.delete("/{space_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_space_endpoint(
    space_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_mfa_aal2),
) -> None:
    """Elimina un espacio propio. Requiere MFA (AAL2) y ser el host."""
    delete_space(db=db, space_id=space_id, host_id=current_user.user_id)