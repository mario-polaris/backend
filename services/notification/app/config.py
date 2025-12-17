from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://fileforge:fileforge_secret@localhost:5432/notification_db"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://fileforge:fileforge_secret@rabbitmq:5672/"
    jaeger_endpoint: str | None = None

    # Webhook delivery
    webhook_timeout_seconds: int = 10
    webhook_max_retries: int = 5
    webhook_retry_base_delay: int = 5  # seconds, exponential backoff

    model_config = {"env_file": ".env"}


settings = Settings()
