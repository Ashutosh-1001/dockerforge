import os
import subprocess
import random
from pathlib import Path

IGNORE_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "dist", "build", ".next", "target"}
KEY_FILES = [
    "package.json",
    "requirements.txt",
    "go.mod",
    "pom.xml",
    "Pipfile",
    "README.md",
    "main.py",
    "index.js",
    "app.py",
    "server.js",
]


def clone_repo(url: str, dest: str) -> str:
    result = subprocess.run(
        ["git", "clone", url, dest],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Git clone failed: {result.stderr.strip() or result.stdout.strip()}"
        )
    return dest


def scan_file_tree(path: str, max_depth: int = 3) -> str:
    root = Path(path)
    lines = []
    for current_dir, dirs, files in os.walk(root):
        rel_path = Path(current_dir).relative_to(root)
        depth = len(rel_path.parts)
        if depth > max_depth:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        indent = "  " * depth
        node = rel_path.name if rel_path.parts else "."
        lines.append(f"{indent}{node}/")
        for file_name in sorted(files):
            if file_name.startswith(".") and file_name not in KEY_FILES:
                continue
            lines.append(f"{indent}  {file_name}")
    return "\n".join(lines)


def _truncate_content(content: str, limit: int = 3000) -> str:
    if len(content) <= limit:
        return content
    return content[:limit].rstrip() + "\n... [truncated]"


def read_key_files(path: str) -> dict:
    root = Path(path)
    contents = {}
    for key in KEY_FILES:
        target = root / key
        if target.is_file():
            try:
                text = target.read_text(encoding="utf-8", errors="replace")
                contents[key] = _truncate_content(text)
            except Exception as exc:
                contents[key] = f"[unable to read file: {exc}]"
    return contents


def run_docker_build(path: str) -> tuple[int, str]:
    result = subprocess.run(
        ["docker", "build", "-t", "dockerforge-test", "."],
        cwd=path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = (result.stdout or "") + (result.stderr or "")
    return result.returncode, output


def run_docker_container(image: str) -> tuple:
    # Use a random port to avoid conflicts
    host_port = random.randint(8081, 9000)
    try:
        result = subprocess.run(
            ["docker", "run", "--rm", "-d", 
             "-p", f"{host_port}:8080", image],
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = (result.stdout + result.stderr).strip()
        return result.returncode, output
    except subprocess.TimeoutExpired:
        return 1, "Docker run timed out"
    except Exception as e:
        return 1, str(e)