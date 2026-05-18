# Ledger Pro Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a complete multi-user double-entry bookkeeping REST API from the empty FastAPI scaffold.

**Architecture:** Feature-sliced modules — each domain (users, accounts, journal entries, reports) has its own model, schema, service, and router. Core layer (config, database, security, deps) wires everything together. SQLAlchemy 2.0 sync sessions with PostgreSQL for production; SQLite in-memory for tests.

**Tech Stack:** FastAPI 0.115, SQLAlchemy 2.0 (sync), Alembic 1.13, PostgreSQL 16, python-jose, passlib[bcrypt], reportlab, openpyxl, pytest + httpx

---

## File Map

| File | Responsibility |
|------|----------------|
| `backend/app/core/config.py` | pydantic-settings BaseSettings |
| `backend/app/core/database.py` | Engine, SessionLocal, Base, get_db |
| `backend/app/core/security.py` | hash_password, verify_password, JWT create/decode |
| `backend/app/core/deps.py` | get_current_user, require_role FastAPI deps |
| `backend/app/models/user.py` | User, RefreshToken ORM models |
| `backend/app/models/account.py` | Account ORM model |
| `backend/app/models/journal_entry.py` | JournalEntry, JournalEntryLine ORM models |
| `backend/app/schemas/token.py` | LoginRequest, TokenPair, RefreshRequest |
| `backend/app/schemas/user.py` | UserCreate, UserOut, UserUpdate |
| `backend/app/schemas/account.py` | AccountCreate, AccountOut, AccountUpdate |
| `backend/app/schemas/journal_entry.py` | JournalEntryCreate, JournalEntryOut (with lines) |
| `backend/app/schemas/report.py` | BalanceSheet, IncomeStatement, TrialBalance, CashFlow, DashboardOut |
| `backend/app/services/user_service.py` | CRUD + first-user-becomes-admin |
| `backend/app/services/auth_service.py` | login, refresh, logout |
| `backend/app/services/account_service.py` | CRUD for chart of accounts |
| `backend/app/services/journal_service.py` | CRUD + debit==credit enforcement |
| `backend/app/services/report_service.py` | All 4 report computations via SQL |
| `backend/app/services/export_service.py` | PDF (reportlab) + Excel (openpyxl) |
| `backend/app/api/v1/auth.py` | POST /login, /refresh, /logout |
| `backend/app/api/v1/users.py` | CRUD /users |
| `backend/app/api/v1/accounts.py` | CRUD /accounts |
| `backend/app/api/v1/journal_entries.py` | CRUD /journal-entries |
| `backend/app/api/v1/reports.py` | JSON + export endpoints for all 4 reports |
| `backend/app/api/v1/dashboard.py` | GET /dashboard |
| `backend/app/api/v1/router.py` | Assembles all sub-routers |
| `backend/app/main.py` | FastAPI app, mounts router, CORS, error handlers |
| `backend/alembic/env.py` | Alembic env with model imports |
| `backend/alembic/versions/001_initial.py` | All 5 tables |
| `backend/tests/conftest.py` | SQLite test DB, fixtures |
| `backend/tests/test_auth.py` | Auth tests |
| `backend/tests/test_accounts.py` | Account CRUD + role tests |
| `backend/tests/test_journal_entries.py` | Journal entry + invariant tests |
| `backend/tests/test_reports.py` | Report computation tests |

---

## Task 1: Core Layer (config, database, security, deps)

**Files:**
- Create: `backend/app/core/config.py`
- Create: `backend/app/core/database.py`
- Create: `backend/app/core/security.py`
- Create: `backend/app/core/deps.py`
- Test: `backend/tests/test_core_security.py`

- [ ] **Step 1: Write failing tests for security functions**

Create `backend/tests/test_core_security.py`:
```python
import pytest
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token

def test_hash_password_is_not_plaintext():
    h = hash_password("secret123")
    assert h != "secret123"
    assert len(h) > 20

def test_verify_password_correct():
    h = hash_password("secret123")
    assert verify_password("secret123", h) is True

def test_verify_password_wrong():
    h = hash_password("secret123")
    assert verify_password("wrong", h) is False

def test_create_and_decode_access_token():
    token = create_access_token({"sub": "user-id-123", "role": "admin"})
    payload = decode_access_token(token)
    assert payload["sub"] == "user-id-123"
    assert payload["role"] == "admin"

def test_decode_invalid_token_raises():
    from jose import JWTError
    with pytest.raises(JWTError):
        decode_access_token("not.a.valid.token")
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
cd backend
.venv\Scripts\python -m pytest tests/test_core_security.py -v
```
Expected: `ModuleNotFoundError` or `ImportError` — `app.core.security` doesn't exist yet.

- [ ] **Step 3: Implement config.py**

Create `backend/app/core/config.py`:
```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    model_config = {"env_file": ".env"}

settings = Settings()
```

- [ ] **Step 4: Implement database.py**

Create `backend/app/core/database.py`:
```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.core.config import settings

engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 5: Implement security.py**

Create `backend/app/core/security.py`:
```python
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({**data, "exp": expire}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
```

- [ ] **Step 6: Implement deps.py**

Create `backend/app/core/deps.py`:
```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_access_token

bearer = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
):
    from app.models.user import User
    try:
        payload = decode_access_token(credentials.credentials)
        user_id: str = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user

def require_role(roles: list[str]):
    def checker(current_user=Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user
    return checker
```

- [ ] **Step 7: Run tests — expect pass**

```bash
.venv\Scripts\python -m pytest tests/test_core_security.py -v
```
Expected: all 5 tests PASS.

- [ ] **Step 8: Commit**

```bash
git add backend/app/core/ backend/tests/test_core_security.py
git commit -m "feat: add core config, database, security, and deps"
```

---

## Task 2: Models + Alembic Migration

**Files:**
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/account.py`
- Create: `backend/app/models/journal_entry.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/alembic/env.py`
- Create: `backend/alembic/versions/001_initial.py`

- [ ] **Step 1: Implement user.py model**

Create `backend/app/models/user.py`:
```python
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        SAEnum("admin", "accountant", "viewer", name="user_role", create_constraint=True),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    user: Mapped["User"] = relationship(back_populates="refresh_tokens")
```

- [ ] **Step 2: Implement account.py model**

Create `backend/app/models/account.py`:
```python
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Enum as SAEnum, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base

class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(
        SAEnum("ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE",
               name="account_type", create_constraint=True),
        nullable=False,
    )
    cash_flow_category: Mapped[str | None] = mapped_column(
        SAEnum("OPERATING", "INVESTING", "FINANCING",
               name="cash_flow_cat", create_constraint=True),
        nullable=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    lines: Mapped[list["JournalEntryLine"]] = relationship(back_populates="account")
```

- [ ] **Step 3: Implement journal_entry.py model**

Create `backend/app/models/journal_entry.py`:
```python
import uuid
from datetime import datetime, date, timezone
from decimal import Decimal
from sqlalchemy import String, DateTime, Date, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.models.user import User
from app.models.account import Account

class JournalEntry(Base):
    __tablename__ = "journal_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_by: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    lines: Mapped[list["JournalEntryLine"]] = relationship(
        back_populates="entry", cascade="all, delete-orphan"
    )
    creator: Mapped["User"] = relationship()

class JournalEntryLine(Base):
    __tablename__ = "journal_entry_lines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    journal_entry_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(String(36), ForeignKey("accounts.id"), nullable=False)
    debit: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0"))
    credit: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0"))
    entry: Mapped["JournalEntry"] = relationship(back_populates="lines")
    account: Mapped["Account"] = relationship(back_populates="lines")
```

- [ ] **Step 4: Update models/__init__.py to import all models**

Edit `backend/app/models/__init__.py`:
```python
from app.models.user import User, RefreshToken
from app.models.account import Account
from app.models.journal_entry import JournalEntry, JournalEntryLine

__all__ = ["User", "RefreshToken", "Account", "JournalEntry", "JournalEntryLine"]
```

- [ ] **Step 5: Configure alembic/env.py**

Replace `backend/alembic/env.py` with:
```python
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
from app.core.config import settings
from app.core.database import Base
import app.models  # noqa: F401 — registers all models with Base.metadata

config = context.config
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

- [ ] **Step 6: Generate initial migration (requires Docker DB running)**

```bash
docker-compose up -d db
cd backend
.venv\Scripts\alembic revision --autogenerate -m "initial"
```
Expected: new file created in `alembic/versions/` — rename it to `001_initial.py`.

- [ ] **Step 7: Apply migration**

```bash
.venv\Scripts\alembic upgrade head
```
Expected: `INFO  [alembic.runtime.migration] Running upgrade -> <rev>, initial`

- [ ] **Step 8: Commit**

```bash
git add backend/app/models/ backend/alembic/
git commit -m "feat: add ORM models and initial Alembic migration"
```

---

## Task 3: Schemas

**Files:**
- Create: `backend/app/schemas/token.py`
- Create: `backend/app/schemas/user.py`
- Create: `backend/app/schemas/account.py`
- Create: `backend/app/schemas/journal_entry.py`
- Create: `backend/app/schemas/report.py`
- Modify: `backend/app/schemas/__init__.py`

- [ ] **Step 1: Implement token.py**

Create `backend/app/schemas/token.py`:
```python
from pydantic import BaseModel

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class RefreshRequest(BaseModel):
    refresh_token: str

class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
```

- [ ] **Step 2: Implement user.py schema**

Create `backend/app/schemas/user.py`:
```python
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: Literal["admin", "accountant", "viewer"]

class UserUpdate(BaseModel):
    email: EmailStr | None = None
    role: Literal["admin", "accountant", "viewer"] | None = None
    is_active: bool | None = None

class UserOut(BaseModel):
    id: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}
