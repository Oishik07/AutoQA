import os
import sys
import asyncio
import logging

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend.app.config import settings
from backend.app.models.schemas import ExecuteRequest
from backend.app.services.agent import BrowserAgent

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("main")

app = FastAPI(
    title="AI Browser Automation Assistant",
    description="FastAPI backend for driving browser automation via LLM tool calling",
    version="1.0.0"
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure the screenshots directory exists under static
os.makedirs(settings.SCREENSHOT_DIR, exist_ok=True)

# Route to serve the frontend homepage directly at root '/'
@app.get("/")
async def get_index():
    index_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Frontend index.html not found. Please place it in app/static."}

# Mount static files (HTML, CSS, JS, Screenshots) at /static
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/health")
async def health_check():
    """Health check endpoint to verify system status and loaded API keys."""
    # Summarize which keys are available
    available_keys = {
        "groq": settings.GROQ_API_KEY is not None and settings.GROQ_API_KEY != "your_groq_api_key_here",
        "gemini": settings.GEMINI_API_KEY is not None and settings.GEMINI_API_KEY != "your_gemini_api_key_here",
        "openai": settings.OPENAI_API_KEY is not None and settings.OPENAI_API_KEY != "your_openai_api_key_here"
    }
    
    return {
        "status": "healthy",
        "default_provider": settings.LLM_PROVIDER,
        "default_model": settings.LLM_MODEL,
        "headless_default": settings.HEADLESS,
        "available_providers": [provider for provider, available in available_keys.items() if available]
    }

@app.post("/execute")
async def execute_prompt(req: ExecuteRequest):
    """
    Accepts a natural language browser automation instruction.
    Returns a streamed NDJSON response with logs, screenshots, and summary.
    """
    try:
        agent = BrowserAgent(
            prompt=req.prompt,
            provider=req.provider,
            model=req.model,
            headless=req.headless
        )
    except ValueError as ve:
        logger.error(f"Agent setup failed: {ve}")
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Failed to initialize agent: {e}")
        raise HTTPException(status_code=500, detail=f"Agent initialization error: {str(e)}")

    logger.info(f"Starting execution for prompt: '{req.prompt}' (provider={agent.provider})")
    
    return StreamingResponse(
        agent.run_generator(),
        media_type="application/x-ndjson"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False
    )
