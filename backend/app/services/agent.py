import json
import logging
import datetime
from typing import AsyncGenerator, Dict, Any, List, Optional
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageToolCall
from openai.types.chat.chat_completion_message_tool_call import Function
from backend.app.config import settings
from backend.app.services.browser import BrowserManager

logger = logging.getLogger("browser_agent")

# Keep global references to open browsers to prevent garbage collection crashes
active_browsers = []

# Define JSON schemas for the tool calling interface
tools = [
    {
        "type": "function",
        "function": {
            "name": "navigate",
            "description": "Navigate to the specified URL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The URL to navigate to, e.g. 'https://google.com' or 'wikipedia.org'"
                    }
                },
                "required": ["url"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "click",
            "description": "Click on the element matching the CSS selector. Use this for clicking buttons, links, search icons, checkboxes, or any interactive element. DO NOT call 'button_click' or 'click_element', call 'click' instead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {
                        "type": "string",
                        "description": "The CSS selector of the element to click, e.g. 'button[type=\"submit\"]', '#login-btn', or 'a.nav-link'"
                    }
                },
                "required": ["selector"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "fill",
            "description": "Fill the input field matching the CSS selector with the specified value. DO NOT call 'input_text' or 'fill_input', call 'fill' instead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {
                        "type": "string",
                        "description": "The CSS selector of the input field, e.g. 'input#username' or 'input[type=\"password\"]'"
                    },
                    "value": {
                        "type": "string",
                        "description": "The text value to input into the field"
                    }
                },
                "required": ["selector", "value"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "press_key",
            "description": "Press a keyboard key on the element matching the CSS selector. Highly recommended to submit forms or search fields (e.g. key='Enter') after filling them.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {
                        "type": "string",
                        "description": "The CSS selector of the element to focus and press key on"
                    },
                    "key": {
                        "type": "string",
                        "description": "The name of the key to press, e.g. 'Enter', 'Tab', 'Escape'"
                    }
                },
                "required": ["selector", "key"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "take_screenshot",
            "description": "Take a screenshot of the current page layout and state.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Optional custom filename for the screenshot (must end in .png)"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_content",
            "description": "Extract the interactive elements and visible text of the current page. Call this to check what is on the screen if you are unsure of selectors or text.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "wait_for_selector",
            "description": "Wait for an element matching the CSS selector to appear and become visible.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {
                        "type": "string",
                        "description": "The CSS selector to wait for"
                    },
                    "timeout_ms": {
                        "type": "integer",
                        "description": "Maximum wait timeout in milliseconds (default 5000)"
                    }
                },
                "required": ["selector"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "hover",
            "description": "Hover mouse cursor over the element matching the CSS selector.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {
                        "type": "string",
                        "description": "The CSS selector of the element to hover over"
                    }
                },
                "required": ["selector"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "select_option",
            "description": "Select an option in a dropdown element (<select>).",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {
                        "type": "string",
                        "description": "The CSS selector of the select dropdown element"
                    },
                    "value": {
                        "type": "string",
                        "description": "The option value or text to select"
                    }
                },
                "required": ["selector", "value"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "complete_task",
            "description": "Call this tool to successfully complete the user's objective. Provide a detailed summary of what was accomplished.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {
                        "type": "string",
                        "description": "A comprehensive explanation of what was achieved, the result of the verification, and any final notes."
                    }
                },
                "required": ["summary"]
            }
        }
    }
]