```

- [ ] **Step 3: Implement account.py schema**

Create `backend/app/schemas/account.py`:
```python
from datetime import datetime
from typing import Literal
from pydantic import BaseModel

AccountType = Literal["ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE"]
CashFlowCat = Literal["OPERATING", "INVESTING", "FINANCING"]

class AccountCreate(BaseModel):
    code: str
    name: str
    type: AccountType
    cash_flow_category: CashFlowCat | None = None
    description: str | None = None

class AccountUpdate(BaseModel):
    name: str | None = None
    cash_flow_category: CashFlowCat | None = None
    description: str | None = None
    is_active: bool | None = None

class AccountOut(BaseModel):
    id: str
    code: str
    name: str
    type: str
    cash_flow_category: str | None
    description: str | None
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}
```

- [ ] **Step 4: Implement journal_entry.py schema**

Create `backend/app/schemas/journal_entry.py`:
```python
from datetime import datetime, date
from decimal import Decimal
from pydantic import BaseModel, model_validator

class JournalEntryLineCreate(BaseModel):
    account_id: str
    debit: Decimal = Decimal("0")
    credit: Decimal = Decimal("0")

class JournalEntryCreate(BaseModel):
    date: date
    description: str
    reference: str | None = None
    lines: list[JournalEntryLineCreate]

    @model_validator(mode="after")
    def validate_balance(self):
        if len(self.lines) < 2:
            raise ValueError("Journal entry must have at least 2 lines")
        total_debit = sum(l.debit for l in self.lines)
        total_credit = sum(l.credit for l in self.lines)
        if total_debit != total_credit:
            raise ValueError(f"Debits ({total_debit}) must equal credits ({total_credit})")
        return self

class JournalEntryLineOut(BaseModel):
    id: str
    account_id: str
    debit: Decimal
    credit: Decimal
    model_config = {"from_attributes": True}

class JournalEntryOut(BaseModel):
    id: str
    date: date
    description: str
    reference: str | None
    created_by: str
    created_at: datetime
    lines: list[JournalEntryLineOut]
    model_config = {"from_attributes": True}
```

- [ ] **Step 5: Implement report.py schema**

Create `backend/app/schemas/report.py`:
```python
from datetime import date
from decimal import Decimal
from pydantic import BaseModel

class AccountBalance(BaseModel):
    account_id: str
    account_code: str
    account_name: str
    balance: Decimal

class BalanceSheet(BaseModel):
    as_of: date
    assets: list[AccountBalance]
    liabilities: list[AccountBalance]
    equity: list[AccountBalance]
    total_assets: Decimal
    total_liabilities: Decimal
    total_equity: Decimal

class IncomeStatement(BaseModel):
    start: date
    end: date
    revenue: list[AccountBalance]
    expenses: list[AccountBalance]
    total_revenue: Decimal
    total_expenses: Decimal
    net_income: Decimal

class TrialBalanceRow(BaseModel):
    account_id: str
    account_code: str
    account_name: str
    total_debit: Decimal
    total_credit: Decimal

class TrialBalance(BaseModel):
    start: date
    end: date
    rows: list[TrialBalanceRow]
    total_debit: Decimal
    total_credit: Decimal

class CashFlowRow(BaseModel):
    account_id: str
    account_code: str
    account_name: str
    net_amount: Decimal

class CashFlowSection(BaseModel):
    category: str
    rows: list[CashFlowRow]
    total: Decimal

class CashFlow(BaseModel):
    start: date
    end: date
    operating: CashFlowSection
    investing: CashFlowSection
    financing: CashFlowSection
    net_change: Decimal

class RecentEntry(BaseModel):
    id: str
    date: date
    description: str
    reference: str | None

class DashboardOut(BaseModel):
    total_assets: Decimal
    total_liabilities: Decimal
    equity: Decimal
    net_income_current_month: Decimal
    recent_entries: list[RecentEntry]
```

- [ ] **Step 6: Update schemas/__init__.py**

Edit `backend/app/schemas/__init__.py`:
```python
from app.schemas.token import LoginRequest, TokenPair, RefreshRequest, AccessToken
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.schemas.account import AccountCreate, AccountOut, AccountUpdate
from app.schemas.journal_entry import JournalEntryCreate, JournalEntryOut, JournalEntryLineCreate
from app.schemas.report import BalanceSheet, IncomeStatement, TrialBalance, CashFlow, DashboardOut
```

- [ ] **Step 7: Write schema validation tests**

Create `backend/tests/test_schemas.py`:
```python
import pytest
from decimal import Decimal
from datetime import date
from app.schemas.journal_entry import JournalEntryCreate, JournalEntryLineCreate

def _make_entry(lines):
    return JournalEntryCreate(date=date(2026, 1, 1), description="Test", lines=lines)

def test_balanced_entry_is_valid():
    entry = _make_entry([
        JournalEntryLineCreate(account_id="a1", debit=Decimal("100")),
        JournalEntryLineCreate(account_id="a2", credit=Decimal("100")),
    ])
    assert entry.lines[0].debit == Decimal("100")

def test_imbalanced_entry_raises():
    with pytest.raises(Exception, match="must equal"):
        _make_entry([
            JournalEntryLineCreate(account_id="a1", debit=Decimal("100")),
            JournalEntryLineCreate(account_id="a2", credit=Decimal("50")),
        ])

def test_single_line_raises():
    with pytest.raises(Exception, match="at least 2"):
        _make_entry([JournalEntryLineCreate(account_id="a1", debit=Decimal("100"))])
