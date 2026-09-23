from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./tracker.db"
    cors_origins: list[str] = ["http://localhost:3000"]
    deployment_mode: str = "local"
    api_token: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
