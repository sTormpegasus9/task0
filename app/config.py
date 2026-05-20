from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

class Settings(BaseSettings):
    GROQ_API_KEY: str
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    LLM_MODEL: str = "llama-3.1-8b-instant"
    DATABASE_URL: str = "greenpack.db"
    ERP_CSV_PATH: str = "data/erp_records.csv"
    CHROMA_PERSIST_DIR: str = "chroma_store"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

@lru_cache
def get_settings() -> Settings:
    """Returns application settings, cached."""
    return Settings()