```

- [ ] **Step 8: Run schema tests**

```bash
.venv\Scripts\python -m pytest tests/test_schemas.py -v
```
Expected: 3 tests PASS.

- [ ] **Step 9: Commit**

```bash
git add backend/app/schemas/ backend/tests/test_schemas.py
git commit -m "feat: add Pydantic schemas for all domains"
```

---

## Task 4: Auth Service + /auth Router

**Files:**
- Create: `backend/app/services/user_service.py`
- Create: `backend/app/services/auth_service.py`
- Create: `backend/app/api/v1/auth.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_auth.py`

- [ ] **Step 1: Implement user_service.py**

Create `backend/app/services/user_service.py`:
```python
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate
from app.core.security import hash_password

class EmailAlreadyExists(Exception): pass
class UserNotFound(Exception): pass

def create_user(db: Session, data: UserCreate) -> User:
    if db.scalar(select(User).where(User.email == data.email)):
        raise EmailAlreadyExists(data.email)
    count = db.scalar(select(func.count()).select_from(User))
    role = "admin" if count == 0 else data.role
    user = User(email=data.email, hashed_password=hash_password(data.password), role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def get_user(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if not user:
        raise UserNotFound(user_id)
    return user

def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))

def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at)))

def update_user(db: Session, user_id: str, data: UserUpdate) -> User:
    user = get_user(db, user_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user

def delete_user(db: Session, user_id: str) -> None:
    user = get_user(db, user_id)
    db.delete(user)
    db.commit()
```

- [ ] **Step 2: Implement auth_service.py**

Create `backend/app/services/auth_service.py`:
```python
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.user import RefreshToken
from app.core.config import settings
from app.core.security import verify_password, create_access_token
from app.services.user_service import get_user_by_email, get_user

class InvalidCredentials(Exception): pass
class InvalidRefreshToken(Exception): pass

def login(db: Session, email: str, password: str) -> tuple[str, str]:
    user = get_user_by_email(db, email)
    if not user or not verify_password(password, user.hashed_password):
        raise InvalidCredentials()
    access_token = create_access_token({"sub": user.id, "role": user.role})
    raw = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    rt = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(rt)
    db.commit()
    return access_token, raw

def refresh(db: Session, raw_token: str) -> str:
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    rt = db.scalar(select(RefreshToken).where(
        RefreshToken.token_hash == token_hash,
        RefreshToken.revoked == False,
        RefreshToken.expires_at > datetime.now(timezone.utc),
    ))
    if not rt:
        raise InvalidRefreshToken()
    user = get_user(db, rt.user_id)
    return create_access_token({"sub": user.id, "role": user.role})

def logout(db: Session, raw_token: str) -> None:
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if rt:
        rt.revoked = True
        db.commit()
```

- [ ] **Step 3: Implement auth.py router**

Create `backend/app/api/v1/auth.py`:
```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.schemas.token import LoginRequest, TokenPair, RefreshRequest, AccessToken
from app.services.auth_service import login, refresh, logout, InvalidCredentials, InvalidRefreshToken

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=TokenPair)
def login_endpoint(data: LoginRequest, db: Session = Depends(get_db)):
    try:
        access_token, raw_refresh = login(db, data.email, data.password)
    except InvalidCredentials:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenPair(access_token=access_token, refresh_token=raw_refresh)

@router.post("/refresh", response_model=AccessToken)
def refresh_endpoint(data: RefreshRequest, db: Session = Depends(get_db)):
    try:
        access_token = refresh(db, data.refresh_token)
    except InvalidRefreshToken:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    return AccessToken(access_token=access_token)

@router.post("/logout", status_code=204)
def logout_endpoint(data: RefreshRequest, db: Session = Depends(get_db), _=Depends(get_current_user)):
    logout(db, data.refresh_token)
```

- [ ] **Step 4: Create tests/conftest.py**

Create `backend/tests/conftest.py`:
```python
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

def _register_and_login(client, email, password, role):
    # Register via creating user as admin first, or use first-user path
    client.post("/api/v1/auth/register", json={"email": email, "password": password, "role": role})
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return resp.json()

@pytest.fixture
def admin_tokens(client):
    resp = client.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": "admin123"})
    if resp.status_code == 401:
        # First register
        from app.services.user_service import create_user
        from app.schemas.user import UserCreate
        # Use the DB directly via the override
        pass
    return resp.json()

# Simpler fixtures that create users via the DB directly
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
    resp = client.post("/api/v1/auth/login",
                       json={"email": "accountant@test.com", "password": "acc123"})
    # Return a new client with accountant headers
    from fastapi.testclient import TestClient
    acc_client = TestClient(admin_client.app)
    acc_client.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
    return acc_client

@pytest.fixture
def viewer_client(client, db, admin_client):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    create_user(db, UserCreate(email="viewer@test.com", password="view123", role="viewer"))
    resp = client.post("/api/v1/auth/login",
                       json={"email": "viewer@test.com", "password": "view123"})
    from fastapi.testclient import TestClient
    v_client = TestClient(admin_client.app)
    v_client.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
    return v_client
```

- [ ] **Step 5: Create main.py (minimal — just enough for tests)**

Create `backend/app/main.py`:
```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import router

app = FastAPI(title="Ledger Pro API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
```

- [ ] **Step 6: Create minimal router.py**

Create `backend/app/api/v1/router.py`:
```python
from fastapi import APIRouter
from app.api.v1.auth import router as auth_router

router = APIRouter()
router.include_router(auth_router)
```

- [ ] **Step 7: Write auth tests**

Create `backend/tests/test_auth.py`:
```python
import pytest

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
```

- [ ] **Step 8: Run auth tests**

```bash
.venv\Scripts\python -m pytest tests/test_auth.py -v
```
Expected: all 7 tests PASS.

- [ ] **Step 9: Commit**

```bash
git add backend/app/services/user_service.py backend/app/services/auth_service.py \
        backend/app/api/v1/auth.py backend/app/api/v1/router.py backend/app/main.py \
        backend/tests/conftest.py backend/tests/test_auth.py
git commit -m "feat: auth service and /auth endpoints with JWT"
```

---

## Task 5: User Service + /users Router

**Files:**
- Create: `backend/app/api/v1/users.py`
- Modify: `backend/app/api/v1/router.py`
- Create: `backend/tests/test_users.py`

- [ ] **Step 1: Write failing user endpoint tests**

Create `backend/tests/test_users.py`:
```python
def test_admin_can_list_users(admin_client):
    resp = admin_client.get("/api/v1/users")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

def test_viewer_cannot_list_users(viewer_client):
    resp = viewer_client.get("/api/v1/users")
    assert resp.status_code == 403

def test_admin_can_create_user(admin_client):
    resp = admin_client.post("/api/v1/users",
        json={"email": "new@test.com", "password": "newpass", "role": "accountant"})
    assert resp.status_code == 201
    assert resp.json()["email"] == "new@test.com"
    assert resp.json()["role"] == "accountant"

def test_duplicate_email_returns_409(admin_client):
    admin_client.post("/api/v1/users",
        json={"email": "dup@test.com", "password": "pass", "role": "viewer"})
    resp = admin_client.post("/api/v1/users",
        json={"email": "dup@test.com", "password": "pass", "role": "viewer"})
    assert resp.status_code == 409

def test_admin_can_update_user(admin_client, db):
    from app.services.user_service import create_user
    from app.schemas.user import UserCreate
    u = create_user(db, UserCreate(email="upd@test.com", password="p", role="viewer"))
    resp = admin_client.put(f"/api/v1/users/{u.id}", json={"role": "accountant"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "accountant"

def test_get_unknown_user_returns_404(admin_client):
    resp = admin_client.get("/api/v1/users/nonexistent-id")
    assert resp.status_code == 404
```

- [ ] **Step 2: Run to confirm they fail**

```bash
.venv\Scripts\python -m pytest tests/test_users.py -v
```
Expected: FAIL — `/api/v1/users` not found (404).

- [ ] **Step 3: Implement users.py router**

Create `backend/app/api/v1/users.py`:
```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services.user_service import (
    create_user, get_user, list_users, update_user, delete_user,
    EmailAlreadyExists, UserNotFound,
)

router = APIRouter(prefix="/users", tags=["users"])
_admin = Depends(require_role(["admin"]))

@router.get("", response_model=list[UserOut])
def list_users_endpoint(db: Session = Depends(get_db), _=_admin):
    return list_users(db)

@router.post("", response_model=UserOut, status_code=201)
def create_user_endpoint(data: UserCreate, db: Session = Depends(get_db), _=_admin):
    try:
        return create_user(db, data)
    except EmailAlreadyExists:
        raise HTTPException(status_code=409, detail="Email already in use")

@router.get("/{user_id}", response_model=UserOut)
def get_user_endpoint(user_id: str, db: Session = Depends(get_db), current=Depends(get_current_user)):
    if current.role != "admin" and current.id != user_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    try:
        return get_user(db, user_id)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="User not found")

@router.put("/{user_id}", response_model=UserOut)
def update_user_endpoint(user_id: str, data: UserUpdate, db: Session = Depends(get_db), _=_admin):
    try:
        return update_user(db, user_id, data)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="User not found")

@router.delete("/{user_id}", status_code=204)
def delete_user_endpoint(user_id: str, db: Session = Depends(get_db), _=_admin):
    try:
        delete_user(db, user_id)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="User not found")
