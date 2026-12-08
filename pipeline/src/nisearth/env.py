"""Environment loading, NASA Earthdata/FIRMS authentication, and secret-leak guards."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from nisearth.paths import ENV_FILE

SECRET_ENV_VARS = ("EARTHDATA_TOKEN", "EARTHDATA_PASSWORD", "FIRMS_MAP_KEY")


def load_env(env_file: Path = ENV_FILE) -> None:
    """Load variables from the project .env file into os.environ without overwriting existing ones."""
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def earthdata_login() -> Any:
    """Authenticate against NASA Earthdata using EARTHDATA_TOKEN or EARTHDATA_USERNAME/PASSWORD."""
    import earthaccess

    load_env()
    has_token = bool(os.environ.get("EARTHDATA_TOKEN"))
    has_creds = bool(os.environ.get("EARTHDATA_USERNAME") and os.environ.get("EARTHDATA_PASSWORD"))
    if not (has_token or has_creds):
        raise SystemExit(f"Faltan credenciales: copia .env.example a .env y rellénalo ({ENV_FILE})")
    auth = earthaccess.login(strategy="environment")
    if not auth or not auth.authenticated:
        raise SystemExit("Earthdata rechazó las credenciales del .env")
    return auth


def get_firms_key() -> str:
    """Return FIRMS_MAP_KEY from environment/.env or exit with an actionable error."""
    load_env()
    key = os.environ.get("FIRMS_MAP_KEY")
    if not key:
        raise SystemExit("Falta FIRMS_MAP_KEY en .env")
    return key


def find_leaked_secrets(text: str) -> list[str]:
    """Return names of loaded secret env vars (>= 6 chars) whose values appear in `text`."""
    leaked: list[str] = []
    for var in SECRET_ENV_VARS:
        val = os.environ.get(var, "").strip()
        if len(val) >= 6 and val in text:
            leaked.append(var)
    return leaked
