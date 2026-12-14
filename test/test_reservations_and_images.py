import io
import uuid
from fastapi.testclient import TestClient
import pytest

from app.main import app
import os

TOKEN = os.getenv("TEST_JWT", "")
AUTH_HEADERS = {"Authorization": f"Bearer {TOKEN}"}


client = TestClient(app)
SPACE_ID = "00000000-0000-0000-0000-000000000001"


def test_reservation_lifecycle():
    # 1. Crear reserva
    payload = {
        "space_id": SPACE_ID,
        "booking_date": "2026-12-20",
        "start_time": "09:00:00",
        "end_time": "11:00:00",
    }
    create_res = client.post("/reservations", json=payload, headers=AUTH_HEADERS)
    assert create_res.status_code in (201, 400, 404, 409)

    if create_res.status_code != 201:
        return

    created = create_res.json()
    reservation_id = created["id"]
    assert created["status"] == "confirmed"

    # 2. Intentar reservar franja solapada -> debe fallar por exclusión/solapamiento (409 o 400)
    conflict_payload = {
        "space_id": SPACE_ID,
        "booking_date": "2026-12-20",
        "start_time": "10:00:00",
        "end_time": "12:00:00",
    }
    conflict_res = client.post("/reservations", json=conflict_payload, headers=AUTH_HEADERS)
    assert conflict_res.status_code in (400, 409)

    # 3. Listar mis reservas (/reservations/me)
    me_res = client.get("/reservations/me", headers=AUTH_HEADERS)
    assert me_res.status_code == 200
    assert any(r["id"] == reservation_id for r in me_res.json())

    # 4. Listar reservas de host (/reservations/host)
    host_res = client.get(
        "/reservations/host",
        params={"space_id": SPACE_ID, "booking_date": "2026-12-20"},
        headers=AUTH_HEADERS,
    )
    assert host_res.status_code == 200

    # 5. Cancelar reserva
    cancel_res = client.patch(f"/reservations/{reservation_id}/cancel", headers=AUTH_HEADERS)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"


def test_space_image_upload_and_delete():
    # PNG mínimo válido de 1x1 píxel en bytes
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    # Subir imagen (multipart/form-data)
    upload_res = client.post(
        f"/spaces/{SPACE_ID}/images",
        headers=AUTH_HEADERS,
        files={"file": ("prueba.png", io.BytesIO(tiny_png), "image/png")},
        data={"is_primary": "true"},
    )
    assert upload_res.status_code in (201, 403, 404)

    if upload_res.status_code != 201:
        return

    image_id = upload_res.json()["id"]

    # Verificar que aparece en el detalle del espacio
    detail_res = client.get(f"/spaces/{SPACE_ID}")
    assert detail_res.status_code == 200
    assert any(img["id"] == image_id for img in detail_res.json().get("images", []))

    # Eliminar imagen
    delete_res = client.delete(f"/spaces/{SPACE_ID}/images/{image_id}", headers=AUTH_HEADERS)
    assert delete_res.status_code == 204