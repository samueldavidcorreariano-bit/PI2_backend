from datetime import date, datetime, time, timezone, timedelta
from decimal import Decimal
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.space_model import SpaceDB, SpaceAvailabilityDB
from app.models.reservation_model import ReservationDB 


def _normalize_naive_time(t: time) -> time:
    if t.tzinfo is not None and t.tzinfo.utcoffset(None) is not None:
        # Convierte a UTC y descarta tzinfo para comparar en igualdad de condiciones
        from datetime import datetime, date
        utc_dt = datetime.combine(date(2000, 1, 1), t).astimezone(timezone.utc)
        return utc_dt.time().replace(tzinfo=None)
    return t.replace(tzinfo=None)

def _now_comparable_naive(reference_time: time) -> datetime:
    """Devuelve la hora actual alineada como naive para comparar con booking_date + start_time."""
    now_dt = datetime.now()
    if reference_time.tzinfo is not None and reference_time.tzinfo.utcoffset(None) is not None:
        now_dt = datetime.now(reference_time.tzinfo).replace(tzinfo=None)
    return now_dt

def _to_uuid(value: uuid.UUID | str) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _times_overlap(
    start_a: time, end_a: time, start_b: time, end_b: time
) -> bool:
    """Dos intervalos [start, end) se solapan si start_a < end_b y end_a > start_b."""
    return start_a < end_b and end_a > start_b


def create_reservation(
    db: Session,
    *,
    space_id: uuid.UUID | str,
    user_id: uuid.UUID | str,
    booking_date: date,
    start_time: time,
    end_time: time,
) -> ReservationDB:
    """Selecciona fecha y franja horaria disponible y confirma la reserva al instante."""
    space_uuid = _to_uuid(space_id)
    user_uuid = _to_uuid(user_id)

    norm_start = _normalize_naive_time(start_time)
    norm_end = _normalize_naive_time(end_time)

    if norm_start >= norm_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La hora de inicio debe ser menor que la hora de fin.",
        )

    if booking_date < date.today():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pueden crear reservas en fechas pasadas.",
        )

    # Bloquea la fila del espacio durante la transacción para reducir condiciones de carrera
    space = db.scalar(
        select(SpaceDB)
        .where(SpaceDB.id == space_uuid)
        .with_for_update()
    )
    if space is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El espacio no existe.",
        )

    if not space.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El espacio no está disponible actualmente.",
        )

    # 0 = Lunes ... 6 = Domingo (coincide con day_of_week 0..6)
    target_day = booking_date.weekday()

    availabilities = list(
        db.scalars(
            select(SpaceAvailabilityDB).where(
                SpaceAvailabilityDB.space_id == space_uuid,
                SpaceAvailabilityDB.day_of_week == target_day,
            )
        )
    )

    fits_availability = any(
        slot.start_time <= norm_start and slot.end_time >= norm_end
        for slot in availabilities
    )
    if not fits_availability:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La franja horaria seleccionada no está disponible para ese día.",
        )

    # Verifica que no haya otra reserva confirmada/activa que se cruce en esa fecha
    existing_reservations = list(
        db.scalars(
            select(ReservationDB).where(
                ReservationDB.space_id == space_uuid,
                ReservationDB.booking_date == booking_date,
                ReservationDB.status != "cancelled",  
            )
        )
    )

    for existing in existing_reservations:
        if _times_overlap(
            norm_start, norm_end, existing.start_time, existing.end_time
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe una reserva en esa fecha que se solapa con la franja elegida.",
            )

    # Cálculo del total según duración en horas y hourly_rate
    start_minutes = norm_start.hour * 60 + norm_start.minute
    end_minutes = norm_end.hour * 60 + norm_end.minute
    duration_hours = Decimal(end_minutes - start_minutes) / Decimal(60)
    total_price = (space.hourly_rate * duration_hours).quantize(Decimal("0.01"))

    reservation = ReservationDB(
        space_id=space_uuid,
        user_id=user_uuid,
        booking_date=booking_date,
        start_time=norm_start,
        end_time=norm_end,
        status="confirmed",
        total_price=total_price,  # quítalo si tu modelo no tiene esta columna
    )

    db.add(reservation)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se pudo confirmar la reserva por un conflicto de disponibilidad.",
        ) from exc

    db.refresh(reservation)
    return reservation

