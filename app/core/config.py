from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    secret_key: SecretStr = Field(min_length=32)
    database_url: SecretStr
    admin_username: str = "evaluador"
    admin_password_hash: SecretStr
    token_minutes: int = Field(default=15, ge=1, le=60)
