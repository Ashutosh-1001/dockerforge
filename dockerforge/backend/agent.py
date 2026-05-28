import asyncio
import json
import os
import shutil
import subprocess
import time
import tempfile
from pathlib import Path

from backend.llm import fix_dockerfile, generate_dockerfile
from backend.tools import clone_repo, read_key_files, run_docker_build, run_docker_container, scan_file_tree

MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 2


def _timestamp() -> str:
    return time.strftime("%H:%M:%S")


def _build_event(event_type: str, message: str) -> dict:
    return {"type": event_type, "message": f"[{_timestamp()}] {message}"}


async def run_agent(github_url: str, send_event):
    temp_dir = tempfile.mkdtemp(prefix="dockerforge_")
    cloned_path = None
    try:
        await send_event(_build_event("log", f"Cloning repository {github_url}..."))
        cloned_path = await asyncio.to_thread(clone_repo, github_url, temp_dir)
        await send_event(_build_event("log", f"Repository cloned to {cloned_path}"))

        await send_event(_build_event("log", "Scanning repository tree..."))
        file_tree = await asyncio.to_thread(scan_file_tree, cloned_path, 3)
        await send_event(_build_event("log", "Reading key repository files..."))
        key_files = await asyncio.to_thread(read_key_files, cloned_path)

        await send_event(_build_event("log", "Generating Dockerfile with Claude..."))
        dockerfile_content = await asyncio.to_thread(generate_dockerfile, file_tree, key_files)
        dockerfile_path = Path(cloned_path) / "Dockerfile"
        dockerfile_path.write_text(dockerfile_content, encoding="utf-8")
        await send_event(_build_event("log", "Dockerfile written to repository."))

        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            await send_event(_build_event("log", f"Building Docker image (attempt {attempt}/{MAX_RETRIES})..."))
            return_code, build_output = await asyncio.to_thread(run_docker_build, cloned_path)
            await send_event(_build_event("log", build_output.strip() or "Docker build completed with no output."))
            if return_code == 0:
                await send_event(_build_event("log", "Docker build succeeded."))
                break

            last_error = build_output.strip()
            if attempt < MAX_RETRIES:
                await send_event(_build_event("log", f"Build failed, retrying in {RETRY_DELAY_SECONDS}s..."))
                await send_event(_build_event("log", f"Fixing Dockerfile based on build output..."))
                dockerfile_content = await asyncio.to_thread(fix_dockerfile, dockerfile_content, last_error)
                dockerfile_path.write_text(dockerfile_content, encoding="utf-8")
                await asyncio.sleep(RETRY_DELAY_SECONDS)
            else:
                await send_event({"type": "error", "message": "Docker build failed after maximum retries."})
                await send_event({"type": "done", "message": "Complete"})
                return

        await send_event(_build_event("log", "Running Docker container from built image..."))
        return_code, run_output = await asyncio.to_thread(run_docker_container, "dockerforge-test")
        await send_event(_build_event("log", run_output.strip() or "Docker run completed with no output."))
        if return_code != 0:
            await send_event({"type": "error", "message": "Failed to start Docker container."})
            await send_event({"type": "done", "message": "Complete"})
            return

        await send_event(_build_event("log", "Waiting for container to start..."))
        await asyncio.sleep(3)
        ps_result = await asyncio.to_thread(
            lambda: subprocess.run(
                ["docker", "ps", "--filter", "ancestor=dockerforge-test", "--format", "{{.ID}}"],
                capture_output=True,
                text=True,
                timeout=30,
            )
        )
        if ps_result.returncode != 0 or not ps_result.stdout.strip():
            await send_event(_build_event("error", "Docker container is not running after startup."))
            await send_event({"type": "done", "message": "Complete"})
            return

        await send_event(_build_event("log", "Docker container is running successfully."))
        await send_event({"type": "dockerfile", "message": dockerfile_content})
        await send_event({"type": "done", "message": "Complete"})
    except Exception as exc:
        await send_event({"type": "error", "message": f"Agent error: {exc}"})
        await send_event({"type": "done", "message": "Complete"})
    finally:
        if cloned_path and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
