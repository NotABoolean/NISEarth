"""Centralized repository paths for the NISEarth pipeline."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
WORK = ROOT / "data" / "work"
WEB_DATA = ROOT / "web" / "public" / "data"
ENV_FILE = ROOT / ".env"
