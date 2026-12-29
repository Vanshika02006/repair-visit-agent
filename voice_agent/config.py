"""Settings, read once from the environment (.env is loaded if present)."""
import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

LLM_MODEL = os.getenv("LLM_MODEL", "ollama:hermes3:8b")          # any "provider:model" LangChain knows
EMBED_MODEL = os.getenv("EMBED_MODEL", "ollama:bge-m3")           # multilingual, so Hindi questions match English FAQs
POSTGRES_URL = os.getenv("POSTGRES_URL", "")                      # empty = start the bundled local server
MONGO_URL = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")

MAX_CALL_ATTEMPTS = 2      # no answer / wrong key: try once more, then a person takes over
MAX_CLARIFICATIONS = 2     # how many times we re-ask for a time before giving up


def tomorrow() -> date:
    return date.today() + timedelta(days=1)
