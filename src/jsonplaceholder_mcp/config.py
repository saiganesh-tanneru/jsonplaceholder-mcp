from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    jsonplaceholder_base_url: str = "https://jsonplaceholder.typicode.com"
    oauth_introspection_url: str = ""
    oauth_client_id: str = ""
    oauth_client_secret: str = ""
    allowed_origins: list[str] = ["localhost", "127.0.0.1"]
    prometheus_port: int = 9090
    otlp_endpoint: str = "http://localhost:4317"

    model_config = {"env_file": ".env"}


settings = Settings()