def list_user_reservations(
    db: Session,
    *,
    user_id: uuid.UUID | str,
    upcoming_only: bool = False,
) -> list[ReservationDB]:
    """Obtiene las reservas realizadas por un usuario."""
    user_uuid = _to_uuid(user_id)

    stmt = select(ReservationDB).where(ReservationDB.user_id == user_uuid)

    if upcoming_only:
        stmt = stmt.where(ReservationDB.booking_date >= date.today())

    stmt = stmt.order_by(
        ReservationDB.booking_date.desc(),
        ReservationDB.start_time.asc(),
    )

    return list(db.scalars(stmt).all())

def list_host_reservations(
    db: Session,
    *,
    host_id: uuid.UUID | str,
    space_id: uuid.UUID | str | None = None,
    booking_date: date | None = None,
) -> list[ReservationDB]:
    """Obtiene las reservas existentes en los espacios pertenecientes a un host."""
    host_uuid = _to_uuid(host_id)

    stmt = (
        select(ReservationDB)
        .join(SpaceDB, SpaceDB.id == ReservationDB.space_id)
        .where(SpaceDB.host_id == host_uuid)
    )

    if space_id is not None:
        space_uuid = _to_uuid(space_id)
        # Verifica explícitamente si el espacio existe y pertenece al host
        owned_space = db.scalar(
            select(SpaceDB).where(
                SpaceDB.id == space_uuid,
                SpaceDB.host_id == host_uuid,
            )
        )
        if owned_space is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El espacio no existe o no pertenece al host.",
            )
        stmt = stmt.where(ReservationDB.space_id == space_uuid)

    if booking_date is not None:
        stmt = stmt.where(ReservationDB.booking_date == booking_date)

    stmt = stmt.order_by(
        ReservationDB.booking_date.asc(),
        ReservationDB.start_time.asc(),
    )

    return list(db.scalars(stmt).all())

def cancel_reservation(
    db: Session,
    *,
    reservation_id: uuid.UUID | str,
    actor_id: uuid.UUID | str,
) -> ReservationDB:
    """Cancela una reserva si es el cliente o el dueño del espacio (dueño: >= 1h de anticipación)."""
    reservation_uuid = _to_uuid(reservation_id)
    actor_uuid = _to_uuid(actor_id)

    stmt = (
        select(ReservationDB, SpaceDB)
        .join(SpaceDB, SpaceDB.id == ReservationDB.space_id)
        .where(ReservationDB.id == reservation_uuid)
        .with_for_update()
    )
    row = db.execute(stmt).first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La reserva no existe.",
        )

    reservation, space = row

    is_customer = reservation.user_id == actor_uuid
    is_host = space.host_id == actor_uuid

    if not is_customer and not is_host:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para cancelar esta reserva.",
        )

    if reservation.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La reserva ya se encuentra cancelada.",
        )

    # Si actúa como dueño (y no es él mismo quien reservó), exige al menos 1 hora de anticipación
    if is_host and not is_customer:
        reservation_start = datetime.combine(
            reservation.booking_date,
            reservation.start_time,
        )
        current_dt = _now_comparable_naive(reservation.start_time)
        min_notice_deadline = reservation_start - timedelta(hours=1)

        if current_dt > min_notice_deadline:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El dueño del espacio solo puede cancelar con al menos 1 hora de anticipación.",
            )

    reservation.status = "cancelled"
    db.add(reservation)
    db.commit()
    db.refresh(reservation)

    return reservation