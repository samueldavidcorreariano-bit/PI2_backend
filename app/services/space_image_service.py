from pathlib import Path
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from supabase import Client, create_client

from app.config import settings
from app.models.space_image_model import SpaceImageDB
from app.models.space_model import SpaceDB

ALLOWED_MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
BUCKET_NAME = "space-images"


def _get_supabase_client() -> Client:
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)


def upload_space_image(
    db: Session,
    *,
    space_id: uuid.UUID,
    user_id: uuid.UUID,
    file: UploadFile,
    is_primary: bool = False,
) -> SpaceImageDB:
    space = db.scalar(select(SpaceDB).where(SpaceDB.id == space_id))
    if space is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El espacio no existe.",
        )

    if space.host_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el dueño del espacio puede subir imágenes.",
        )

    if file.content_type not in ALLOWED_MIME_TO_EXT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato no permitido. Usa JPEG, PNG o WEBP.",
        )

    content = file.file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo está vacío.",
        )

    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La imagen supera el límite de 5 MB.",
        )

    ext = ALLOWED_MIME_TO_EXT[file.content_type] or Path(file.filename or "").suffix.lower()
    storage_path = f"spaces/{space_id}/{uuid.uuid4()}{ext}"

    supabase = _get_supabase_client()
    supabase.storage.from_(BUCKET_NAME).upload(
        path=storage_path,
        file=content,
        file_options={
            "content-type": file.content_type,
            "upsert": "false",
        },
    )

    public_url = supabase.storage.from_(BUCKET_NAME).get_public_url(storage_path)

    if is_primary:
        existing_images = list(
            db.scalars(select(SpaceImageDB).where(SpaceImageDB.space_id == space_id))
        )
        for img in existing_images:
            img.is_primary = False

    space_image = SpaceImageDB(
        space_id=space_id,
        image_url=public_url,
        storage_path=storage_path,
        is_primary=is_primary,
    )
    db.add(space_image)
    db.commit()
    db.refresh(space_image)

    return space_image

def delete_space_image(
    db: Session,
    *,
    space_id: uuid.UUID,
    image_id: uuid.UUID,
    user_id: uuid.UUID,
) -> None:
    space = db.scalar(select(SpaceDB).where(SpaceDB.id == space_id))
    if space is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El espacio no existe.",
        )

    if space.host_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el dueño del espacio puede eliminar imágenes.",
        )

    space_image = db.scalar(
        select(SpaceImageDB).where(
            SpaceImageDB.id == image_id,
            SpaceImageDB.space_id == space_id,
        )
    )
    if space_image is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La imagen no existe en este espacio.",
        )

    was_primary = space_image.is_primary
    storage_path = space_image.storage_path

    supabase = _get_supabase_client()
    try:
        supabase.storage.from_(BUCKET_NAME).remove([storage_path])
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo eliminar el archivo en el almacenamiento externo.",
        ) from exc

    db.delete(space_image)
    db.flush()

    if was_primary:
        next_image = db.scalar(
            select(SpaceImageDB)
            .where(SpaceImageDB.space_id == space_id)
            .order_by(SpaceImageDB.display_order.asc(), SpaceImageDB.created_at.asc())
        )
        if next_image is not None:
            next_image.is_primary = True

    db.commit()