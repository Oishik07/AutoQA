from playwright.async_api import async_playwright, Browser, BrowserContext, Page
import os
import uuid
import logging
import datetime
from typing import Dict, Any, Optional, List
from backend.app.config import settings

logger = logging.getLogger("browser_manager")

class BrowserManager:
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.logs: List[Dict[str, Any]] = []

    def _log(self, level: str, message: str):
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = {
            "timestamp": timestamp,
            "level": level,  # info, success, warning, error
            "message": message
        }
        self.logs.append(log_entry)
        logger.info(f"[{level.upper()}] {message}")

    async def start(self):
        self._log("info", "Starting Playwright browser...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=["--disable-web-security", "--no-sandbox"]
        )
        self.context = await self.browser.new_context(
            viewport={"width": 1280, "height": 720},
            device_scale_factor=1,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        await self.context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        self.context.set_default_timeout(15000)  # 15 seconds default timeout
        self.page = await self.context.new_page()
        self._log("info", f"Browser started successfully (headless={self.headless}).")

    async def close(self):
        self._log("info", "Closing Playwright browser...")
        try:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
        except Exception as e:
            logger.error(f"Error during browser teardown: {e}")
        self._log("info", "Browser closed.")

    async def handle_cookie_banners(self):
        self._log("info", "Checking for cookie banners or consent dialogs...")
        try:
            # Common consent buttons (including YouTube, Google, general consent popups)
            consent_selectors = [
                # YouTube specific
                "button[aria-label='Accept the use of cookies and other data for the purposes described']",
                "ytd-consent-bump-v2-renderer button",
                # Google/YouTube general
                "button:has-text('Accept all')",
                "button:has-text('I agree')",
                "button:has-text('Agree')",
                "button:has-text('Consent')",
                # More generic english options
                "button:has-text('Accept')",
                "button:has-text('Allow all')",
                "button:has-text('Allow All')",
                "button:has-text('Accept All')",
                "button:has-text('I Agree')",
                # Attribute matchers
                "button[aria-label*='Accept']",
                "button[aria-label*='Agree']",
                "button[aria-label*='cookie']",
                "button[aria-label*='Cookie']",
                # Multilingual variants
                "button:has-text('Tout accepter')",
                "button:has-text('Alle akzeptieren')",
                "button:has-text('Aceptar todo')",
                # If selectors need direct tag names
                "ytd-button-renderer.style-primary button",
                "#accept-choices"
            ]
            for selector in consent_selectors:
                try:
                    # check if visible
                    el = await self.page.wait_for_selector(selector, state="visible", timeout=1500)
                    if el:
                        self._log("info", f"Detected consent element '{selector}'. Clicking to dismiss...")
                        await el.click()
                        await self.page.wait_for_timeout(1000)
                        self._log("success", "Consent dialog dismissed.")
                        break
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"Error while checking/dismissing cookie banners: {e}")

    async def navigate(self, url: str) -> str:
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url
        self._log("info", f"Navigating to {url}")
        try:
            response = await self.page.goto(url, wait_until="load")
            status = response.status if response else "unknown"
            self._log("success", f"Successfully loaded {url} (Status: {status})")
            
            # Dismiss any consent dialogue
            await self.handle_cookie_banners()
            
            # Wait 2 seconds for JS execution/page stabilization to prevent input clearing
            await self.page.wait_for_timeout(2000)
            
            return f"Navigated to {url} (Status: {status})"
        except Exception as e:
            self._log("error", f"Failed to navigate to {url}: {str(e)}")
            raise e

    async def click(self, selector: str) -> str:
        self._log("info", f"Clicking element: '{selector}'")
        try:
            await self.page.wait_for_selector(selector, state="visible", timeout=8000)
            await self.page.click(selector)
            self._log("success", f"Clicked element: '{selector}'")
            return f"Successfully clicked '{selector}'"
        except Exception as e:
            self._log("error", f"Failed to click '{selector}': {str(e)}")
            raise e

    async def fill(self, selector: str, value: str) -> str:
        is_sensitive = "password" in selector.lower() or "pass" in selector.lower()
        logged_value = "********" if is_sensitive else f"'{value}'"
        self._log("info", f"Filling element '{selector}' with {logged_value}")
        try:
            await self.page.wait_for_selector(selector, state="visible", timeout=8000)
            await self.page.fill(selector, value)
            self._log("success", f"Filled element '{selector}'")
            return f"Successfully filled '{selector}'"
        except Exception as e:
            self._log("error", f"Failed to fill '{selector}': {str(e)}")
            raise e

    async def press_key(self, selector: str, key: str) -> str:
        self._log("info", f"Pressing key '{key}' on element '{selector}'")
        try:
            await self.page.wait_for_selector(selector, state="visible", timeout=8000)
            await self.page.press(selector, key)
            self._log("success", f"Pressed key '{key}' on '{selector}'")
            return f"Successfully pressed '{key}' on '{selector}'"
        except Exception as e:
            self._log("error", f"Failed to press '{key}' on '{selector}': {str(e)}")
            raise e

    async def take_screenshot(self, name: Optional[str] = None) -> str:
        if not name:
            name = f"screenshot_{uuid.uuid4().hex[:8]}.png"
        if not name.endswith(".png"):
            name += ".png"
        
        filepath = os.path.join(settings.SCREENSHOT_DIR, name)
        self._log("info", f"Taking screenshot, saving to {filepath}")
        try:
            await self.page.screenshot(path=filepath, full_page=False)
            self._log("success", f"Screenshot saved: {name}")
            return name
        except Exception as e:
            self._log("error", f"Failed to take screenshot: {str(e)}")
            raise e

    async def get_content(self) -> str:
        self._log("info", "Extracting visible elements and page content...")
        try:
            content = await self.page.evaluate(r"""() => {
                // Find all interactive or semantic elements
                const elements = document.querySelectorAll('button, input, a, textarea, select, h1, h2, h3, [role="button"]');
                const list = [];
                elements.forEach((el) => {
                    const tagName = el.tagName.toLowerCase();
                    const id = el.id ? `#${el.id}` : '';
                    
                    // Simple class builder to keep prompt size reasonable
                    let classes = '';
                    if (el.className && typeof el.className === 'string') {
                        classes = '.' + el.className.trim().replace(/\s+/g, '.').substring(0, 50);
                    }
                    
                    const text = el.innerText || el.textContent || '';
                    const value = el.value || '';
                    const type = el.type || '';
                    const placeholder = el.placeholder || '';
                    
                    let desc = `${tagName}${id}${classes}`;
                    if (tagName === 'input') {
                        desc += ` [type="${type}", placeholder="${placeholder}", value="${value}"]`;
                    } else if (tagName === 'a' || tagName === 'button' || el.getAttribute('role') === 'button') {
                        desc += ` [text="${text.trim().substring(0, 50)}"]`;
                    } else if (tagName === 'select') {
                        desc += ` [select options]`;
                    } else {
                        desc += ` [text="${text.trim().substring(0, 100)}"]`;
                    }
                    list.push(desc);
                });
                
                // Get general text preview
                const bodyText = document.body.innerText.substring(0, 1500);
                return {
                    elements: list.slice(0, 60), // Limit list to avoid context bloating
                    url: window.location.href,
                    title: document.title,
                    text_preview: bodyText
                };
            }""")
            
            summary = f"Current URL: {content['url']}\nPage Title: {content['title']}\n"
            summary += "\nInteractive elements on page:\n"
            for el in content['elements']:
                summary += f"- {el}\n"
            summary += f"\nVisible page text preview:\n{content['text_preview']}"
            return summary
        except Exception as e:
            self._log("error", f"Failed to get page content: {str(e)}")
            raise e

    async def wait_for_selector(self, selector: str, timeout_ms: int = 5000) -> str:
        self._log("info", f"Waiting for selector: '{selector}' (timeout: {timeout_ms}ms)")
        try:
            await self.page.wait_for_selector(selector, state="visible", timeout=timeout_ms)
            self._log("success", f"Selector '{selector}' is visible")
            return f"Selector '{selector}' is visible"
        except Exception as e:
            self._log("error", f"Timed out waiting for selector '{selector}': {str(e)}")
            raise e

    async def hover(self, selector: str) -> str:
        self._log("info", f"Hovering over element: '{selector}'")
        try:
            await self.page.wait_for_selector(selector, state="visible", timeout=8000)
            await self.page.hover(selector)
            self._log("success", f"Hovered over '{selector}'")
            return f"Successfully hovered over '{selector}'"
        except Exception as e:
            self._log("error", f"Failed to hover over '{selector}': {str(e)}")
            raise e

    async def select_option(self, selector: str, value: str) -> str:
        self._log("info", f"Selecting option '{value}' in element '{selector}'")
        try:
            await self.page.wait_for_selector(selector, state="visible", timeout=8000)
            await self.page.select_option(selector, value)
            self._log("success", f"Selected option '{value}' in '{selector}'")
            return f"Successfully selected option '{value}' in '{selector}'"
        except Exception as e:
            self._log("error", f"Failed to select option '{value}' in '{selector}': {str(e)}")
            raise e
