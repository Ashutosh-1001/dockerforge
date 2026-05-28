# DockerForge

DockerForge is an AI-powered Dockerfile generator agent. Paste a GitHub repository URL, and DockerForge will inspect the repo, ask Claude to create a Dockerfile, build the image, retry fixes if needed, and stream live progress back to the browser.

## Architecture

User → Frontend → FastAPI Backend → Agent Loop → Claude API (Anthropic) → Docker Daemon → Response

- `frontend/` provides a lightweight UI with live SSE logs.
- `backend/` contains the FastAPI service, agent workflow, Docker tooling, and Claude integration.
- `Dockerfile` packages the service with the Docker CLI installed.
- `docker-compose.yml` runs DockerForge with access to the host Docker socket.

## Setup

### Prerequisites

- Docker installed and running
- `ANTHROPIC_API_KEY` environment variable set

### Option A: Run with Docker Compose (recommended)

```bash
cd dockerforge
docker-compose up --build
```

### Option B: Run locally

```bash
cd dockerforge
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

## Usage

1. Open `http://localhost:8000` in your browser.
2. Paste a GitHub repository URL.
3. Click **Generate Dockerfile**.
4. Watch live logs and view the final Dockerfile when complete.

## LLM Choice

DockerForge uses Claude via the Anthropic Python SDK. Claude is selected for strong code comprehension, structured output reliability, and broad stack coverage.

## Known limitations

- Private repositories are not supported.
- Some repositories require runtime environment variables that cannot be auto-detected.
- Build timeout is limited to 120 seconds, but long builds may still be slow.
- Port detection is heuristic-based and assumes port `8080`.
- The agent retries up to 3 attempts for Docker build failures.
