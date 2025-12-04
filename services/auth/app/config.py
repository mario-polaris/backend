from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://fileforge:fileforge_secret@localhost:5432/auth_db"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret_key: str = "change-me-in-production-use-a-real-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    grpc_port: int = 50051
    http_port: int = 8001
    jaeger_endpoint: str | None = None

    model_config = {"env_file": ".env"}


settings = Settings()
