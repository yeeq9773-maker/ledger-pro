import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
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

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="function")
def db(db_engine):
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.rollback()
    session.close()


@pytest.fixture(scope="function")
def client(db):
    def override_get_db():
        yield db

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
def accountant_client(db_engine, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate

    # First user must be admin, so create admin first
    create_user(db, UserCreate(email="admin2@test.com", password="admin123", role="admin"))
    create_user(db, UserCreate(email="accountant@test.com", password="acc123", role="accountant"))

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        resp = c.post("/api/v1/auth/login", json={"email": "accountant@test.com", "password": "acc123"})
        c.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
        c._role = "accountant"
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def viewer_client(db_engine, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate

    create_user(db, UserCreate(email="admin3@test.com", password="admin123", role="admin"))
    create_user(db, UserCreate(email="viewer@test.com", password="view123", role="viewer"))

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        resp = c.post("/api/v1/auth/login", json={"email": "viewer@test.com", "password": "view123"})
        c.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
        c._role = "viewer"
        yield c
    app.dependency_overrides.clear()
