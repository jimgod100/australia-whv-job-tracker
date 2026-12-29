from pydantic import Field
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
    sync_gmail_enabled: bool = False
    sync_seek_enabled: bool = False
    sync_indeed_enabled: bool = False
    sync_backpacker_enabled: bool = False
    sync_gmail_interval_minutes: int = Field(default=20, ge=5, le=1440)
    sync_seek_interval_minutes: int = Field(default=180, ge=60, le=10080)
    sync_indeed_interval_minutes: int = Field(default=180, ge=60, le=10080)
    sync_backpacker_interval_minutes: int = Field(default=360, ge=60, le=10080)
    sync_browser_path: str = "/home/tracker/.local/share/browser-sessions"
    sync_control_path: str = "/home/tracker/.local/share/sync-control"
    sync_auth_viewer_url: str = "http://localhost:6080/vnc_lite.html"
    sync_auth_timeout_minutes: int = Field(default=15, ge=5, le=30)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
