from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://fileforge:fileforge_secret@localhost:5432/processing_db"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://fileforge:fileforge_secret@rabbitmq:5672/"
    minio_endpoint: str = "minio:9000"
    minio_access_key: str = "fileforge"
    minio_secret_key: str = "fileforge_secret"
    minio_bucket: str = "fileforge-uploads"
    minio_thumbnails_bucket: str = "fileforge-thumbnails"
    minio_secure: bool = False
    jaeger_endpoint: str | None = None
    max_retries: int = 3

    model_config = {"env_file": ".env"}


settings = Settings()
