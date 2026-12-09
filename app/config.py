from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration.

    All credentials and endpoints are required: the app refuses to start if an
    environment variable (or the local .env file) is missing, instead of
    silently falling back to a development default. See .env.example.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str
    minio_endpoint: str
    minio_access_key: str
    minio_secret_key: str
    minio_bucket: str
    admin_token: str
    port: int = 5000


settings = Settings()