```

- [ ] **Step 4: Update router.py**

Edit `backend/app/api/v1/router.py`:
```python
from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
```

- [ ] **Step 5: Run user tests**

```bash
.venv\Scripts\python -m pytest tests/test_users.py -v
```
Expected: all 6 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/v1/users.py backend/app/api/v1/router.py backend/tests/test_users.py
git commit -m "feat: user CRUD endpoints with admin-only access"
```

---

## Task 6: Account Service + /accounts Router

**Files:**
- Create: `backend/app/services/account_service.py`
- Create: `backend/app/api/v1/accounts.py`
- Modify: `backend/app/api/v1/router.py`
- Create: `backend/tests/test_accounts.py`

- [ ] **Step 1: Write failing account tests**

Create `backend/tests/test_accounts.py`:
```python
import pytest

ASSET_ACCOUNT = {"code": "1000", "name": "Cash", "type": "ASSET"}

def test_create_account(admin_client):
    resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    assert resp.status_code == 201
    assert resp.json()["code"] == "1000"

def test_viewer_cannot_create_account(viewer_client):
    resp = viewer_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    assert resp.status_code == 403

def test_duplicate_code_returns_409(admin_client):
    admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    assert resp.status_code == 409

def test_list_accounts(admin_client):
    admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    resp = admin_client.get("/api/v1/accounts")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1

def test_viewer_can_list_accounts(viewer_client, admin_client):
    admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    resp = viewer_client.get("/api/v1/accounts")
    assert resp.status_code == 200

def test_update_account(admin_client):
    create_resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    acct_id = create_resp.json()["id"]
    resp = admin_client.put(f"/api/v1/accounts/{acct_id}", json={"name": "Bank Account"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Bank Account"

def test_only_admin_can_delete_account(accountant_client, admin_client):
    create_resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    acct_id = create_resp.json()["id"]
    resp = accountant_client.delete(f"/api/v1/accounts/{acct_id}")
    assert resp.status_code == 403

def test_get_nonexistent_account(admin_client):
    resp = admin_client.get("/api/v1/accounts/bad-id")
    assert resp.status_code == 404
```

- [ ] **Step 2: Run to confirm failure**

```bash
.venv\Scripts\python -m pytest tests/test_accounts.py -v
```
Expected: FAIL.

- [ ] **Step 3: Implement account_service.py**

Create `backend/app/services/account_service.py`:
```python
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.account import Account
from app.schemas.account import AccountCreate, AccountUpdate

class AccountNotFound(Exception): pass
class DuplicateAccountCode(Exception): pass

def create_account(db: Session, data: AccountCreate) -> Account:
    if db.scalar(select(Account).where(Account.code == data.code)):
        raise DuplicateAccountCode(data.code)
    account = Account(**data.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account

def get_account(db: Session, account_id: str) -> Account:
    account = db.get(Account, account_id)
    if not account:
        raise AccountNotFound(account_id)
    return account

def list_accounts(db: Session) -> list[Account]:
    return list(db.scalars(select(Account).order_by(Account.code)))

def update_account(db: Session, account_id: str, data: AccountUpdate) -> Account:
    account = get_account(db, account_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account

def delete_account(db: Session, account_id: str) -> None:
    account = get_account(db, account_id)
    db.delete(account)
    db.commit()
```

- [ ] **Step 4: Implement accounts.py router**

Create `backend/app/api/v1/accounts.py`:
```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.schemas.account import AccountCreate, AccountOut, AccountUpdate
from app.services.account_service import (
    create_account, get_account, list_accounts, update_account, delete_account,
    AccountNotFound, DuplicateAccountCode,
)

router = APIRouter(prefix="/accounts", tags=["accounts"])

@router.get("", response_model=list[AccountOut])
def list_accounts_endpoint(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return list_accounts(db)

@router.post("", response_model=AccountOut, status_code=201)
def create_account_endpoint(data: AccountCreate, db: Session = Depends(get_db),
                             _=Depends(require_role(["admin", "accountant"]))):
    try:
        return create_account(db, data)
    except DuplicateAccountCode:
        raise HTTPException(status_code=409, detail="Account code already exists")

@router.get("/{account_id}", response_model=AccountOut)
def get_account_endpoint(account_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    try:
        return get_account(db, account_id)
    except AccountNotFound:
        raise HTTPException(status_code=404, detail="Account not found")

@router.put("/{account_id}", response_model=AccountOut)
def update_account_endpoint(account_id: str, data: AccountUpdate, db: Session = Depends(get_db),
                              _=Depends(require_role(["admin", "accountant"]))):
    try:
        return update_account(db, account_id, data)
    except AccountNotFound:
        raise HTTPException(status_code=404, detail="Account not found")

@router.delete("/{account_id}", status_code=204)
def delete_account_endpoint(account_id: str, db: Session = Depends(get_db),
                              _=Depends(require_role(["admin"]))):
    try:
        delete_account(db, account_id)
    except AccountNotFound:
        raise HTTPException(status_code=404, detail="Account not found")
```

- [ ] **Step 5: Update router.py**

Edit `backend/app/api/v1/router.py`:
```python
from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.accounts import router as accounts_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(accounts_router)
```

- [ ] **Step 6: Run account tests**

```bash
.venv\Scripts\python -m pytest tests/test_accounts.py -v
```
Expected: all 8 tests PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/account_service.py backend/app/api/v1/accounts.py \
        backend/app/api/v1/router.py backend/tests/test_accounts.py
git commit -m "feat: account CRUD with role-based access"
```

---

## Task 7: Journal Entry Service + /journal-entries Router

**Files:**
- Create: `backend/app/services/journal_service.py`
- Create: `backend/app/api/v1/journal_entries.py`
- Modify: `backend/app/api/v1/router.py`
- Create: `backend/tests/test_journal_entries.py`

- [ ] **Step 1: Write failing journal entry tests**

Create `backend/tests/test_journal_entries.py`:
```python
import pytest
from decimal import Decimal

