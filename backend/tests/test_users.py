def test_admin_can_list_users(admin_client):
    resp = admin_client.get("/api/v1/users")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_viewer_cannot_list_users(viewer_client):
    resp = viewer_client.get("/api/v1/users")
    assert resp.status_code == 403


def test_admin_can_create_user(admin_client):
    resp = admin_client.post(
        "/api/v1/users",
        json={"email": "new@test.com", "password": "newpass123", "role": "accountant"},
    )
    assert resp.status_code == 201
    assert resp.json()["email"] == "new@test.com"
    assert resp.json()["role"] == "accountant"


def test_duplicate_email_returns_409(admin_client):
    admin_client.post(
        "/api/v1/users",
        json={"email": "dup@test.com", "password": "pass123", "role": "viewer"},
    )
    resp = admin_client.post(
        "/api/v1/users",
        json={"email": "dup@test.com", "password": "pass123", "role": "viewer"},
    )
    assert resp.status_code == 409


def test_admin_can_update_user(admin_client, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate

    u = create_user(db, UserCreate(email="upd@test.com", password="pass123", role="viewer"))
    resp = admin_client.put(f"/api/v1/users/{u.id}", json={"role": "accountant"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "accountant"


def test_get_unknown_user_returns_404(admin_client):
    resp = admin_client.get("/api/v1/users/nonexistent-id")
    assert resp.status_code == 404
