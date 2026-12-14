import uuid
from datetime import date, datetime, time, timezone
from fastapi import HTTPException, status
from sqlalchemy import select, and_
from sqlalchemy.orm import Session, selectinload
from typing import Sequence
from app.models.space_model import SpaceDB, SpaceAvailabilityDB
from app.schemas.space_schema import SpaceCreate, SpaceUpdate

from sqlalchemy.exc import IntegrityError

def _normalize_time_for_db(t: time | None) -> time | None:
    # Normaliza `datetime.time` a naive para evitar conflictos con columnas `Time` sin tz.
    if t is None:
        return None
    if t.tzinfo is not None and t.tzinfo.utcoffset(None) is not None:
        utc_dt = datetime.combine(date(2000, 1, 1), t).astimezone(timezone.utc)
        return utc_dt.time().replace(tzinfo=None)
    return t.replace(tzinfo=None)


def search_spaces(
    db: Session,
    *,
    city: str | None = None,
    days_of_week: Sequence[int] | None = None,
    start_time: time | None = None,
    end_time: time | None = None,
    min_capacity: int | None = None,
    only_active: bool = True,
) -> list[SpaceDB]:
    # Busca espacios filtrando por ciudad, días disponibles, franja horaria y capacidad mínima.
    norm_start = _normalize_time_for_db(start_time)
    norm_end = _normalize_time_for_db(end_time)

    if (norm_start is None) ^ (norm_end is None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debes indicar tanto start_time como end_time para filtrar por franja horaria.",
        )

    if norm_start is not None and norm_end is not None and norm_start >= norm_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_time debe ser menor que end_time.",
        )

    if days_of_week:
        invalid_days = [d for d in days_of_week if d < 0 or d > 6]
        if invalid_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Los días de la semana deben estar entre 0 y 6.",
            )

    if min_capacity is not None and min_capacity < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La capacidad mínima debe ser mayor o igual a 1.",
        )

    stmt = select(SpaceDB)

    if only_active:
        stmt = stmt.where(SpaceDB.is_active.is_(True))

    if city and city.strip():
        stmt = stmt.where(SpaceDB.city.ilike(f"%{city.strip()}%"))

    if min_capacity is not None:
        stmt = stmt.where(SpaceDB.capacity >= min_capacity)

    availability_conditions = []
    if days_of_week:
        availability_conditions.append(
            SpaceAvailabilityDB.day_of_week.in_(list(set(days_of_week)))
        )
    if norm_start is not None and norm_end is not None:
        availability_conditions.append(
            and_(
                SpaceAvailabilityDB.start_time <= norm_start,
                SpaceAvailabilityDB.end_time >= norm_end,
            )
        )

    if availability_conditions:
        stmt = stmt.join(
            SpaceAvailabilityDB, SpaceAvailabilityDB.space_id == SpaceDB.id
        ).where(*availability_conditions)

    stmt = stmt.order_by(SpaceDB.created_at.desc()).distinct()

    return list(db.scalars(stmt).all())

def create_space(
    db: Session,
    host_id: uuid.UUID,
    space_in: SpaceCreate,
) -> SpaceDB:
    """Crea un espacio nuevo asociado al host autenticado junto con sus horarios."""
    space = SpaceDB(
        host_id=host_id,
        title=space_in.title,
        description=space_in.description,
        address=space_in.address,
        city=space_in.city,
        capacity=space_in.capacity,
        hourly_rate=space_in.hourly_rate,
        availabilities=[
            SpaceAvailabilityDB(
                day_of_week=slot.day_of_week,
                start_time=slot.start_time,
                end_time=slot.end_time,
            )
            for slot in space_in.availabilities
        ],
    )

    db.add(space)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflicto de integridad al crear el espacio o sus horarios (posible franja duplicada o perfil inexistente).",
        ) from exc

    db.refresh(space)
    return space
    
def get_space_by_id(db: Session, space_id: uuid.UUID) -> SpaceDB:
    """Busca un espacio por su ID; lanza 404 si no existe."""
    stmt = (
        select(SpaceDB)
        .options(
            selectinload(SpaceDB.availabilities),
            selectinload(SpaceDB.reservations),
            selectinload(SpaceDB.images),
                )
        .where(SpaceDB.id == space_id)
    )
    space = db.scalars(stmt).first()
    if space is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Espacio no encontrado.",
        )
    return space


def get_spaces_by_host(db: Session, host_id: uuid.UUID) -> list[SpaceDB]:
    """Devuelve todos los espacios publicados por un host específico."""
    stmt = (
        select(SpaceDB)
        .options(
                selectinload(SpaceDB.availabilities),
                selectinload(SpaceDB.reservations),
                )
        .where(SpaceDB.host_id == host_id)
        .order_by(SpaceDB.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def update_space(
    db: Session,
    space_id: uuid.UUID,
    host_id: uuid.UUID,
    space_in: SpaceUpdate,
) -> SpaceDB:
    """Actualiza un espacio verificando que pertenezca al host autenticado."""
    space = get_space_by_id(db, space_id)

    if space.host_id != host_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para modificar este espacio.",
        )

    update_data = space_in.model_dump(exclude_unset=True)
    new_availabilities = update_data.pop("availabilities", None)

    for field, value in update_data.items():
        setattr(space, field, value)

    if new_availabilities is not None:
        # Reemplaza las franjas existentes aprovechando cascade="all, delete-orphan"
        space.availabilities.clear()
        for slot in new_availabilities:
            space.availabilities.append(
                SpaceAvailabilityDB(
                    day_of_week=slot["day_of_week"],
                    start_time=slot["start_time"],
                    end_time=slot["end_time"],
                )
            )

    db.commit()
    db.refresh(space)
    return space


def delete_space(db: Session, space_id: uuid.UUID, host_id: uuid.UUID) -> None:
    """Elimina un espacio verificando que pertenezca al host autenticado."""
    space = get_space_by_id(db, space_id)

    if str(space.host_id) != host_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"No tienes permiso para eliminar este espacio.",
        )

    db.delete(space)
    db.commit()