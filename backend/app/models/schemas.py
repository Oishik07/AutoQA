from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class ExecuteRequest(BaseModel):
    prompt: str = Field(..., description="Natural language instructions for the browser automation assistant")
    provider: Optional[str] = Field(None, description="LLM provider override (groq, gemini, openai)")
    model: Optional[str] = Field(None, description="LLM model override (e.g. llama-3.1-8b-instant, gemini-2.5-flash)")
    headless: Optional[bool] = Field(None, description="Headless browser execution override")

class LogMessage(BaseModel):
    timestamp: str
    level: str  # info, error, warning, success
    message: str

class ExecuteResponse(BaseModel):
    success: bool
    logs: List[Dict[str, Any]]
    screenshot_url: Optional[str] = None
    summary: str
    error: Optional[str] = None
