from datetime import time, timezone
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.space_model import SpaceDB, SpaceAvailabilityDB
from app.schemas.space_schema import AvailabilitySlotBase

def _to_comparable_naive_time(t: time) -> time:
    if t.tzinfo is not None and t.tzinfo.utcoffset(None) is not None:
        # Convierte a UTC y descarta tzinfo para comparar en igualdad de condiciones
        from datetime import datetime, date
        utc_dt = datetime.combine(date(2000, 1, 1), t).astimezone(timezone.utc)
        return utc_dt.time().replace(tzinfo=None)
    return t.replace(tzinfo=None)


def _ranges_overlap(
    start_a: time, end_a: time, start_b: time, end_b: time
) -> bool:
    """Dos intervalos [start, end) se solapan si start_a < end_b y end_a > start_b."""
    a_start = _to_comparable_naive_time(start_a)
    a_end = _to_comparable_naive_time(end_a)
    b_start = _to_comparable_naive_time(start_b)
    b_end = _to_comparable_naive_time(end_b)
    return a_start < b_end and a_end > b_start

def _get_owned_space(db: Session, space_id: uuid.UUID, host_id: uuid.UUID) -> SpaceDB:
    space = db.scalar(select(SpaceDB).where(SpaceDB.id == space_id))
    if space is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El espacio no existe.",
        )
    if space.host_id != host_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para modificar los horarios de este espacio.",
        )
    return space


def add_space_availabilities(
    db: Session,
    space_id: uuid.UUID,
    host_id: uuid.UUID,
    slots_in: list[AvailabilitySlotBase],
) -> list[SpaceAvailabilityDB]:
    """Publica/agrega una o más franjas horarias a un espacio del host."""
    if not slots_in:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debes enviar al menos una franja horaria.",
        )

    _get_owned_space(db=db, space_id=space_id, host_id=host_id)

    # Validar solapamiento dentro del mismo lote entrante
    for i, slot_a in enumerate(slots_in):
        for slot_b in slots_in[i + 1 :]:
            if slot_a.day_of_week == slot_b.day_of_week and _ranges_overlap(
                slot_a.start_time,
                slot_a.end_time,
                slot_b.start_time,
                slot_b.end_time,
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Hay franjas horarias que se solapan entre sí en la misma petición.",
                )

    # Consultar franjas ya existentes en BD para este espacio
    existing_slots = list(
        db.scalars(
            select(SpaceAvailabilityDB).where(SpaceAvailabilityDB.space_id == space_id)
        )
    )

    for new_slot in slots_in:
        for existing in existing_slots:
            if new_slot.day_of_week == existing.day_of_week and _ranges_overlap(
                new_slot.start_time,
                new_slot.end_time,
                existing.start_time,
                existing.end_time,
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"La franja {new_slot.start_time} - {new_slot.end_time} "
                        f"del día {new_slot.day_of_week} se solapa con una franja existente."
                    ),
                )

    created_slots: list[SpaceAvailabilityDB] = []
    for slot in slots_in:
        record = SpaceAvailabilityDB(
            space_id=space_id,
            day_of_week=slot.day_of_week,
            start_time=slot.start_time,
            end_time=slot.end_time,
        )
        db.add(record)
        created_slots.append(record)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        msg = str(exc.orig).lower()
        if "excl_space_availability_overlap" in msg or "uq_space_day_slot" in msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La franja horaria entra en conflicto o se solapa con otra existente.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pudieron guardar las franjas horarias por una restricción de datos.",
        ) from exc

    for record in created_slots:
        db.refresh(record)

    return created_slots


def delete_space_availability(
    db: Session,
    space_id: uuid.UUID,
    availability_id: uuid.UUID,
    host_id: uuid.UUID,
) -> None:
    """Elimina una franja horaria específica de un espacio perteneciente al host."""
    _get_owned_space(db=db, space_id=space_id, host_id=host_id)

    slot = db.scalar(
        select(SpaceAvailabilityDB).where(
            SpaceAvailabilityDB.id == availability_id,
            SpaceAvailabilityDB.space_id == space_id,
        )
    )
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La franja horaria no existe en este espacio.",
        )

    db.delete(slot)
    db.commit()