import os


class Settings:
    app_name: str = os.getenv("APP_NAME", "Sample API")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./app.db")
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "your_secret_key_here")
    token_expiration_time: int = 600  # 10 minutes in seconds


settings = Settings()
