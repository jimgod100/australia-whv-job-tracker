from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./tracker.db"
    cors_origins: list[str] = ["http://localhost:3000"]
    deployment_mode: str = "local"
    api_token: str = ""
    gmail_enabled: bool = False
    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_redirect_uri: str = "http://localhost:3000/gmail/callback"
    gmail_token_key: str = ""
    gmail_storage_path: str = "/home/tracker/.local/share/whv/gmail.enc"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