class BrowserAgent:
    def __init__(
        self,
        prompt: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        headless: Optional[bool] = None
    ):
        self.prompt = prompt
        self.provider = (provider or settings.LLM_PROVIDER).lower()
        self.model = model or settings.LLM_MODEL
        self.headless = headless if headless is not None else settings.HEADLESS
        
        self.client = None
        self._setup_client()

    def _setup_client(self):
        if self.provider == "groq":
            api_key = settings.GROQ_API_KEY
            if not api_key:
                raise ValueError("GROQ_API_KEY environment variable is not set.")
            self.client = AsyncOpenAI(
                base_url="https://api.groq.com/openai/v1",
                api_key=api_key
            )
            # Validate model parameter for groq, fallback to Llama 3.1 8b instant
            if not self.model or "llama" not in self.model.lower():
                self.model = "llama-3.1-8b-instant"
        elif self.provider == "gemini":
            api_key = settings.GEMINI_API_KEY
            if not api_key:
                raise ValueError("GEMINI_API_KEY environment variable is not set.")
            self.client = AsyncOpenAI(
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                api_key=api_key
            )
            if not self.model or "gemini" not in self.model.lower():
                self.model = "gemini-2.5-flash"
        elif self.provider == "openai":
            api_key = settings.OPENAI_API_KEY
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is not set.")
            self.client = AsyncOpenAI(api_key=api_key)
            if not self.model or "gpt" not in self.model.lower():
                self.model = "gpt-4o-mini"
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")

    async def run_generator(self) -> AsyncGenerator[str, None]:
        import asyncio
        queue = asyncio.Queue()

        async def _run_agent():
            browser = BrowserManager(headless=self.headless)
            
            def make_log(level: str, msg: str) -> str:
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                log_item = {"timestamp": timestamp, "level": level, "message": msg}
                browser.logs.append(log_item)
                return json.dumps({"type": "log", "log": log_item}) + "\n"

            try:
                await queue.put(make_log("info", f"Initializing agent with provider: '{self.provider}' (Model: '{self.model}')"))
                await browser.start()
                await queue.put(make_log("info", "Browser initialized. Beginning tool-calling run-loop."))

                page_info = "The browser is currently on an empty page. You must first navigate to a web page."
                
                system_instruction = (
                    "You are a fast, precise web automation agent.\n"
                    f"Your objective is: \"{self.prompt}\"\n\n"
                    "CRITICAL SPEED RULES:\n"
                    "1. Do NOT call get_content repeatedly if you can guess common selectors. Guessing is much faster. Common elements:\n"
                    "   - Google: Search input is name='q' or textarea[name='q']. To search, fill the input and then call press_key with key='Enter' on that input. DO NOT try to click a search button.\n"
                    "   - Wikipedia: Search input is input#searchInput. Click button.pure-button-primary-progressive.\n"
                    "   - YouTube: Search input is input#search or input[name='search_query']. To search, fill the input and then call press_key with key='Enter' on that input. DO NOT try to click or wait for any search button (like #search-icon-legacy) as it is unreliable.\n"
                    "2. To click any element, call 'click'. To fill an input, call 'fill'. To go to a URL, call 'navigate'. To press a key (like Enter to submit a form), call 'press_key'.\n"
                    "3. Once you complete the actions (e.g. searched and clicked), immediately call 'complete_task'. A screenshot will be taken automatically.\n"
                    "4. CRITICAL RECOVERY RULE: If any tool call fails with a timeout or error, DO NOT repeat the exact same tool call with the exact same selector. Try a different selector, use a different action (e.g. press_key with Enter instead of clicking), or call get_content to check what elements are actually on the page."
                )

                messages = [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": f"Begin execution. Current page state: {page_info}"}
                ]

                max_steps = 6
                step = 0
                task_completed = False

                while step < max_steps and not task_completed:
                    step += 1
                    await queue.put(make_log("info", f"Step {step}/{max_steps}: Thinking..."))

                    # API request with automatic 429 rate limit retries
                    max_retries = 3
                    retry_delay = 3
                    response = None
                    for attempt in range(max_retries):
                        try:
                            response = await self.client.chat.completions.create(
                                model=self.model,
                                messages=messages,
                                tools=tools,
                                tool_choice="auto",
                                temperature=0.1
                            )
                            break
                        except Exception as e:
                            err_str = str(e)
                            is_rate_limit = "429" in err_str or "rate_limit" in err_str.lower() or "rate limit" in err_str.lower()
                            if is_rate_limit and attempt < max_retries - 1:
                                await queue.put(make_log("warning", f"Rate limit (429) hit. Retrying in {retry_delay} seconds..."))
                                await asyncio.sleep(retry_delay)
                            else:
                                await queue.put(make_log("error", f"LLM API request failed: {err_str}"))
                                await queue.put(json.dumps({"type": "error", "message": f"LLM API request failed: {err_str}"}) + "\n")
                                return

                    choice = response.choices[0]
                    message = choice.message
                    messages.append(message)

                    if message.content:
                        await queue.put(make_log("info", f"LLM Thought: {message.content}"))

                    # Fallback parser: if the model wrote tool calls as XML tags in content instead of native tool_calls
                    if not message.tool_calls and message.content:
                        import re
                        matches = re.findall(r"<([a-zA-Z0-9_]+)>(.*?)</\1>", message.content, re.DOTALL)
                        if matches:
                            mock_tool_calls = []
                            for idx, (tool_name, tool_args_str) in enumerate(matches):
                                tool_name = tool_name.strip()
                                tool_args_str = tool_args_str.strip()
                                if not tool_args_str:
                                    tool_args_str = "{}"
                                
                                # Verify tool_name is in our list of supported tools
                                valid_tools = {"navigate", "click", "fill", "take_screenshot", "get_content", "wait_for_selector", "hover", "select_option", "complete_task", "press_key"}
                                if tool_name in valid_tools:
                                    # Parse raw string parameters into JSON if not already formatted
                                    if not tool_args_str.startswith("{") and not tool_args_str.startswith("["):
                                        val = tool_args_str.strip('"\' ')
                                        if tool_name == "navigate":
                                            tool_args_str = json.dumps({"url": val})
                                        elif tool_name in ["click", "wait_for_selector", "hover"]:
                                            tool_args_str = json.dumps({"selector": val})
                                        elif tool_name == "press_key":
                                            tool_args_str = json.dumps({"selector": val, "key": "Enter"})
                                        elif tool_name == "complete_task":
                                            tool_args_str = json.dumps({"summary": val})
                                        elif tool_name == "take_screenshot":
                                            tool_args_str = json.dumps({"name": val} if val else {})
                                            
                                    mock_tool_calls.append(
                                        ChatCompletionMessageToolCall(
                                            id=f"call_mock_{step}_{idx}",
                                            type="function",
                                            function=Function(name=tool_name, arguments=tool_args_str)
                                        )
                                    )
                            if mock_tool_calls:
                                message.tool_calls = mock_tool_calls

                    if not message.tool_calls:
                        await queue.put(make_log("warning", "LLM returned response without calling a tool. Requesting tool execution."))
                        messages.append({
                            "role": "user",
                            "content": "Please invoke the appropriate tool (e.g. complete_task if complete, or navigate/click to continue)."
                        })
                        continue

                    tool_calls = message.tool_calls
                    tool_responses = []

                    for tool_call in tool_calls:
                        func_name = tool_call.function.name
                        func_args = json.loads(tool_call.function.arguments) or {}
                        call_id = tool_call.id
                        
                        await queue.put(make_log("info", f"Executing Tool: {func_name} with params: {json.dumps(func_args)}"))
                        
                        try:
                            result = ""
                            if func_name == "navigate":
                                result = await browser.navigate(func_args["url"])
                            elif func_name == "click":
                                result = await browser.click(func_args["selector"])
                            elif func_name == "fill":
                                result = await browser.fill(func_args["selector"], func_args["value"])
                            elif func_name == "press_key":
                                result = await browser.press_key(func_args["selector"], func_args["key"])
                            elif func_name == "take_screenshot":
                                custom_name = func_args.get("name")
                                filename = await browser.take_screenshot(custom_name)
                                result = f"Screenshot successfully taken and saved as {filename}"
                                await queue.put(json.dumps({"type": "screenshot", "url": filename}) + "\n")
                            elif func_name == "get_content":
                                result = await browser.get_content()
                            elif func_name == "wait_for_selector":
                                timeout = func_args.get("timeout_ms", 5000)
                                result = await browser.wait_for_selector(func_args["selector"], timeout)
                            elif func_name == "hover":
                                result = await browser.hover(func_args["selector"])
                            elif func_name == "select_option":
                                result = await browser.select_option(func_args["selector"], func_args["value"])
                            elif func_name == "complete_task":
                                summary = func_args["summary"]
                                # Auto-capture a final screenshot on completion
                                try:
                                    filename = await browser.take_screenshot(f"final_result_{uuid.uuid4().hex[:8]}.png")
                                    await queue.put(json.dumps({"type": "screenshot", "url": filename}) + "\n")
                                    await queue.put(make_log("success", f"Auto-captured final screenshot: {filename}"))
                                except Exception as ss_err:
                                    logger.error(f"Auto-screenshot failed: {ss_err}")
                                    await queue.put(make_log("warning", f"Failed to auto-capture final screenshot: {str(ss_err)}"))
                                
                                await queue.put(make_log("success", f"Task completion verified: {summary}"))
                                await queue.put(json.dumps({"type": "summary", "text": summary}) + "\n")
                                task_completed = True
                                result = "Task marked complete."
                            else:
                                result = f"Error: Tool name '{func_name}' is not recognized."
                                await queue.put(make_log("warning", result))

                            await queue.put(make_log("success", f"Tool execution result: {result[:300]}..."))
                            
                            tool_responses.append({
                                "role": "tool",
                                "tool_call_id": call_id,
                                "name": func_name,
                                "content": result
                            })

                        except Exception as tool_err:
                            error_msg = f"Tool execution error: {str(tool_err)}"
                            await queue.put(make_log("error", error_msg))
                            tool_responses.append({
                                "role": "tool",
                                "tool_call_id": call_id,
                                "name": func_name,
                                "content": f"Error: {error_msg}"
                            })

                    messages.extend(tool_responses)

                if not task_completed:
                    await queue.put(make_log("warning", "Max steps reached without explicit complete_task invocation."))
                    await queue.put(json.dumps({"type": "summary", "text": "Agent execution stopped because the max steps (6) threshold was hit."}) + "\n")

            except Exception as outer_err:
                import traceback
                err_trace = traceback.format_exc()
                logger.error(f"Agent crashed:\n{err_trace}")
                await queue.put(make_log("error", f"Fatal execution exception: {str(outer_err)}\n{err_trace}"))
                await queue.put(json.dumps({"type": "error", "message": f"{str(outer_err)}\n{err_trace}"}) + "\n")
            finally:
                # Browser is deliberately left open as requested by user
                # We store references globally to prevent Python's garbage collector from closing them and crashing
                global active_browsers
                active_browsers.append((browser.page, browser.context, browser.browser, browser.playwright))
                await queue.put(make_log("info", "Teardown complete. Session terminated (browser kept open)."))
                await queue.put(json.dumps({"type": "done"}) + "\n")
                await queue.put(None) # End of stream marker

        # Start the agent execution in a separate background task
        # This prevents anyio StreamingResponse threading from crashing playwright's greenlet context
        asyncio.create_task(_run_agent())

        while True:
            item = await queue.get()
            if item is None:
                break
            yield item
