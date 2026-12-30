import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_env: str = "development"

    # ── Supabase / Postgres ─────────────────────────────────────────────
    # Primary connection for long-lived services (session mode, supports
    # prepared statements).  Used by API gateway, orchestrator, Alembic.
    supabase_db_url: str = (
        "postgresql+asyncpg://agent_office:password@localhost:5432/agent_office"
    )
    # Transaction pooler URL (port 6543).  Use for high-concurrency short
    # request paths (Celery tasks, one-off scripts).
    # IMPORTANT: When using the transaction pooler, prepared statements are
    # NOT supported.  Pass prepared_statement_cache_size=0 in asyncpg
    # connect_args, or statement_cache_size=0 for asyncpg directly.
    supabase_db_pooler_url: str = ""

    # Supabase project credentials
    supabase_url: str = ""
    supabase_anon_key: str = ""           # read-only; safe for NEXT_PUBLIC_
    supabase_service_role_key: str = ""   # BACKEND-ONLY; never send to browser

    # ── Redis ───────────────────────────────────────────────────────────
    # Supabase does NOT provide Redis.  Use DigitalOcean Managed Redis or
    # a self-hosted Droplet Redis instance.
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ── Qwen / DashScope ────────────────────────────────────────────────
    # NOTE: Now configured for X.AI Grok (OpenAI-compatible API)
    qwen_api_key: str = ""
    qwen_base_url: str = "https://api.x.ai/v1"
    qwen_model_main: str = "grok-4-1-fast-reasoning"
    qwen_model_light: str = "grok-4-1-fast-reasoning"

    # Legacy aliases — kept so existing agent code does not break
    @property
    def dashscope_api_key(self) -> str:
        return self.qwen_api_key

    @property
    def dashscope_base_url(self) -> str:
        return self.qwen_base_url

    @property
    def dashscope_model(self) -> str:
        return self.qwen_model_main

    # Legacy alias so runtime/, agents/ code using settings.database_url still works
    @property
    def database_url(self) -> str:
        return self.supabase_db_url

    # ── Tavily Search ────────────────────────────────────────────────────
    # BACKEND-ONLY.  Never expose TAVILY_API_KEY to the browser or logs.
    tavily_api_key: str = ""
    tavily_max_results: int = 5
    tavily_timeout_seconds: int = 20

    # ── Archive Room ─────────────────────────────────────────────────────
    # Canonical directory lives on the DigitalOcean Droplet.
    # App Platform containers must NOT be used as the sole archive store.
    archive_room_path: str = "/opt/agent-office/archive-room"

    # ── Telegram ─────────────────────────────────────────────────────────
    telegram_bot_token: str = ""

    # ── X / Twitter ──────────────────────────────────────────────────────
    x_api_key: str = ""
    x_api_secret: str = ""
    x_bearer_token: str = ""
    x_client_id: str = ""
    x_client_secret: str = ""

    # ── SMTP / Email ──────────────────────────────────────────────────────
    # Resend email delivery service
    smtp_host: str = "smtp.resend.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    class Config:
        env_file = ".env"
        # Allow both QWEN_API_KEY and legacy DASHSCOPE_API_KEY to map to
        # qwen_api_key so migration is backward-compatible.
        populate_by_name = True
        extra = "ignore"


settings = Settings()
