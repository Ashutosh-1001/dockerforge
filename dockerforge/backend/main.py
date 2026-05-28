import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.agent import run_agent

load_dotenv()

app = FastAPI(title="DockerForge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GeneratePayload(BaseModel):
    github_url: str


def _format_sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


def _build_event(event_type: str, message: str) -> dict:
    return {"type": event_type, "message": message}


def _docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    result = subprocess.run(
        ["docker", "version"], capture_output=True, text=True, timeout=10
    )
    return result.returncode == 0


def _anthropic_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/status")
async def status():
    return {
        "status": "ok",
        "docker": _docker_available(),
        "anthropic_key": _anthropic_available(),
    }


@app.get("/generate")
async def generate_get(github_url: str):
    return await generate(GeneratePayload(github_url=github_url))


@app.post("/generate")
async def generate(payload: GeneratePayload):
    queue: asyncio.Queue[dict] = asyncio.Queue()

    async def send_event(event: dict):
        await queue.put(event)

    async def event_generator():
        task = None
        try:
            if not payload.github_url:
                raise ValueError("github_url is required")
            if not _docker_available():
                raise RuntimeError(
                    "Docker is not available on the host. Ensure Docker is installed and the daemon is running."
                )

            task = asyncio.create_task(run_agent(payload.github_url, send_event))
            while True:
                event = await queue.get()
                yield _format_sse(event)
                if event.get("type") in {"done", "error"}:
                    break
        except Exception as exc:
            await send_event(_build_event("error", str(exc)))
            await send_event(_build_event("done", "Complete"))
        finally:
            if task:
                await task

    return StreamingResponse(
        event_generator(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


static_dir = Path(__file__).resolve().parent.parent / "static"
if not static_dir.exists():
    static_dir = Path(__file__).resolve().parent.parent / "frontend"

app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
