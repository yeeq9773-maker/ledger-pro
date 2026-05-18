from pydantic import field_validator
from pydantic_settings import BaseSettings

SAFE_ALGORITHMS = {"HS256", "HS384", "HS512", "RS256", "RS384", "RS512"}

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    model_config = {"env_file": ".env"}

    @field_validator("ALGORITHM")
    @classmethod
    def algorithm_must_be_safe(cls, v: str) -> str:
        if v not in SAFE_ALGORITHMS:
            raise ValueError(f"ALGORITHM must be one of {SAFE_ALGORITHMS}")
        return v

settings = Settings()
