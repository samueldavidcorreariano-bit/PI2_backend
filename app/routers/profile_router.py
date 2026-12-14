from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.profile_scheme import ProfileResponse, ProfileUpdate
from app.security import CurrentUser, get_current_user, require_mfa_aal2
from app.services.profile_service import get_or_create_profile, update_profile

# ruta para los perfiles de usuario con prefijo "/profiles"
router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/me", response_model=ProfileResponse)
def read_my_profile_endpoint(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    return get_or_create_profile(db, current_user)


@router.put("/me", response_model=ProfileResponse)
def update_my_profile_endpoint(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_mfa_aal2),
):
    profile = get_or_create_profile(db, current_user)
    return update_profile(db, profile, payload)