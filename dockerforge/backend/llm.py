import os
import anthropic
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

def generate_dockerfile(file_tree: str, key_files: dict) -> str:
    key_files_text = ""
    for filename, content in key_files.items():
        key_files_text += f"\n--- {filename} ---\n{content}\n"

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=2048,
        system="You are an expert DevOps engineer. Analyze the provided repository structure and generate a production-ready Dockerfile. Return ONLY the raw Dockerfile content, nothing else. No markdown, no explanation, no code fences.",
        messages=[
            {
                "role": "user",
                "content": f"""Analyze this repository and generate a Dockerfile.

File tree:
{file_tree}

Key files:
{key_files_text}

Return ONLY the Dockerfile content, nothing else."""
            }
        ]
    )
    return message.content[0].text.strip()


def fix_dockerfile(dockerfile: str, error: str) -> str:
    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=2048,
        system="You are an expert DevOps engineer. Fix the provided Dockerfile based on the build error. Return ONLY the corrected Dockerfile content, nothing else. No markdown, no explanation, no code fences.",
        messages=[
            {
                "role": "user",
                "content": f"""Fix this Dockerfile that failed to build.

Current Dockerfile:
{dockerfile}

Build error:
{error}

Return ONLY the fixed Dockerfile content, nothing else."""
            }
        ]
    )
    return message.content[0].text.strip()