from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import require_mfa_aal2  # ajusta a tu dependencia actual de usuario/auth
from app.schemas.reservation_schema import ReservationCreate, ReservationResponse
from app.services.reservation_service import (
    cancel_reservation,
    create_reservation,
    list_host_reservations,
    list_user_reservations,
)

router = APIRouter(
    prefix="/reservations",
    tags=["Reservations"],
)


def _to_uuid(value: uuid.UUID | str) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


@router.post(
    "",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reservation_endpoint(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    """Confirma al instante una reserva para el usuario autenticado."""
    return create_reservation(
        db=db,
        space_id=payload.space_id,
        user_id=_to_uuid(current_user.user_id),
        booking_date=payload.booking_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )


@router.get(
    "/me",
    response_model=list[ReservationResponse],
)
def get_my_reservations_endpoint(
    upcoming_only: bool = Query(
        default=False,
        description="Si es true, devuelve solo reservas desde la fecha actual en adelante.",
    ),
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    """Lista las reservas realizadas por el usuario autenticado."""
    return list_user_reservations(
        db=db,
        user_id=_to_uuid(current_user.user_id),
        upcoming_only=upcoming_only,
    )


@router.get(
    "/host",
    response_model=list[ReservationResponse],
)
def get_host_reservations_endpoint(
    space_id: uuid.UUID | None = Query(
        default=None,
        description="Filtra las reservas a un espacio específico del host.",
    ),
    booking_date: date | None = Query(
        default=None,
        description="Filtra las reservas por fecha exacta (YYYY-MM-DD).",
    ),
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    """Lista las reservas de los espacios pertenecientes al host autenticado."""
    return list_host_reservations(
        db=db,
        host_id=_to_uuid(current_user.user_id),
        space_id=space_id,
        booking_date=booking_date,
    )


@router.patch(
    "/{reservation_id}/cancel",
    response_model=ReservationResponse,
)
def cancel_reservation_endpoint(
    reservation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    """Cancela una reserva si el usuario es el cliente o el dueño del espacio."""
    return cancel_reservation(
        db=db,
        reservation_id=reservation_id,
        actor_id=_to_uuid(current_user.user_id),
    )