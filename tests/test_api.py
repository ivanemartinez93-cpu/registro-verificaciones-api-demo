from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

import bcrypt
import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import AUDIENCE, ISSUER
from app.main import create_app
from checkpoints.modulo1 import app as checkpoint_app


ITEM = {"name": "Control de catálogo", "price": 1, "description": "Caso ficticio de disponibilidad"}
RUN = {
    "scenario": "sequential", "release": "1.0.0", "total": 5,
    "valid": 5, "p95_ms": 320, "limit_ms": 500,
}


@pytest.fixture
def configuration(tmp_path):
    password = token_urlsafe(24)
    settings = Settings(
        _env_file=None,
        secret_key=token_urlsafe(48),
        database_url=f"sqlite:///{tmp_path / 'test.sqlite3'}",
        admin_username="tester",
        admin_password_hash=bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=4)).decode(),
    )
    return settings, password


def login(client, configuration):
    settings, password = configuration
    response = client.post("/token", data={"username": settings.admin_username, "password": password})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_checkpoint_models_and_openapi():
    client = TestClient(checkpoint_app)
    response = client.post("/items/", json=ITEM)
    assert response.status_code == 201 and response.json() == {"id": 1, **ITEM}
    assert client.post("/items/", json={**ITEM, "price": -1}).status_code == 422
    assert client.post("/items/", json={**ITEM, "name": "ab"}).status_code == 422
    assert client.get("/items/").json()[0]["id"] == 1
    properties = client.get("/openapi.json").json()["components"]["schemas"]["ItemCreate"]["properties"]
    assert all("description" in property_ for property_ in properties.values())


def test_documentation_defines_authentication_and_response_models(configuration):
    settings, _ = configuration
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/health").json() == {"status": "ok"}
        spec = client.get("/openapi.json").json()
    items = spec["paths"]["/items/"]
    assert items["get"]["security"] == [{"OAuth2PasswordBearer": []}]
    assert items["post"]["responses"]["201"]["content"]["application/json"]["schema"]["$ref"].endswith("ItemResponse")
    assert "examples" in spec["components"]["schemas"]["RunCreate"]["properties"]["scenario"]


def test_protected_routes_reject_unauthenticated_calls(configuration):
    settings, _ = configuration
    with TestClient(create_app(settings)) as client:
        response = client.get("/items/")
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json() == {"detail": "Credenciales ausentes, inválidas o vencidas"}
        assert client.post("/runs/", json={**RUN, "item_id": 1}).status_code == 401


def test_wrong_password_and_expiration(configuration):
    settings, _ = configuration
    now = datetime.now(timezone.utc)
    previous = now - timedelta(minutes=30)
    expired = jwt.encode(
        {"sub": settings.admin_username, "iss": ISSUER, "aud": AUDIENCE, "iat": previous, "exp": previous + timedelta(minutes=1)},
        settings.secret_key.get_secret_value(), algorithm="HS256",
    )
    with TestClient(create_app(settings)) as client:
        params = {"username": settings.admin_username, "password": token_urlsafe(24)}
        assert client.post("/token", data=params).status_code == 401
        assert client.get("/runs/", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_crud_and_referential_integrity(configuration):
    settings, _ = configuration
    with TestClient(create_app(settings)) as client:
        headers = login(client, configuration)
        item = client.post("/items/", json=ITEM, headers=headers)
        assert item.status_code == 201
        item_id = item.json()["id"]
        item_url = f"/items/{item_id}"
        assert client.get(item_url, headers=headers).json()["id"] == item_id
        assert client.get("/items/", headers=headers).json()[0]["id"] == item_id
        updated = client.put(item_url, json={**ITEM, "price": 2}, headers=headers)
        assert updated.status_code == 200 and updated.json()["price"] == 2
        assert client.post("/runs/", json={**RUN, "item_id": item_id + 100}, headers=headers).status_code == 404
        run = client.post("/runs/", json={**RUN, "item_id": item_id}, headers=headers)
        assert run.status_code == 201 and run.json()["passed"] is True
        run_url = f"/runs/{run.json()['id']}"
        assert client.get("/runs/", headers=headers).json()[0]["passed"] is True
        assert client.get(run_url, headers=headers).json()["id"] == run.json()["id"]
        assert client.put(run_url, json={**RUN, "item_id": item_id, "p95_ms": 510}, headers=headers).json()["passed"] is False
        assert client.delete(item_url, headers=headers).status_code == 409
        assert client.delete(run_url, headers=headers).status_code == 204
        assert client.delete(item_url, headers=headers).status_code == 204
        assert client.get(item_url, headers=headers).status_code == 404


def test_invalid_input_leaves_tables_unchanged(configuration):
    settings, _ = configuration
    with TestClient(create_app(settings)) as client:
        headers = login(client, configuration)
        assert client.post("/items/", json={**ITEM, "price": 0}, headers=headers).status_code == 422
        assert client.post("/items/", json={"name": "Solo el nombre"}, headers=headers).status_code == 422
        assert client.get("/items/", headers=headers).json() == []
        item_id = client.post("/items/", json=ITEM, headers=headers).json()["id"]
        assert client.post("/runs/", json={**RUN, "item_id": item_id, "valid": 6}, headers=headers).status_code == 422
        assert client.get("/runs/", headers=headers).json() == []


def test_persistence_across_application_restart(configuration):
    settings, _ = configuration
    with TestClient(create_app(settings)) as client:
        headers = login(client, configuration)
        item_id = client.post("/items/", json=ITEM, headers=headers).json()["id"]
        saved = client.post("/runs/", json={**RUN, "item_id": item_id}, headers=headers).json()
    with TestClient(create_app(settings)) as client:
        headers = login(client, configuration)
        assert client.get(f"/runs/{saved['id']}", headers=headers).json() == saved
        assert client.get(f"/items/{item_id}", headers=headers).json()["name"] == ITEM["name"]


def test_replaying_import_keeps_one_record(configuration):
    settings, _ = configuration
    with TestClient(create_app(settings)) as client:
        headers = login(client, configuration)
        item_id = client.post("/items/", json=ITEM, headers=headers).json()["id"]
        data = {**RUN, "item_id": item_id, "source_key": "a" * 64}
        created = client.post("/runs/", json=data, headers=headers)
        replay = client.post("/runs/", json=data, headers=headers)
        assert (created.status_code, replay.status_code) == (201, 200)
        assert created.json() == replay.json()
        assert client.post("/runs/", json={**data, "p95_ms": 999}, headers=headers).status_code == 409
        assert len(client.get("/runs/", headers=headers).json()) == 1
