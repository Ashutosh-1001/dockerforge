const BACKEND_URL = "http://localhost:8000";
const githubUrlInput = document.getElementById("github-url");
const generateBtn = document.getElementById("generate-btn");
const logOutput = document.getElementById("log-output");
const statusText = document.getElementById("status");
const attemptText = document.getElementById("attemptText");
const resultSection = document.getElementById("dockerfile-output");
const dockerfileCode = document.getElementById("dockerfileCode");
const copyBtn = document.getElementById("copyBtn");
let hasError = false;

function setStatus(label, color) {
  statusText.textContent = label;
  statusText.style.color = color;
}

function appendLog(message) {
  const line = document.createElement("div");
  line.textContent = message;
  logOutput.appendChild(line);
  logOutput.scrollTop = logOutput.scrollHeight;
}

function resetUI() {
  logOutput.textContent = "";
  attemptText.textContent = "";
  resultSection.classList.add("hidden");
  dockerfileCode.textContent = "";
  hasError = false;
}

async function checkPrereqs() {
  try {
    const response = await fetch(`${BACKEND_URL}/status`);
    if (!response.ok) {
      appendLog("Unable to verify prerequisites. Server error.");
      setStatus("Failed", "#ff4d6d");
      return false;
    }

    const data = await response.json();
    if (!data.anthropic_key) {
      appendLog("Missing Anthropic API key on the backend.");
      setStatus("Failed", "#ff4d6d");
      return false;
    }
    if (!data.docker) {
      appendLog("Docker is not available or not running on the backend.");
      setStatus("Failed", "#ff4d6d");
      return false;
    }
    return true;
  } catch (err) {
    appendLog(`Prerequisite check failed: ${err.message}`);
    setStatus("Failed", "#ff4d6d");
    return false;
  }
}

function extractAttempt(message) {
  const match = message.match(/attempt\s(\d+)\/(\d+)/i);
  if (match) {
    return `Retry attempt ${match[1]}/${match[2]}...`;
  }
  return "";
}

function processSseLine(line) {
  if (!line.startsWith("data: ")) {
    return;
  }
  const payload = JSON.parse(line.slice(6));

  if (payload.type === "log") {
    appendLog(payload.message);
  }

  if (payload.type === "dockerfile") {
    dockerfileCode.textContent = payload.message;
    resultSection.classList.remove("hidden");
    appendLog("Received generated Dockerfile.");
  }

  if (payload.type === "error") {
    hasError = true;
    setStatus("Failed", "#ff4d6d");
    appendLog(`Error: ${payload.message}`);
  }

  if (payload.type === "done") {
    if (!hasError) {
      setStatus("Success", "#3fb950");
      appendLog("DockerForge completed successfully.");
    } else {
      setStatus("Failed", "#ff4d6d");
      appendLog("DockerForge finished with errors.");
    }
  }

  const attempt = extractAttempt(payload.message);
  attemptText.textContent = attempt;
}

generateBtn.addEventListener("click", async () => {
  const githubUrl = githubUrlInput.value.trim();
  if (!githubUrl) {
    appendLog("Please enter a GitHub repository URL.");
    return;
  }

  resetUI();
  setStatus("Running", "#58a6ff");
  appendLog("Checking DockerForge prerequisites...");

  if (!(await checkPrereqs())) {
    appendLog("Cannot start agent because prerequisites are not satisfied.");
    return;
  }

  appendLog("Starting DockerForge agent...");

  try {
    const response = await fetch(`${BACKEND_URL}/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ github_url: githubUrl }),
    });

    if (!response.ok) {
      const errorText = await response.text();
      setStatus("Failed", "#ff4d6d");
      appendLog(`Backend returned an error: ${errorText}`);
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const line of lines) {
        if (line.trim()) {
          processSseLine(line.trim());
        }
      }
    }

    if (buffer.trim()) {
      processSseLine(buffer.trim());
    }
  } catch (err) {
    setStatus("Failed", "#ff4d6d");
    appendLog(`Streaming failed: ${err.message}`);
  }
});

copyBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(dockerfileCode.textContent);
    appendLog("Dockerfile copied to clipboard.");
  } catch {
    appendLog("Copy failed. Please copy manually.");
  }
});
