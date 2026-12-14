import uuid
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import require_mfa_aal2
from app.services.space_image_service import upload_space_image, delete_space_image

router = APIRouter(prefix="/spaceImages", tags=["space_images"])

@router.post("/{space_id}/images", status_code=status.HTTP_201_CREATED)
def upload_space_image_endpoint(
    space_id: uuid.UUID,
    file: UploadFile = File(...),
    is_primary: bool = Form(default=False),
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    return upload_space_image(
        db=db,
        space_id=space_id,
        user_id=uuid.UUID(str(current_user.user_id)),
        file=file,
        is_primary=is_primary,
    )

@router.delete(
    "/{space_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_space_image_endpoint(
    space_id: uuid.UUID,
    image_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user=Depends(require_mfa_aal2),
):
    delete_space_image(
        db=db,
        space_id=space_id,
        image_id=image_id,
        user_id=uuid.UUID(str(current_user.user_id)),
    )
    return None