"""Environment-based application configuration."""
import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

def default_database_path() -> str:
    root=Path(os.getenv("LOCALAPPDATA", str(Path.home() / ".local" / "share")))
    return str(root / "Project06" / "project06.db")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PROJECT06_", env_file=".env", extra="ignore")
    database_path: str = Field(default_factory=default_database_path)
    backend_url: str = "http://127.0.0.1:8000"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:0.5b"
    max_iterations: int = 8
    max_tool_calls: int = 16
    timeout_seconds: float = 10
    retry_count: int = 2
    local_tokens: str = "{}"

    def tokens(self) -> dict[str, dict]:
        import json
        return json.loads(self.local_tokens)


settings = Settings()
