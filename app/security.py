from dataclasses import dataclass
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import PyJWKClient
import uuid
from app.config import settings

# modulo de seguridad de la API

bearer_scheme = HTTPBearer(auto_error=True)

jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
jwks_client = PyJWKClient(jwks_url)

# clase para el manejo de un usuario mientrar se autentica
@dataclass
class CurrentUser:
    user_id: uuid.UUID
    email: str | None
    aal: str
    claims: dict

# funcion para veridicar si un usuario viene bien autenticado y devolver un CurrentUser para las rutas de profile_router
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> CurrentUser:
    token = credentials.credentials

    try:
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience="authenticated",
            issuer=f"{settings.supabase_url.rstrip('/')}/auth/v1",
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="El token ha expirado",
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o no autorizado",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sin identificador de usuario",
        )

    return CurrentUser(
        user_id=user_id,
        email=payload.get("email"),
        aal=payload.get("aal", "aal1"),
        claims=payload,
    )


# funcion por si es necesaria una verificacion en dos pasos para la accion
def require_mfa_aal2(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if current_user.aal != "aal2":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere verificación en dos pasos (MFA) activa en la sesión",
        )
    return current_user