def _seed_accounts(admin_client):
    cash = admin_client.post("/api/v1/accounts",
        json={"code": "1000", "name": "Cash", "type": "ASSET"}).json()
    revenue = admin_client.post("/api/v1/accounts",
        json={"code": "4000", "name": "Sales Revenue", "type": "REVENUE"}).json()
    return cash["id"], revenue["id"]

def _balanced_entry(cash_id, revenue_id, amount="100.00"):
    return {
        "date": "2026-01-15",
        "description": "Cash sale",
        "lines": [
            {"account_id": cash_id, "debit": amount, "credit": "0"},
            {"account_id": revenue_id, "debit": "0", "credit": amount},
        ],
    }

def test_create_journal_entry(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    resp = admin_client.post("/api/v1/journal-entries", json=_balanced_entry(cash_id, rev_id))
    assert resp.status_code == 201
    body = resp.json()
    assert len(body["lines"]) == 2

def test_imbalanced_entry_rejected(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    bad = _balanced_entry(cash_id, rev_id)
    bad["lines"][0]["debit"] = "150.00"
    resp = admin_client.post("/api/v1/journal-entries", json=bad)
    assert resp.status_code == 422

def test_single_line_entry_rejected(admin_client):
    cash_id, _ = _seed_accounts(admin_client)
    resp = admin_client.post("/api/v1/journal-entries", json={
        "date": "2026-01-15",
        "description": "Bad",
        "lines": [{"account_id": cash_id, "debit": "100", "credit": "0"}],
    })
    assert resp.status_code == 422

def test_viewer_cannot_create_entry(viewer_client, admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    resp = viewer_client.post("/api/v1/journal-entries", json=_balanced_entry(cash_id, rev_id))
    assert resp.status_code == 403

def test_list_journal_entries(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    admin_client.post("/api/v1/journal-entries", json=_balanced_entry(cash_id, rev_id))
    resp = admin_client.get("/api/v1/journal-entries")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1

def test_viewer_can_list_entries(viewer_client, admin_client):
    resp = viewer_client.get("/api/v1/journal-entries")
    assert resp.status_code == 200

def test_only_admin_can_delete_entry(accountant_client, admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    entry = admin_client.post("/api/v1/journal-entries",
        json=_balanced_entry(cash_id, rev_id)).json()
    resp = accountant_client.delete(f"/api/v1/journal-entries/{entry['id']}")
    assert resp.status_code == 403

def test_get_nonexistent_entry(admin_client):
    resp = admin_client.get("/api/v1/journal-entries/bad-id")
    assert resp.status_code == 404
```

- [ ] **Step 2: Run to confirm failure**

```bash
.venv\Scripts\python -m pytest tests/test_journal_entries.py -v
```
Expected: FAIL.

- [ ] **Step 3: Implement journal_service.py**

Create `backend/app/services/journal_service.py`:
```python
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.journal_entry import JournalEntry, JournalEntryLine
from app.schemas.journal_entry import JournalEntryCreate

class JournalEntryNotFound(Exception): pass

class ImbalancedEntry(Exception):
    def __init__(self, debit, credit):
        self.debit = debit
        self.credit = credit
        super().__init__(f"Debits ({debit}) must equal credits ({credit})")

def create_entry(db: Session, data: JournalEntryCreate, user_id: str) -> JournalEntry:
    total_debit = sum(l.debit for l in data.lines)
    total_credit = sum(l.credit for l in data.lines)
    if total_debit != total_credit:
        raise ImbalancedEntry(total_debit, total_credit)
    entry = JournalEntry(
        date=data.date, description=data.description,
        reference=data.reference, created_by=user_id,
    )
    db.add(entry)
    db.flush()
    for l in data.lines:
        db.add(JournalEntryLine(
            journal_entry_id=entry.id, account_id=l.account_id,
            debit=l.debit, credit=l.credit,
        ))
    db.commit()
    db.refresh(entry)
    return entry

def get_entry(db: Session, entry_id: str) -> JournalEntry:
    entry = db.get(JournalEntry, entry_id)
    if not entry:
        raise JournalEntryNotFound(entry_id)
    return entry

def list_entries(db: Session, skip: int = 0, limit: int = 50) -> list[JournalEntry]:
    return list(db.scalars(
        select(JournalEntry).order_by(JournalEntry.date.desc()).offset(skip).limit(limit)
    ))

def delete_entry(db: Session, entry_id: str) -> None:
    entry = get_entry(db, entry_id)
    db.delete(entry)
    db.commit()
```

- [ ] **Step 4: Implement journal_entries.py router**

Create `backend/app/api/v1/journal_entries.py`:
```python
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.schemas.journal_entry import JournalEntryCreate, JournalEntryOut
from app.services.journal_service import (
    create_entry, get_entry, list_entries, delete_entry,
    JournalEntryNotFound, ImbalancedEntry,
)

router = APIRouter(prefix="/journal-entries", tags=["journal-entries"])

@router.get("", response_model=list[JournalEntryOut])
def list_entries_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    return list_entries(db, skip=skip, limit=limit)

@router.post("", response_model=JournalEntryOut, status_code=201)
def create_entry_endpoint(
    data: JournalEntryCreate,
    db: Session = Depends(get_db),
    current=Depends(require_role(["admin", "accountant"])),
):
    try:
        return create_entry(db, data, current.id)
    except ImbalancedEntry as e:
        raise HTTPException(status_code=422, detail=str(e))

@router.get("/{entry_id}", response_model=JournalEntryOut)
def get_entry_endpoint(entry_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    try:
        return get_entry(db, entry_id)
    except JournalEntryNotFound:
        raise HTTPException(status_code=404, detail="Journal entry not found")

@router.delete("/{entry_id}", status_code=204)
def delete_entry_endpoint(entry_id: str, db: Session = Depends(get_db),
                           _=Depends(require_role(["admin"]))):
    try:
        delete_entry(db, entry_id)
    except JournalEntryNotFound:
        raise HTTPException(status_code=404, detail="Journal entry not found")
```

- [ ] **Step 5: Update router.py**

Edit `backend/app/api/v1/router.py`:
```python
from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.accounts import router as accounts_router
from app.api.v1.journal_entries import router as journal_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(accounts_router)
router.include_router(journal_router)
```

- [ ] **Step 6: Run journal tests**

```bash
.venv\Scripts\python -m pytest tests/test_journal_entries.py -v
```
Expected: all 8 tests PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/journal_service.py backend/app/api/v1/journal_entries.py \
        backend/app/api/v1/router.py backend/tests/test_journal_entries.py
git commit -m "feat: journal entry CRUD with double-entry invariant enforcement"
```

---

## Task 8: Report Service + /reports JSON Endpoints

**Files:**
- Create: `backend/app/services/report_service.py`
- Create: `backend/app/api/v1/reports.py`
- Modify: `backend/app/api/v1/router.py`
- Create: `backend/tests/test_reports.py`

- [ ] **Step 1: Write failing report tests**

Create `backend/tests/test_reports.py`:
```python
import pytest
from decimal import Decimal
from datetime import date

@pytest.fixture
def seeded(admin_client):
    """Seed chart of accounts and a journal entry for testing."""
    cash = admin_client.post("/api/v1/accounts",
        json={"code": "1000", "name": "Cash", "type": "ASSET"}).json()
    revenue = admin_client.post("/api/v1/accounts",
        json={"code": "4000", "name": "Revenue", "type": "REVENUE"}).json()
    expense = admin_client.post("/api/v1/accounts",
        json={"code": "5000", "name": "Rent", "type": "EXPENSE"}).json()
    equity = admin_client.post("/api/v1/accounts",
        json={"code": "3000", "name": "Equity", "type": "EQUITY"}).json()
    # Cash sale: debit Cash 500, credit Revenue 500
    admin_client.post("/api/v1/journal-entries", json={
        "date": "2026-01-10",
        "description": "Cash sale",
        "lines": [
            {"account_id": cash["id"], "debit": "500.00", "credit": "0"},
            {"account_id": revenue["id"], "debit": "0", "credit": "500.00"},
        ],
    })
    # Rent expense: credit Cash 100, debit Rent 100
    admin_client.post("/api/v1/journal-entries", json={
        "date": "2026-01-15",
        "description": "Rent payment",
        "lines": [
            {"account_id": expense["id"], "debit": "100.00", "credit": "0"},
            {"account_id": cash["id"], "debit": "0", "credit": "100.00"},
        ],
    })
    return {"cash": cash, "revenue": revenue, "expense": expense, "equity": equity}

def test_income_statement(admin_client, seeded):
    resp = admin_client.get("/api/v1/reports/income-statement",
        params={"start": "2026-01-01", "end": "2026-01-31"})
    assert resp.status_code == 200
    body = resp.json()
    assert Decimal(body["total_revenue"]) == Decimal("500.00")
    assert Decimal(body["total_expenses"]) == Decimal("100.00")
    assert Decimal(body["net_income"]) == Decimal("400.00")

def test_balance_sheet(admin_client, seeded):
    resp = admin_client.get("/api/v1/reports/balance-sheet",
        params={"date": "2026-01-31"})
    assert resp.status_code == 200
    body = resp.json()
    # Cash: started 0, +500 sale, -100 rent = 400
    assert Decimal(body["total_assets"]) == Decimal("400.00")

def test_trial_balance_totals_match(admin_client, seeded):
    resp = admin_client.get("/api/v1/reports/trial-balance",
        params={"start": "2026-01-01", "end": "2026-01-31"})
    assert resp.status_code == 200
    body = resp.json()
    assert Decimal(body["total_debit"]) == Decimal(body["total_credit"])

def test_cash_flow(admin_client, seeded):
    resp = admin_client.get("/api/v1/reports/cash-flow",
        params={"start": "2026-01-01", "end": "2026-01-31"})
    assert resp.status_code == 200
    assert "net_change" in resp.json()

def test_viewer_can_read_reports(viewer_client, admin_client, seeded):
    resp = viewer_client.get("/api/v1/reports/income-statement",
        params={"start": "2026-01-01", "end": "2026-01-31"})
    assert resp.status_code == 200
```

- [ ] **Step 2: Run to confirm failure**

```bash
.venv\Scripts\python -m pytest tests/test_reports.py -v
```
Expected: FAIL.

- [ ] **Step 3: Implement report_service.py**

Create `backend/app/services/report_service.py`:
```python
from datetime import date
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models.account import Account
from app.models.journal_entry import JournalEntry, JournalEntryLine
from app.schemas.report import (
    AccountBalance, BalanceSheet, IncomeStatement,
    TrialBalanceRow, TrialBalance, CashFlowRow, CashFlowSection, CashFlow,
)

def _balances(db: Session, types: list[str], as_of: date | None = None,
              start: date | None = None, end: date | None = None) -> list[AccountBalance]:
    q = (
        select(
            Account.id, Account.code, Account.name, Account.type,
            func.coalesce(func.sum(JournalEntryLine.debit), 0).label("td"),
            func.coalesce(func.sum(JournalEntryLine.credit), 0).label("tc"),
        )
        .outerjoin(JournalEntryLine, JournalEntryLine.account_id == Account.id)
        .outerjoin(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
        .where(Account.type.in_(types))
        .group_by(Account.id, Account.code, Account.name, Account.type)
    )
    if as_of is not None:
        q = q.where((JournalEntry.date <= as_of) | (JournalEntry.id == None))
    if start is not None:
        q = q.where((JournalEntry.date >= start) | (JournalEntry.id == None))
    if end is not None:
        q = q.where((JournalEntry.date <= end) | (JournalEntry.id == None))

    rows, result = db.execute(q).all(), []
    for r in rows:
        td, tc = Decimal(str(r.td)), Decimal(str(r.tc))
        balance = (td - tc) if r.type in ("ASSET", "EXPENSE") else (tc - td)
        result.append(AccountBalance(account_id=r.id, account_code=r.code,
                                     account_name=r.name, balance=balance))
    return result

def balance_sheet(db: Session, as_of: date) -> BalanceSheet:
    assets = _balances(db, ["ASSET"], as_of=as_of)
    liabilities = _balances(db, ["LIABILITY"], as_of=as_of)
    equity_accts = _balances(db, ["EQUITY"], as_of=as_of)
    revenue = _balances(db, ["REVENUE"], as_of=as_of)
    expenses = _balances(db, ["EXPENSE"], as_of=as_of)
    retained = sum(r.balance for r in revenue) - sum(r.balance for r in expenses)
    total_assets = sum(r.balance for r in assets)
    total_liabilities = sum(r.balance for r in liabilities)
    total_equity = sum(r.balance for r in equity_accts) + retained
    return BalanceSheet(as_of=as_of, assets=assets, liabilities=liabilities, equity=equity_accts,
                        total_assets=total_assets, total_liabilities=total_liabilities,
                        total_equity=total_equity)

def income_statement(db: Session, start: date, end: date) -> IncomeStatement:
    revenue = _balances(db, ["REVENUE"], start=start, end=end)
    expenses = _balances(db, ["EXPENSE"], start=start, end=end)
    total_r = sum(r.balance for r in revenue)
    total_e = sum(r.balance for r in expenses)
    return IncomeStatement(start=start, end=end, revenue=revenue, expenses=expenses,
                           total_revenue=total_r, total_expenses=total_e, net_income=total_r - total_e)

def trial_balance(db: Session, start: date, end: date) -> TrialBalance:
    q = (
        select(Account.id, Account.code, Account.name,
               func.coalesce(func.sum(JournalEntryLine.debit), 0).label("td"),
               func.coalesce(func.sum(JournalEntryLine.credit), 0).label("tc"))
        .outerjoin(JournalEntryLine, JournalEntryLine.account_id == Account.id)
        .outerjoin(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
        .where((JournalEntry.date >= start) | (JournalEntry.id == None))
        .where((JournalEntry.date <= end) | (JournalEntry.id == None))
        .group_by(Account.id, Account.code, Account.name)
    )
    rows = db.execute(q).all()
    tb_rows = [TrialBalanceRow(account_id=r.id, account_code=r.code, account_name=r.name,
                               total_debit=Decimal(str(r.td)), total_credit=Decimal(str(r.tc)))
               for r in rows]
    return TrialBalance(start=start, end=end, rows=tb_rows,
                        total_debit=sum(r.total_debit for r in tb_rows),
                        total_credit=sum(r.total_credit for r in tb_rows))

def cash_flow(db: Session, start: date, end: date) -> CashFlow:
    sections = {}
    for cat in ("OPERATING", "INVESTING", "FINANCING"):
        q = (
            select(Account.id, Account.code, Account.name,
                   func.coalesce(func.sum(JournalEntryLine.debit), 0).label("td"),
                   func.coalesce(func.sum(JournalEntryLine.credit), 0).label("tc"))
            .join(JournalEntryLine, JournalEntryLine.account_id == Account.id)
            .join(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
            .where(Account.cash_flow_category == cat)
            .where(JournalEntry.date >= start, JournalEntry.date <= end)
            .group_by(Account.id, Account.code, Account.name)
        )
        rows = db.execute(q).all()
        cf_rows = [CashFlowRow(account_id=r.id, account_code=r.code, account_name=r.name,
                               net_amount=Decimal(str(r.td)) - Decimal(str(r.tc)))
                   for r in rows]
        sections[cat.lower()] = CashFlowSection(category=cat, rows=cf_rows,
                                                 total=sum(r.net_amount for r in cf_rows))
    net = sections["operating"].total + sections["investing"].total + sections["financing"].total
    return CashFlow(start=start, end=end, **sections, net_change=net)
```

- [ ] **Step 4: Implement reports.py router (JSON only)**

Create `backend/app/api/v1/reports.py`:
```python
from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.schemas.report import BalanceSheet, IncomeStatement, TrialBalance, CashFlow
from app.services import report_service as rs

router = APIRouter(prefix="/reports", tags=["reports"])
_auth = Depends(get_current_user)

@router.get("/balance-sheet", response_model=BalanceSheet)
def balance_sheet_endpoint(date: date = Query(...), db: Session = Depends(get_db), _=_auth):
    return rs.balance_sheet(db, date)

@router.get("/income-statement", response_model=IncomeStatement)
def income_statement_endpoint(
    start: date = Query(...), end: date = Query(...),
    db: Session = Depends(get_db), _=_auth,
):
    return rs.income_statement(db, start, end)

@router.get("/trial-balance", response_model=TrialBalance)
def trial_balance_endpoint(
    start: date = Query(...), end: date = Query(...),
    db: Session = Depends(get_db), _=_auth,
):
    return rs.trial_balance(db, start, end)

@router.get("/cash-flow", response_model=CashFlow)
def cash_flow_endpoint(
    start: date = Query(...), end: date = Query(...),
    db: Session = Depends(get_db), _=_auth,
):
    return rs.cash_flow(db, start, end)
```

- [ ] **Step 5: Update router.py**

Edit `backend/app/api/v1/router.py`:
```python
from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.accounts import router as accounts_router
from app.api.v1.journal_entries import router as journal_router
from app.api.v1.reports import router as reports_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(accounts_router)
router.include_router(journal_router)
router.include_router(reports_router)
```

- [ ] **Step 6: Run report tests**

```bash
.venv\Scripts\python -m pytest tests/test_reports.py -v
```
Expected: all 5 tests PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/report_service.py backend/app/api/v1/reports.py \
        backend/app/api/v1/router.py backend/tests/test_reports.py
git commit -m "feat: report service and JSON report endpoints"
```

---

## Task 9: Export Service + /reports/*/export Endpoints

**Files:**
- Create: `backend/app/services/export_service.py`
- Modify: `backend/app/api/v1/reports.py`

- [ ] **Step 1: Implement export_service.py**

Create `backend/app/services/export_service.py`:
```python
from io import BytesIO
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from app.schemas.report import BalanceSheet, IncomeStatement, TrialBalance, CashFlow

def _fmt(d: Decimal) -> str:
    return f"{d:,.2f}"

def _pdf_table(data: list[list], col_widths=None) -> Table:
    t = Table(data, colWidths=col_widths or [350, 120])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f9fa")]),
    ]))
    return t

def balance_sheet_pdf(report: BalanceSheet) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Balance Sheet — as of {report.as_of}", styles["Title"]),
        Spacer(1, 12),
        Paragraph("Assets", styles["Heading2"]),
    ]
    data = [["Account", "Balance"]]
    for r in report.assets:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Assets", _fmt(report.total_assets)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Liabilities", styles["Heading2"]))
    data = [["Account", "Balance"]]
    for r in report.liabilities:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Liabilities", _fmt(report.total_liabilities)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Equity", styles["Heading2"]))
    data = [["Account", "Balance"]]
    for r in report.equity:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Equity", _fmt(report.total_equity)])
    elements.append(_pdf_table(data))
    doc.build(elements)
    return buf.getvalue()

