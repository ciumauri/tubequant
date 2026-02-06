from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "TubeQuant"
    debug: bool = False

    database_url: str = "postgresql://user:password@localhost:5432/tubequant"

    # JWT
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24h
    refresh_token_expire_days: int = 30

    # YouTube Data API v3 (quota: 10k units/day)
    youtube_api_key: str = ""

    # Redis (Celery broker)
    redis_url: str = "redis://localhost:6379/0"

    # CORS
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        if isinstance(self.cors_origins, str):
            return [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return list(self.cors_origins) if self.cors_origins else ["http://localhost:3000"]

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


settings = Settings()
