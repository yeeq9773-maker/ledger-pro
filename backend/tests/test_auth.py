def test_login_success(client, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="u@test.com", password="pass123", role="admin"))
    resp = client.post("/api/v1/auth/login", json={"email": "u@test.com", "password": "pass123"})
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password(client, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="u@test.com", password="pass123", role="admin"))
    resp = client.post("/api/v1/auth/login", json={"email": "u@test.com", "password": "wrong"})
    assert resp.status_code == 401


def test_login_unknown_user(client):
    resp = client.post("/api/v1/auth/login", json={"email": "nobody@test.com", "password": "x"})
    assert resp.status_code == 401


def test_refresh_returns_new_access_token(client, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="u@test.com", password="pass123", role="admin"))
    login_resp = client.post("/api/v1/auth/login", json={"email": "u@test.com", "password": "pass123"})
    tokens = login_resp.json()
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_refresh_invalid_token(client):
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": "invalid-token"})
    assert resp.status_code == 401


def test_first_user_becomes_admin(db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    user = create_user(db, UserCreate(email="first@test.com", password="pass", role="viewer"))
    assert user.role == "admin"


def test_second_user_keeps_role(db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="first@test.com", password="pass", role="viewer"))
    user2 = create_user(db, UserCreate(email="second@test.com", password="pass", role="viewer"))
    assert user2.role == "viewer"
