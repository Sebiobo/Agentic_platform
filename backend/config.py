from pydantic_settings import BaseSettings, SettingsConfigDict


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
    BUILD_COMMAND_TIMEOUT_SECONDS: int = 300
    SANDBOX_BUILD_TIMEOUT_SECONDS: int = 600
    SANDBOX_START_TIMEOUT_SECONDS: int = 30


settings = Settings()