def income_statement_pdf(report: IncomeStatement) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Income Statement — {report.start} to {report.end}", styles["Title"]),
        Spacer(1, 12),
        Paragraph("Revenue", styles["Heading2"]),
    ]
    data = [["Account", "Amount"]]
    for r in report.revenue:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Revenue", _fmt(report.total_revenue)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Expenses", styles["Heading2"]))
    data = [["Account", "Amount"]]
    for r in report.expenses:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Expenses", _fmt(report.total_expenses)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Net Income: {_fmt(report.net_income)}", styles["Heading2"]))
    doc.build(elements)
    return buf.getvalue()

def trial_balance_pdf(report: TrialBalance) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Trial Balance — {report.start} to {report.end}", styles["Title"]),
        Spacer(1, 12),
    ]
    data = [["Account Code", "Account Name", "Debit", "Credit"]]
    for r in report.rows:
        data.append([r.account_code, r.account_name, _fmt(r.total_debit), _fmt(r.total_credit)])
    data.append(["", "Totals", _fmt(report.total_debit), _fmt(report.total_credit)])
    t = Table(data, colWidths=[80, 250, 80, 80])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
    ]))
    elements.append(t)
    doc.build(elements)
    return buf.getvalue()

def cash_flow_pdf(report: CashFlow) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Cash Flow Statement — {report.start} to {report.end}", styles["Title"]),
        Spacer(1, 12),
    ]
    for section in (report.operating, report.investing, report.financing):
        elements.append(Paragraph(f"{section.category.title()} Activities", styles["Heading2"]))
        data = [["Account", "Net Amount"]]
        for r in section.rows:
            data.append([f"{r.account_code} {r.account_name}", _fmt(r.net_amount)])
        data.append([f"Net {section.category.title()}", _fmt(section.total)])
        elements.append(_pdf_table(data))
        elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Net Change in Cash: {_fmt(report.net_change)}", styles["Heading2"]))
    doc.build(elements)
    return buf.getvalue()

