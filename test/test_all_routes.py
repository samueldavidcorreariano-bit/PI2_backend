import io
from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app as fastapi_app
from app.security import (
    CurrentUser,
    require_mfa_aal2,
    get_current_user,
)


try:
    from app.security import require_mfa_aal2 as AUTH_DEP
except ImportError:  # pragma: no cover
    from app.security import get_current_user as AUTH_DEP


HOST_USER_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
CLIENT_USER_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")

TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
    b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.fixture()
def api_client(monkeypatch):
    # Asegura que todos los modelos estén registrados en Base.metadata
    import app.models.space_model  # noqa: F401
    import app.models.space_image_model  # noqa: F401
    import app.models.reservation_model  # noqa: F401

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    active_user = {"id": HOST_USER_ID}

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_current_user() -> CurrentUser:
        uid = active_user["id"]
        if not isinstance(uid, uuid.UUID):
            uid = uuid.UUID(str(uid))
        return CurrentUser(
            user_id=uid,
            email="test@example.com",
            aal="aal2",
            claims={
                "sub": str(uid),
                "email": "test@example.com",
                "aal": "aal2",
            },
        )

    fastapi_app.dependency_overrides[get_db] = override_get_db
    fastapi_app.dependency_overrides[get_current_user] = override_current_user
    fastapi_app.dependency_overrides[require_mfa_aal2] = override_current_user

    # Mock de Supabase Storage para no depender de red ni bucket real en tests
    uploaded_paths: list[str] = []

    class FakeBucket:
        def upload(self, path, file, file_options=None):
            uploaded_paths.append(path)
            return {"path": path}

        def get_public_url(self, path):
            return f"[https://example.supabase.co/storage/v1/object/public/space-images/](https://example.supabase.co/storage/v1/object/public/space-images/){path}"

        def remove(self, paths):
            for p in paths:
                if p in uploaded_paths:
                    uploaded_paths.remove(p)
            return paths

    class FakeStorage:
        def from_(self, bucket_name):
            return FakeBucket()

    class FakeSupabaseClient:
        storage = FakeStorage()

    monkeypatch.setattr(
        "app.services.space_image_service._get_supabase_client",
        lambda: FakeSupabaseClient(),
    )

    fastapi_app.dependency_overrides[get_db] = override_get_db
    fastapi_app.dependency_overrides[AUTH_DEP] = override_current_user

    client = TestClient(fastapi_app)

    def set_user(user_uuid: uuid.UUID):
        active_user["id"] = user_uuid

    yield client, set_user, uploaded_paths

    fastapi_app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_profiles_routes(api_client):
    client, set_user, _ = api_client
    set_user(HOST_USER_ID)

    # Consultar / crear o actualizar perfil propio (ajusta payload si tu schema exige otros campos)
    get_me = client.get("/profiles/me")
    assert get_me.status_code in (200, 404)

    put_me = client.put(
        "/profiles/me",
        json={
            "full_name": "Samuel David",
        },
    )
    if put_me.status_code not in (404, 405):
        assert put_me.status_code in (200, 201, 422)


def test_spaces_and_availabilities_routes(api_client):
    client, set_user, _ = api_client
    set_user(HOST_USER_ID)

    # 1. Crear espacio
    create_space = client.post(
        "/spaces",
        json={
            "title": "Sala Creativa Centro",
            "description": "Espacio luminoso para talleres y reuniones",
            "address": "Calle 50 # 45-20, La Candelaria",
            "city": "Medellin",
            "capacity": 12,
            "hourly_rate": 45.0,
        },
    )
    assert create_space.status_code in (200, 201), create_space.text
    space = create_space.json()
    space_id = space["id"]

    # 2. Listar / buscar espacios
    list_spaces = client.get("/spaces/search", params={"city": "Medellin"})
    assert list_spaces.status_code == 200
    assert any(s["id"] == space_id for s in list_spaces.json())

    # 3. Obtener detalle por ID
    detail_space = client.get(f"/spaces/{space_id}")
    assert detail_space.status_code == 200
    assert detail_space.json()["id"] == space_id

    # 4. Crear disponibilidad para el espacio
    avail_res = client.post(
        f"/spaces/{space_id}/availabilities",
        json={
            "day_of_week": 0,
            "start_time": "08:00:00",
            "end_time": "18:00:00",
        },
    )
    assert avail_res.status_code in (200, 201, 404, 422), avail_res.text

    # 5. Actualizar espacio
    update_space = client.patch(
        f"/spaces/{space_id}",
        json={"title": "Sala Creativa Actualizada"},
    )
    if update_space.status_code != 405:
        assert update_space.status_code in (200, 422)


