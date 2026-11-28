from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database. Production: postgresql://user:pass@host:5432/db (Supabase/Neon).
    # Local dev/test may use sqlite:///./dev.db — never used in production.
    database_url: str = "sqlite:///./dev.db"

    # JWT
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 1 day

    # CORS: comma-separated origins, e.g. http://localhost:5173,https://app.vercel.app
    cors_origins: str = "http://localhost:5173"

    # PDF storage. If supabase_url + service key are set, PDFs go to Supabase
    # Storage bucket `po-pdfs`. Otherwise they are stored under ./storage (dev only).
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "po-pdfs"
    storage_local_dir: str = "./storage"

    # Upload limits
    max_pdf_size_mb: int = 5

    # Seed users (used by scripts/seed_users.py)
    seed_user_password: str = "ChangeMe123!"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_pdf_size_bytes(self) -> int:
        return self.max_pdf_size_mb * 1024 * 1024


settings = Settings()
