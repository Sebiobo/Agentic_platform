from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_SECRETS = {
    "change-me",
    "changeme",
    "change_me",
    "secret",
    "password",
    "dev-secret",
    "test-secret",
    "your-secret-key",
    "replace-me",
}

_ALLOWED_ALGORITHMS = {"HS256", "HS384", "HS512"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    GEMINI_API_KEY: str | None = None
    GROQ_API_KEY: str | None = None
    BUILD_WORKSPACE_DIR: str = "../workspace"
    BUILD_MAX_REPAIR_ROUNDS: int = 3
    SANDBOX_BUILD_TIMEOUT_SECONDS: int = 600
    SANDBOX_START_TIMEOUT_SECONDS: int = 30
    # Address browsers use for previews; "{port}" becomes the container port.
    PREVIEW_PUBLIC_URL: str = "http://127.0.0.1:{port}"
    # Comma-separated browser origins; empty disables CORS middleware.
    CORS_ORIGINS: str = ""

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        lowered = value.strip().lower()
        if len(value.strip()) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        if lowered in _PLACEHOLDER_SECRETS or lowered.startswith(
            ("change-me", "change_me")
        ):
            raise ValueError("SECRET_KEY must not be a known placeholder value")
        return value

    @field_validator("ALGORITHM")
    @classmethod
    def validate_algorithm(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in _ALLOWED_ALGORITHMS:
            raise ValueError(
                "ALGORITHM must be one of: " + ", ".join(sorted(_ALLOWED_ALGORITHMS))
            )
        return normalized

    @field_validator("ACCESS_TOKEN_EXPIRE_MINUTES")
    @classmethod
    def validate_token_expiry(cls, value: int) -> int:
        if not 1 <= value <= 10080:
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be between 1 and 10080")
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()
        ]


settings = Settings()
