from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://fileforge:fileforge_secret@localhost:5432/upload_db"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://fileforge:fileforge_secret@rabbitmq:5672/"
    minio_endpoint: str = "minio:9000"
    minio_access_key: str = "fileforge"
    minio_secret_key: str = "fileforge_secret"
    minio_bucket: str = "fileforge-uploads"
    minio_secure: bool = False
    max_upload_size_mb: int = 100
    jaeger_endpoint: str | None = None

    model_config = {"env_file": ".env"}


settings = Settings()
