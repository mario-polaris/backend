from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    auth_grpc_host: str = "auth"
    auth_grpc_port: int = 50051
    redis_url: str = "redis://localhost:6379/0"
    upload_service_url: str = "http://upload:8002"
    processing_service_url: str = "http://processing:8003"
    notification_service_url: str = "http://notification:8004"
    billing_service_url: str = "http://billing:8005"
    jaeger_endpoint: str | None = None

    # Rate limiting
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 60

    model_config = {"env_file": ".env"}


settings = Settings()
