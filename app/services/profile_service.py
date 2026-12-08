from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile_model import ProfileDB
from app.schemas.profile_scheme import ProfileCreate, ProfileUpdate
from app.security import CurrentUser


def get_or_create_profile(db: Session, current_user: CurrentUser) -> ProfileDB:
    stmt = select(ProfileDB).where(ProfileDB.id == current_user.user_id)
    profile = db.scalar(stmt)

    if profile is not None:
        return profile

    payload = ProfileCreate(
        id=current_user.user_id,
        email=current_user.email or f"{current_user.user_id}@placeholder.local",
        full_name=current_user.claims.get("user_metadata", {}).get("full_name"),
        is_host=False,
    )
    profile = ProfileDB(
        id=payload.id,
        email=payload.email,
        full_name=payload.full_name,
        is_host=payload.is_host,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def update_profile(db: Session, profile: ProfileDB, data: ProfileUpdate) -> ProfileDB:
    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(profile, field, value)

    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile