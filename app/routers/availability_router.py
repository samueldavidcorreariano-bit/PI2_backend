import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import require_mfa_aal2
from app.schemas.space_schema import AvailabilitySlotBase, AvailabilitySlotResponse
from app.services.availability_service import (
    add_space_availabilities,
    delete_space_availability,
)

router = APIRouter(
    prefix="/spaces/{space_id}/availabilities",
    tags=["Space Availabilities"],
)


def _to_uuid(value: uuid.UUID | str) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


@router.post(
    "",
    response_model=list[AvailabilitySlotResponse],
    status_code=status.HTTP_201_CREATED,
)
def publish_space_availabilities_endpoint(
    space_id: uuid.UUID,
    slots_in: list[AvailabilitySlotBase],
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    host_uuid = _to_uuid(current_user.user_id)
    return add_space_availabilities(
        db=db,
        space_id=space_id,
        host_id=host_uuid,
        slots_in=slots_in,
    )


@router.delete(
    "/{availability_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_space_availability_endpoint(
    space_id: uuid.UUID,
    availability_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    host_uuid = _to_uuid(current_user.user_id)
    delete_space_availability(
        db=db,
        space_id=space_id,
        availability_id=availability_id,
        host_id=host_uuid,
    )