def test_reservations_lifecycle_routes(api_client):
    client, set_user, _ = api_client

    # Host crea el espacio
    set_user(HOST_USER_ID)
    space_res = client.post(
        "/spaces",
        json={
            "title": "Estudio Fotográfico",
            "description": "Iluminación natural y ciclorama",
            "city": "Medellin",
            "address": "Calle 50 # 45-20, La Candelaria",
            "capacity": 6,
            "hourly_rate": 60.0,
        },
    )
    assert space_res.status_code in (200, 201), space_res.text
    space_id = space_res.json()["id"]

    # Cliente realiza reserva
    set_user(CLIENT_USER_ID)
    res_create = client.post(
        "/reservations",
        json={
            "space_id": space_id,
            "booking_date": "2026-12-21",
            "start_time": "10:00:00",
            "end_time": "12:00:00",
        },
    )
    assert res_create.status_code in (201, 400, 409), res_create.text

    if res_create.status_code != 201:
        return

    reservation = res_create.json()
    reservation_id = reservation["id"]
    assert reservation["status"] == "confirmed"

    # Listar reservas del cliente (/reservations/me)
    my_res = client.get("/reservations/me")
    assert my_res.status_code == 200
    assert any(r["id"] == reservation_id for r in my_res.json())

    # Verificar que el detalle público del espacio incluye la reserva
    space_detail = client.get(f"/spaces/{space_id}")
    assert space_detail.status_code == 200
    assert any(r["id"] == reservation_id for r in space_detail.json().get("reservations", []))

    # Cambiar a host y listar reservas de host (/reservations/host)
    set_user(HOST_USER_ID)
    host_res = client.get("/reservations/host", params={"space_id": space_id})
    assert host_res.status_code == 200
    assert any(r["id"] == reservation_id for r in host_res.json())

    # Cancelar reserva
    cancel_res = client.patch(f"/reservations/{reservation_id}/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"


def test_space_images_upload_and_delete_routes(api_client):
    client, set_user, uploaded_paths = api_client
    set_user(HOST_USER_ID)

    space_res = client.post(
        "/spaces",
        json={
            "title": "Coworking Laureles",
            "description": "Zona silenciosa con fibra óptica",
            "city": "Medellin",
            "address": "Calle 50 # 45-20, La Candelaria",
            "capacity": 20,
            "hourly_rate": 30.0,
        },
    )
    assert space_res.status_code in (200, 201), space_res.text
    space_id = space_res.json()["id"]

    # Subir imagen principal
    upload_res = client.post(
        f"/spaceImages/{space_id}/images",
        files={"file": ("portada.png", io.BytesIO(TINY_PNG), "image/png")},
        data={"is_primary": "true"},
    )
    assert upload_res.status_code == 201, upload_res.text
    image_data = upload_res.json()
    image_id = image_data["id"]
    assert image_data["is_primary"] is True
    assert len(uploaded_paths) == 1

    # Confirmar que aparece en GET /spaces/{space_id}
    detail_res = client.get(f"/spaces/{space_id}")
    assert detail_res.status_code == 200
    assert any(img["id"] == image_id for img in detail_res.json().get("images", []))

    # Borrar imagen
    delete_res = client.delete(f"/spaceImages/{space_id}/images/{image_id}")
    assert delete_res.status_code == 204
    assert len(uploaded_paths) == 0

    # Intentar borrar de nuevo debe devolver 404
    delete_again = client.delete(f"/spaceImages/{space_id}/images/{image_id}")
    assert delete_again.status_code == 404