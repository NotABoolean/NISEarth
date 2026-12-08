"""Backwards-compatible configuration facade for legacy pipeline scripts.

New code should import directly from ``nisearth.cases``, ``nisearth.env``, and ``nisearth.paths``.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from nisearth.cases import CASES, published_cases  # noqa: E402
from nisearth.env import earthdata_login, load_env  # noqa: E402
from nisearth.paths import ENV_FILE, RAW, ROOT, WEB_DATA, WORK  # noqa: E402

__all__ = [
    "CASES",
    "ENV_FILE",
    "RAW",
    "ROOT",
    "WEB_DATA",
    "WORK",
    "earthdata_login",
    "load_env",
    "published_cases",
]
