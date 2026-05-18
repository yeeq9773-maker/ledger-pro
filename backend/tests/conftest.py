import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.database import Base, get_db
from app.main import app

TEST_DB_URL = "sqlite://"


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="function")
def db(db_engine):
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture(scope="function")
def client(db_engine):
    Session = sessionmaker(bind=db_engine)

    def override_get_db():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def admin_client(client, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="admin@test.com", password="admin123", role="admin"))
    resp = client.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": "admin123"})
    tokens = resp.json()
    client.headers["Authorization"] = f"Bearer {tokens['access_token']}"
    client._refresh_token = tokens["refresh_token"]
    client._role = "admin"
    return client


@pytest.fixture
def accountant_client(client, db, admin_client):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="accountant@test.com", password="acc123", role="accountant"))
    resp = client.post("/api/v1/auth/login", json={"email": "accountant@test.com", "password": "acc123"})
    old_auth = client.headers.get("Authorization")
    client.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
    yield client
    if old_auth:
        client.headers["Authorization"] = old_auth


@pytest.fixture
def viewer_client(client, db, admin_client):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="viewer@test.com", password="view123", role="viewer"))
    resp = client.post("/api/v1/auth/login", json={"email": "viewer@test.com", "password": "view123"})
    old_auth = client.headers.get("Authorization")
    client.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
    yield client
    if old_auth:
        client.headers["Authorization"] = old_auth
