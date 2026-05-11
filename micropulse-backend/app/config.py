from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL:                  str = "postgresql+asyncpg://micropulse:micropulse_secret@localhost:5432/micropulse"
    REDIS_URL:                     str = "redis://localhost:6379"
    SECRET_KEY:                    str = "your-super-secret-jwt-key-change-this"
    ALGORITHM:                     str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES:   int = 60

    SMTP_HOST:                     str = "smtp.gmail.com"
    SMTP_PORT:                     int = 587
    SMTP_USER:                     str = ""
    SMTP_PASSWORD:                 str = ""
    SLACK_BOT_TOKEN:               str = ""

    FRONTEND_URL:                  str = "http://localhost:5173"

    # ✅ These two are used by health_poller.py
    HEARTBEAT_TIMEOUT_SECONDS:     int = 90
    HEALTH_POLL_INTERVAL_SECONDS:  int = 30

    class Config:
        env_file = ".env"


settings = Settings()
