from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://fileforge:fileforge_secret@localhost:5432/billing_db"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://fileforge:fileforge_secret@rabbitmq:5672/"
    jaeger_endpoint: str | None = None

    # Free tier limits
    free_tier_uploads_per_month: int = 100
    free_tier_storage_bytes: int = 1_073_741_824  # 1GB
    free_tier_processing_minutes: int = 60

    model_config = {"env_file": ".env"}


settings = Settings()
