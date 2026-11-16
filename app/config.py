from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "postgresql://postgres:devpass@localhost:5432/portal"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "devadmin"
    minio_secret_key: str = "devpass123"
    minio_bucket: str = "documents"
    admin_token: str = "dev-admin-token"
    port: int = 5000

settings = Settings()