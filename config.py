"""Minimal runtime configuration shim for local smoke tests.

This file exists to allow importing modules in a dev environment
without requiring real secrets or external services.
"""
from types import SimpleNamespace


class Settings(SimpleNamespace):
    pass


# Minimal defaults used across agents and services during smoke runs.
settings = Settings(
    # Model / LLM clients (dummy values — do NOT use in production)
    dashscope_api_key="",
    dashscope_base_url="https://api.example.invalid",
    dashscope_model="dashscope-model-001",
    dashscope_model_light="dashscope-model-light-001",

    qwen_api_key="",
    qwen_base_url="https://api.example.invalid",
    qwen_model_light="qwen-light-001",

    # Database / infra
    database_url="sqlite+aiosqlite:///:memory:",
    supabase_db_url="",
    supabase_db_pooler_url="",
    celery_broker_url="memory://",
    app_env="development",

    # API / web
    autogen_service_url="http://localhost:8100",
    allowed_origins="*",

    # Auth / sessions
    secret_key="dev-secret",
    session_expire_minutes=60,

    # Third-party integrations (left blank to disable in smoke tests)
    tavily_api_key="",
    tavily_timeout_seconds=5,
    tavily_max_results=10,
    x_bearer_token="",

    # Login throttling defaults used by API routes
    login_rate_limit="10/minute",
    login_lockout_threshold=10,
    login_lockout_duration_minutes=60,
)


def get_settings() -> Settings:
    return settings
