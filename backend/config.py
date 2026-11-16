"""Server-side configuration loader for RA pi.

Security guarantees:
- Loads OPENROUTER_API_KEY and related settings strictly server-side from environment / .env.
- Never exposes raw API keys to API responses, audit logs, or frontend bundles.
"""

from dataclasses import dataclass
import os
from pathlib import Path
import secrets
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv_file(env_path: Path) -> None:
    """Parse key=value pairs from .env if present without overriding existing process env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv_file(ROOT_DIR / ".env")


@dataclass
class Settings:
    app_name: str = "RA π"
    app_descriptor: str = "REGULATORY & PHARMA INTELLIGENCE"
    app_version: str = os.getenv("RA_PI_APP_VERSION", "2.5.0")
    demo_mode: bool = os.getenv("RA_PI_DEMO_MODE", "true").lower() in ("1", "true", "yes")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///data/ra_pi_platform.db")
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "").strip()
    openrouter_model: str = os.getenv(
        "OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free"
    ).strip()
    openrouter_base_url: str = os.getenv(
        "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions"
    ).strip()
    openrouter_timeout: float = float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "35"))

    @property
    def openrouter_fallback_models(self) -> List[str]:
        raw = os.getenv(
            "OPENROUTER_FALLBACK_MODELS",
            "baidu/ernie-5.5-flash-preview:free,google/gemma-4-31b-it:free,nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        )
        return [m.strip() for m in raw.split(",") if m.strip()]

    @property
    def sqlite_path(self) -> Path:
        url = self.database_url
        if url.startswith("sqlite:///"):
            rel = url.replace("sqlite:///", "", 1)
            p = Path(rel)
            return p if p.is_absolute() else (ROOT_DIR / p)
        return ROOT_DIR / "data" / "ra_pi_platform.db"

    @property
    def upload_dir(self) -> Path:
        env_up = os.getenv("RA_PI_UPLOAD_DIR", "").strip()
        p = Path(env_up) if env_up else (self.sqlite_path.parent / "ra_pi_uploads")
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def auth_secret(self) -> str:
        env_sec = os.getenv("RA_PI_AUTH_SECRET", "").strip()
        if env_sec:
            return env_sec
        sec_file = self.sqlite_path.parent / ".session_secret"
        try:
            sec_file.parent.mkdir(parents=True, exist_ok=True)
            if sec_file.exists():
                val = sec_file.read_text(encoding="utf-8").strip()
                if len(val) >= 32:
                    return val
            val = secrets.token_hex(32)
            sec_file.write_text(val, encoding="utf-8")
            return val
        except OSError:
            return "asws-local-ephemeral-signing-key"

    def get_safe_status(self) -> Dict[str, Any]:
        """Return strictly non-sensitive runtime status safe for UI rendering."""
        key = self.openrouter_api_key
        configured = bool(key and not key.startswith("your-"))
        return {
            "app_name": self.app_name,
            "app_descriptor": self.app_descriptor,
            "app_version": self.app_version,
            "ai_enabled": configured,
            "ai_status": "Connected" if configured else "Local Rule Engine",
        }


settings = Settings()
