import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _load_streamlit_secrets() -> None:
    """On Streamlit Cloud, copy keys from Settings -> Secrets into environment variables."""
    try:
        import streamlit as st

        for key in ("GROQ_API_KEY", "TAVILY_API_KEY", "OPENAI_API_KEY"):
            if not os.getenv(key) and key in st.secrets:
                os.environ[key] = str(st.secrets[key])
    except Exception:
        pass  # not running in Streamlit, or no secrets configured


_load_streamlit_secrets()

BASE_DIR = Path(__file__).resolve().parent.parent


def _default_db_path() -> str:
    """Use the project folder when it's writable, otherwise the system temp folder
    (some hosts, like Streamlit Cloud, can't write to the app folder)."""
    import tempfile

    return str(BASE_DIR / "ecommerce.db") if os.access(BASE_DIR, os.W_OK) else os.path.join(tempfile.gettempdir(), "ecommerce.db")


DB_PATH = os.getenv("DB_PATH") or _default_db_path()
# Free open-source models via Groq (free key: https://console.groq.com/keys), e.g.
#   "groq:openai/gpt-oss-120b"  (default)   "groq:qwen/qwen3.6-27b"   "groq:openai/gpt-oss-20b" (faster)
# Fully offline with Ollama (https://ollama.com): "ollama:qwen3"  (pip install langchain-ollama)
CHAT_MODEL = os.getenv("CHAT_MODEL", "groq:openai/gpt-oss-120b")
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS", "3"))
ROW_LIMIT = int(os.getenv("ROW_LIMIT", "500"))


def get_llm(temperature: float = 0.0):
    from langchain.chat_models import init_chat_model

    if CHAT_MODEL.startswith("groq:") and not os.getenv("GROQ_API_KEY"):
        msg = ("GROQ_API_KEY is missing. Get a free key at https://console.groq.com/keys, then add it "
               "to your .env file (local) or to Manage app -> Settings -> Secrets (Streamlit Cloud) as:  "
               'GROQ_API_KEY = "gsk_..."')
        try:
            import streamlit as st

            st.error(msg)
            st.stop()
        except ImportError:
            raise RuntimeError(msg)

    return init_chat_model(CHAT_MODEL, temperature=temperature)
