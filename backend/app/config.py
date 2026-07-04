import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # LLM Settings
    LLM_PROVIDER: str = "groq"
    LLM_MODEL: str = "llama-3.1-8b-instant"
    
    # API Keys
    GROQ_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None
    
    # Browser Settings
    HEADLESS: bool = True
    
    # Server Settings
    PORT: int = 8000
    HOST: str = "127.0.0.1"
    
    # Screenshot storage directory (inside static files folder)
    SCREENSHOT_DIR: str = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "static", "screenshots")
    )

    model_config = SettingsConfigDict(
        # Look for .env in the root project directory (2 levels up from backend/app/)
        env_file=os.path.abspath(
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
        ),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()

# Ensure screenshots directory exists
os.makedirs(settings.SCREENSHOT_DIR, exist_ok=True)
