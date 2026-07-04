# AI Browser Automation Assistant

A production-ready MVP of an AI Browser Automation Assistant that accepts natural language prompts, translates them into browser operations using an LLM tool-calling loop, and executes them sequentially using Playwright. 

This project does not compile or generate temporary test scripts; the LLM directly invokes browser tools through a unified API client.

## Features

- **Sequential Tool Calling**: Direct integration with Playwright tools (click, fill, navigate, hover, select, take screenshots, get element state).
- **Self-Correction**: Full error feedback is piped back to the LLM agent, allowing it to adapt selectors, wait, or retry if elements aren't immediately found.
- **NDJSON Streaming**: Live execution logs, screenshots, and progress updates stream in real-time to the frontend.
- **Unified LLM Support**: Built-in support for Groq (Llama), Google (Gemini), and OpenAI (GPT) using the standard `openai` python SDK.
- **Beautiful Dashboard**: Glassmorphic dark mode dashboard with predefined quickstart chips, terminal logger console, responsive gallery previews, and an expandable lightbox modal.

---

## Directory Architecture

```
Playright Automation/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI web server, routing, static files
│   │   ├── config.py          # App settings (.env parser)
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── schemas.py     # API Pydantic request/response models
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── browser.py     # Playwright Chromium wrapper and browser tools
│   │   │   └── agent.py       # LLM tool-calling agent orchestrator
│   │   └── static/
│   │       ├── index.html     # Dashboard layout
│   │       ├── style.css      # Dark theme styles (glowing details, animations)
│   │       └── app.js         # Streaming client and page interactions
│   └── requirements.txt       # Python library requirements
├── .env.example               # Configuration options template
└── README.md                  # Setup and execution instructions
```

---

## Setup & Installation

### 1. Prerequisites
- **Python**: Python 3.10 or higher.
- **LLM API Key**: You need at least one API Key (e.g. Groq, Gemini, or OpenAI).

### 2. Quick Setup (Windows)

1. Clone or copy this project folder.
2. Open PowerShell in the project directory:
   ```powershell
   # Create a virtual environment
   python -m venv venv

   # Activate virtual environment
   .\venv\Scripts\Activate.ps1

   # Install dependencies
   pip install -r backend/requirements.txt

   # Install Playwright browser dependencies
   playwright install chromium
   ```

### 3. Configure API Keys
Copy `.env.example` to a new file named `.env` and fill in your details:
```env
# LLM configuration (groq, gemini, or openai)
LLM_PROVIDER=groq
LLM_MODEL=llama-3.1-8b-instant

# Provide your API key here:
GROQ_API_KEY=gsk_your_groq_key_here
GEMINI_API_KEY=AIzaSy...
OPENAI_API_KEY=sk-...

# True to run browser hidden, False to watch it execute live
HEADLESS=true
```

---

## How to Run

1. Make sure your virtual environment is active, then launch the FastAPI server:
   ```powershell
   python -m backend.app.main
   ```
2. Open your web browser and navigate to:
   **[http://localhost:8000](http://localhost:8000)**

3. Enter a natural language request in the prompt area or select one of the Quickstart suggestions. Example:
   > Open https://example.com, verify the heading is 'Example Domain', take a screenshot named 'verified', and summarize what you did.

4. Click **Execute Automation** and observe:
   - The **Live Terminal** console printing every LLM thought and Playwright action step-by-step.
   - The **Captured Visuals** gallery showing screenshots as they are taken in real-time.
   - The final **Automation Result** rendering at the bottom of the page.

---

## Code Quality Highlights

- **Unified Client Interface**: Uses the OpenAI compatibility API so that switching between Groq, Gemini, and OpenAI requires no core code changes.
- **Smart DOM Snippets**: In `browser.py`, `get_content()` filters the page and returns only interactive tag descriptions (ids, types, classes, text values) and a brief page-text preview. This protects the LLM from context-window bloat while providing full visibility.
- **Secure Handling**: Automatically masks password values in console outputs when form filling.
