"""Application configuration loaded from the environment (and ``.env``)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """All runtime settings, sourced from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    # --- Cassandra ---
    cassandra_hosts: str = "127.0.0.1"
    cassandra_port: int = 9042
    cassandra_keyspace: str = "opsagent"
    cassandra_username: str = ""
    cassandra_password: str = ""
    cassandra_connect_timeout_seconds: float = 30.0

    # --- Simulator ---
    sim_tick_seconds: float = 5.0
    sim_random_faults: bool = True
    sim_fault_prob: float = 0.03

    # --- Agent ---
    agent_poll_seconds: float = 5.0
    verify_wait_ticks: int = 3
    max_actions_per_incident: int = 3
    max_agent_steps: int = 10
    skills_dir: str = "skills"
    escalation_cooldown_minutes: int = 30

    # --- LLM ---
    llm_mode: Literal["mock", "vertex"] = "mock"
    gemini_model: str = ""
    google_cloud_project: str = ""
    google_cloud_location: str = "global"
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 3

    # --- Logging ---
    log_format: Literal["text", "json"] = "text"

    # --- Notifications (email over SMTP, e.g. a Gmail app password) ---
    notify_enabled: bool = False
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_timeout_seconds: float = 10.0
    notify_from: str = ""
    notify_to: str = ""
    dashboard_url: str = "http://localhost:3000"
    digest_interval_seconds: float = Field(default=60.0, ge=10.0)

    # --- API ---
    api_host: str = "0.0.0.0"
    api_port: int = Field(
        default=8000,
        validation_alias=AliasChoices("API_PORT", "PORT"),
    )
    api_key: str = ""
    api_cors_origins: str = "http://localhost:3000"

    @property
    def hosts(self) -> list[str]:
        """Cassandra contact points parsed from the comma-separated list."""
        return [host.strip() for host in self.cassandra_hosts.split(",") if host.strip()]

    @property
    def notify_recipients(self) -> list[str]:
        """Email recipients parsed from the comma-separated list."""
        return [addr.strip() for addr in self.notify_to.split(",") if addr.strip()]

    @property
    def cors_origins(self) -> list[str]:
        """Allowed CORS origins parsed from the comma-separated list."""
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide cached settings instance."""
    return Settings()