# --- Excel exports ---

def _header_row(ws, values, fill_color="2c3e50"):
    fill = PatternFill(fill_type="solid", fgColor=fill_color)
    for col, v in enumerate(values, 1):
        cell = ws.cell(row=1, column=col, value=v)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")

def balance_sheet_excel(report: BalanceSheet) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Balance Sheet"
    ws.append([f"Balance Sheet as of {report.as_of}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Section", "Account Code", "Account Name", "Balance"])
    for r in report.assets:
        ws.append(["Asset", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Assets", float(report.total_assets)])
    for r in report.liabilities:
        ws.append(["Liability", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Liabilities", float(report.total_liabilities)])
    for r in report.equity:
        ws.append(["Equity", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Equity", float(report.total_equity)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()

def income_statement_excel(report: IncomeStatement) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Income Statement"
    ws.append([f"Income Statement {report.start} to {report.end}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Section", "Account Code", "Account Name", "Amount"])
    for r in report.revenue:
        ws.append(["Revenue", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Revenue", float(report.total_revenue)])
    for r in report.expenses:
        ws.append(["Expense", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Expenses", float(report.total_expenses)])
    ws.append(["", "", "Net Income", float(report.net_income)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()

def trial_balance_excel(report: TrialBalance) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Trial Balance"
    ws.append([f"Trial Balance {report.start} to {report.end}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Account Code", "Account Name", "Debit", "Credit"])
    for r in report.rows:
        ws.append([r.account_code, r.account_name, float(r.total_debit), float(r.total_credit)])
    ws.append(["", "Totals", float(report.total_debit), float(report.total_credit)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()

def cash_flow_excel(report: CashFlow) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cash Flow"
    ws.append([f"Cash Flow Statement {report.start} to {report.end}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Category", "Account Code", "Account Name", "Net Amount"])
    for section in (report.operating, report.investing, report.financing):
        for r in section.rows:
            ws.append([section.category, r.account_code, r.account_name, float(r.net_amount)])
        ws.append(["", "", f"Net {section.category}", float(section.total)])
    ws.append(["", "", "Net Change in Cash", float(report.net_change)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()

REPORT_EXPORTERS = {
    ("balance-sheet", "pdf"): balance_sheet_pdf,
    ("balance-sheet", "excel"): balance_sheet_excel,
    ("income-statement", "pdf"): income_statement_pdf,
    ("income-statement", "excel"): income_statement_excel,
    ("trial-balance", "pdf"): trial_balance_pdf,
    ("trial-balance", "excel"): trial_balance_excel,
    ("cash-flow", "pdf"): cash_flow_pdf,
    ("cash-flow", "excel"): cash_flow_excel,
}
```

- [ ] **Step 2: Add export endpoints to reports.py**

Append to `backend/app/api/v1/reports.py`:
```python
from typing import Literal
from fastapi import HTTPException
from fastapi.responses import Response
from app.core.deps import require_role
from app.services.export_service import REPORT_EXPORTERS
from app.services import report_service as rs

_export_roles = Depends(require_role(["admin", "accountant"]))

MEDIA_TYPES = {
    "pdf": ("application/pdf", ".pdf"),
    "excel": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"),
}

def _export_response(data: bytes, fmt: str, name: str) -> Response:
    media_type, ext = MEDIA_TYPES[fmt]
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={name}{ext}"},
    )

@router.get("/balance-sheet/export")
def balance_sheet_export(
    date: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.balance_sheet(db, date)
    fn = REPORT_EXPORTERS[("balance-sheet", format)]
    return _export_response(fn(report), format, f"balance-sheet-{date}")

@router.get("/income-statement/export")
def income_statement_export(
    start: date = Query(...), end: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.income_statement(db, start, end)
    fn = REPORT_EXPORTERS[("income-statement", format)]
    return _export_response(fn(report), format, f"income-statement-{start}-{end}")

@router.get("/trial-balance/export")
def trial_balance_export(
    start: date = Query(...), end: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.trial_balance(db, start, end)
    fn = REPORT_EXPORTERS[("trial-balance", format)]
    return _export_response(fn(report), format, f"trial-balance-{start}-{end}")

@router.get("/cash-flow/export")
def cash_flow_export(
    start: date = Query(...), end: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.cash_flow(db, start, end)
    fn = REPORT_EXPORTERS[("cash-flow", format)]
    return _export_response(fn(report), format, f"cash-flow-{start}-{end}")
```

- [ ] **Step 3: Write export smoke tests**

Append to `backend/tests/test_reports.py`:
```python
def test_balance_sheet_pdf_export(admin_client, seeded):
    resp = admin_client.get("/api/v1/reports/balance-sheet/export",
        params={"date": "2026-01-31", "format": "pdf"})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content[:4] == b"%PDF"

def test_income_statement_excel_export(admin_client, seeded):
    resp = admin_client.get("/api/v1/reports/income-statement/export",
        params={"start": "2026-01-01", "end": "2026-01-31", "format": "excel"})
    assert resp.status_code == 200
    assert "spreadsheetml" in resp.headers["content-type"]

def test_viewer_cannot_export(viewer_client, admin_client, seeded):
    resp = viewer_client.get("/api/v1/reports/balance-sheet/export",
        params={"date": "2026-01-31", "format": "pdf"})
    assert resp.status_code == 403
```

- [ ] **Step 4: Run all report tests**

```bash
.venv\Scripts\python -m pytest tests/test_reports.py -v
```
Expected: all 8 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/export_service.py backend/app/api/v1/reports.py \
        backend/tests/test_reports.py
git commit -m "feat: PDF and Excel export for all four reports"
```

---

## Task 10: Dashboard + Full Test Suite Run

**Files:**
- Create: `backend/app/api/v1/dashboard.py`
- Modify: `backend/app/api/v1/router.py`

- [ ] **Step 1: Write failing dashboard test**

Append to `backend/tests/test_reports.py`:
```python
def test_dashboard(admin_client, seeded):
    resp = admin_client.get("/api/v1/dashboard")
    assert resp.status_code == 200
    body = resp.json()
    assert "total_assets" in body
    assert "total_liabilities" in body
    assert "equity" in body
    assert "net_income_current_month" in body
    assert isinstance(body["recent_entries"], list)

def test_viewer_can_access_dashboard(viewer_client, admin_client, seeded):
    resp = viewer_client.get("/api/v1/dashboard")
    assert resp.status_code == 200
```

- [ ] **Step 2: Run to confirm failure**

```bash
.venv\Scripts\python -m pytest tests/test_reports.py::test_dashboard -v
```
Expected: FAIL — endpoint not found.

- [ ] **Step 3: Implement dashboard.py**

Create `backend/app/api/v1/dashboard.py`:
```python
from datetime import date, datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.journal_entry import JournalEntry
from app.schemas.report import DashboardOut, RecentEntry
from app.services import report_service as rs

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

@router.get("", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), _=Depends(get_current_user)):
    today = date.today()
    bs = rs.balance_sheet(db, today)
    month_start = today.replace(day=1)
    is_ = rs.income_statement(db, month_start, today)
    recent = db.scalars(
        select(JournalEntry).order_by(JournalEntry.date.desc()).limit(10)
    ).all()
    return DashboardOut(
        total_assets=bs.total_assets,
        total_liabilities=bs.total_liabilities,
        equity=bs.total_equity,
        net_income_current_month=is_.net_income,
        recent_entries=[
            RecentEntry(id=e.id, date=e.date, description=e.description, reference=e.reference)
            for e in recent
        ],
    )
```

- [ ] **Step 4: Final router.py**

Edit `backend/app/api/v1/router.py`:
```python
from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.accounts import router as accounts_router
from app.api.v1.journal_entries import router as journal_router
from app.api.v1.reports import router as reports_router
from app.api.v1.dashboard import router as dashboard_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(accounts_router)
router.include_router(journal_router)
router.include_router(reports_router)
router.include_router(dashboard_router)
```

- [ ] **Step 5: Run full test suite**

```bash
.venv\Scripts\python -m pytest tests/ -v --cov=app --cov-report=term-missing
```
Expected: all tests PASS. Coverage report shows which lines remain untested.

- [ ] **Step 6: Start the server and verify health**

```bash
docker-compose up -d db
.venv\Scripts\alembic upgrade head
.venv\Scripts\uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000/docs` — all endpoints should appear in the Swagger UI.

- [ ] **Step 7: Final commit**

```bash
git add backend/app/api/v1/dashboard.py backend/app/api/v1/router.py
git commit -m "feat: dashboard endpoint and complete test suite"
```

---

## Self-Review

**Spec coverage check:**
- ✅ 5 DB tables (users, refresh_tokens, accounts, journal_entries, journal_entry_lines)
- ✅ Three roles: admin, accountant, viewer
- ✅ First user becomes admin
- ✅ Double-entry invariant enforced in schema + service
- ✅ All 4 reports: balance sheet, income statement, trial balance, cash flow
- ✅ PDF + Excel export for all 4 reports
- ✅ Viewer cannot export (403)
- ✅ Dashboard endpoint with current-month net income + recent entries
- ✅ JWT access token (15m) + refresh token (7d, DB-stored, revocable)
- ✅ Paginated journal entry list

**Type consistency:** `AccountBalance`, `CashFlowSection`, `RecentEntry` used consistently across `report_service.py`, `schemas/report.py`, `dashboard.py`.

**No placeholders found.**
