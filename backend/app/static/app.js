document.addEventListener("DOMContentLoaded", () => {
    // UI Elements
    const providerSelect = document.getElementById("provider-select");
    const modelSelect = document.getElementById("model-select");
    const headlessToggle = document.getElementById("headless-toggle");
    const promptInput = document.getElementById("prompt-input");
    const executeBtn = document.getElementById("execute-btn");
    const abortBtn = document.getElementById("abort-btn");
    const consoleLogs = document.getElementById("console-logs");
    const screenshotCount = document.getElementById("screenshot-count");
    const screenshotsGallery = document.getElementById("screenshots-gallery");
    const summarySection = document.getElementById("summary-section");
    const summaryOutput = document.getElementById("summary-output");
    const connectionStatus = document.getElementById("connection-status");
    const clearConsoleBtn = document.getElementById("clear-console");
    const closeSummaryBtn = document.getElementById("close-summary");
    
    // Tabs elements
    const tabBtns = document.querySelectorAll(".tab-btn");
    const tabContents = document.querySelectorAll(".tab-content");

    // Lightbox modal elements
    const lightboxModal = document.getElementById("lightbox-modal");
    const lightboxImg = document.getElementById("lightbox-img");
    const lightboxCaption = document.getElementById("lightbox-caption");
    const lightboxClose = document.querySelector(".lightbox-close");

    let activeController = null;
    let screenshots = [];

    // 1. Health Status check on load
    async function checkHealth() {
        try {
            const res = await fetch("/health");
            if (!res.ok) throw new Error("API unhealthy");
            const data = await res.json();
            
            // Render connection badge
            connectionStatus.className = "status-badge status-connected";
            connectionStatus.querySelector(".status-text").textContent = `Online: ${data.default_provider.toUpperCase()}`;
            connectionStatus.setAttribute("title", `Default model: ${data.default_model}`);

            // Pre-select active LLM provider if configured
            if (data.default_provider) {
                providerSelect.value = data.default_provider;
                updateModelDropdown(data.default_provider);
            }
        } catch (err) {
            console.error("Health check error:", err);
            connectionStatus.className = "status-badge status-disconnected";
            connectionStatus.querySelector(".status-text").textContent = "Backend Offline";
            addConsoleLine("error", "System Error: Unable to communicate with the FastAPI backend server.");
        }
    }

    // Dynamic model dropdown helper
    function updateModelDropdown(provider) {
        modelSelect.innerHTML = '<option value="">Use Default Model</option>';
        if (provider === "groq") {
            modelSelect.innerHTML += `
                <option value="llama-3.1-8b-instant">llama-3.1-8b-instant (Fast)</option>
                <option value="llama-3.3-70b-specdec">llama-3.3-70b-specdec (Smart)</option>
            `;
        } else if (provider === "gemini") {
            modelSelect.innerHTML += `
                <option value="gemini-2.5-flash" selected>gemini-2.5-flash (Fast)</option>
                <option value="gemini-2.5-pro">gemini-2.5-pro (Capable)</option>
            `;
        } else if (provider === "openai") {
            modelSelect.innerHTML += `
                <option value="gpt-4o-mini" selected>gpt-4o-mini (Fast)</option>
                <option value="gpt-4o">gpt-4o (Capable)</option>
            `;
        }
    }

    providerSelect.addEventListener("change", (e) => {
        updateModelDropdown(e.target.value);
    });

    // 2. Tabs Toggling
    tabBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            const targetTab = btn.getAttribute("data-tab");
            
            // Remove active states
            tabBtns.forEach(b => b.classList.remove("active"));
            tabContents.forEach(c => c.classList.remove("active"));
            
            // Set active target
            btn.classList.add("active");
            document.getElementById(`${targetTab}-tab`).classList.add("active");
        });
    });

    // 3. Setup quickstart chip listeners
    document.querySelectorAll(".chip").forEach(chip => {
        chip.addEventListener("click", () => {
            promptInput.value = chip.getAttribute("data-prompt");
            // Highlight text area slightly on click
            promptInput.focus();
        });
    });

    // 4. Console log appender
    function addConsoleLine(level, text) {
        const line = document.createElement("div");
        line.className = `log-line log-${level}`;
        
        const timeSpan = document.createElement("span");
        timeSpan.className = "log-time";
        timeSpan.textContent = new Date().toLocaleTimeString();

        const textSpan = document.createElement("span");
        textSpan.className = "log-text";
        textSpan.textContent = text;

        line.appendChild(timeSpan);
        line.appendChild(textSpan);
        consoleLogs.appendChild(line);

        // Auto Scroll to bottom
        consoleLogs.scrollTop = consoleLogs.scrollHeight;
    }

    clearConsoleBtn.addEventListener("click", () => {
        consoleLogs.innerHTML = "";
        addConsoleLine("info", "Logs cleared.");
    });

    // 5. Screenshots Manager
    function addScreenshot(filename) {
        screenshots.push(filename);
        screenshotCount.textContent = screenshots.length;

        // Remove placeholder empty gallery if visible
        const emptyElement = screenshotsGallery.querySelector(".empty-gallery");
        if (emptyElement) {
            screenshotsGallery.innerHTML = "";
        }

        const card = document.createElement("div");
        card.className = "screenshot-card";
        // Convert local storage filename to route
        const url = `/static/screenshots/${filename}`;

        card.innerHTML = `
            <div class="screenshot-img-wrapper">
                <img src="${url}" alt="Screenshot">
                <div class="screenshot-overlay">
                    <i class="fa-solid fa-magnifying-glass-plus"></i>
                </div>
            </div>
            <div class="screenshot-info">
                <span class="screenshot-name">${filename}</span>
            </div>
        `;

        card.addEventListener("click", () => {
            lightboxImg.src = url;
            lightboxCaption.textContent = filename;
            lightboxModal.classList.remove("hidden");
        });

        screenshotsGallery.appendChild(card);
    }

    // Lightbox close handler
    lightboxClose.addEventListener("click", () => lightboxModal.classList.add("hidden"));
    lightboxModal.addEventListener("click", (e) => {
        if (e.target === lightboxModal) lightboxModal.classList.add("hidden");
    });

    // 6. Execute Automation
    async function executeAutomation() {
        const prompt = promptInput.value.trim();
        if (!prompt) {
            alert("Please enter a prompt first!");
            return;
        }

        // Toggle UI states
        executeBtn.disabled = true;
        executeBtn.classList.add("loading");
        executeBtn.querySelector(".btn-text").textContent = "Executing...";
        abortBtn.disabled = false;
        summarySection.classList.add("hidden");
        summaryOutput.innerHTML = "";
        
        // Reset screenshots
        screenshots = [];
        screenshotCount.textContent = "0";
        screenshotsGallery.innerHTML = `
            <div class="empty-gallery">
                <i class="fa-regular fa-image empty-icon"></i>
                <p>No screenshots taken yet.</p>
                <span class="helper-text">Add 'take a screenshot' in your prompt.</span>
            </div>
        `;

        addConsoleLine("info", `Starting pipeline execution: "${prompt}"`);
        
        activeController = new AbortController();

        try {
            const response = await fetch("/execute", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    prompt: prompt,
                    provider: providerSelect.value,
                    model: modelSelect.value || null,
                    headless: headlessToggle.checked
                }),
                signal: activeController.signal
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || "Server request failed");
            }

            // Read NDJSON stream
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split("\n");
                
                // Keep the last un-finished line chunk in buffer
                buffer = lines.pop();

                for (const line of lines) {
                    if (!line.trim()) continue;
                    try {
                        const payload = JSON.parse(line);
                        handleStreamMessage(payload);
                    } catch (pe) {
                        console.error("Error parsing NDJSON chunk:", pe, line);
                    }
                }
            }

            // Flush remaining buffer
            if (buffer.trim()) {
                try {
                    const payload = JSON.parse(buffer);
                    handleStreamMessage(payload);
                } catch (pe) {
                    console.error("Error parsing final buffer chunk:", pe, buffer);
                }
            }

        } catch (err) {
            if (err.name === "AbortError") {
                addConsoleLine("warning", "Automation execution stopped by user.");
            } else {
                console.error("Execution error:", err);
                addConsoleLine("error", `Execution failed: ${err.message}`);
            }
        } finally {
            resetUIState();
        }
    }

    // Message handler for the streamed NDJSON events
    function handleStreamMessage(data) {
        if (data.type === "log") {
            const log = data.log;
            addConsoleLine(log.level, log.message);
        } else if (data.type === "screenshot") {
            addScreenshot(data.url);
        } else if (data.type === "summary") {
            showSummary(data.text);
        } else if (data.type === "error") {
            addConsoleLine("error", `Agent Exception: ${data.message}`);
        } else if (data.type === "done") {
            addConsoleLine("info", "Execution stream closed.");
        }
    }

    function showSummary(text) {
        summarySection.classList.remove("hidden");
        // Convert simple double newlines to paragraph structure or spacing
        summaryOutput.innerHTML = `<p>${text.replace(/\n\n/g, "</p><p>").replace(/\n/g, "<br>")}</p>`;
        // Scroll the page down to view the summary
        summarySection.scrollIntoView({ behavior: 'smooth' });
    }

    function resetUIState() {
        executeBtn.disabled = false;
        executeBtn.classList.remove("loading");
        executeBtn.querySelector(".btn-text").textContent = "Execute Automation";
        abortBtn.disabled = true;
        activeController = null;
    }

    // 7. Bind controls
    executeBtn.addEventListener("click", executeAutomation);
    abortBtn.addEventListener("click", () => {
        if (activeController) {
            activeController.abort();
        }
    });

    closeSummaryBtn.addEventListener("click", () => {
        summarySection.classList.add("hidden");
    });

    // Initialize Page
    checkHealth();
});
