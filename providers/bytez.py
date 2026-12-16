import os
import httpx
from core.persona import UKEME_PERSONA

async def ask_bytez(message, history=None):
    key = os.getenv("BYTEZ_API_KEY", "").strip()
    if not key:
        raise RuntimeError("BYTEZ_API_KEY is missing.")

    model = os.getenv("BYTEZ_MODEL", "Qwen/Qwen2.5-7B-Instruct").strip()
    url = f"https://bytez.com{model}"

    messages = [{"role": "system", "content": UKEME_PERSONA}]
    if history:
        for item in history:
            role = "assistant" if item.get("role") == "model" else item.get("role", "user")
            messages.append({"role": role, "content": item.get("content", "")})
    messages.append({"role": "user", "content": message})

    headers = {
        "Authorization": key,
        "Content-Type": "application/json"
    }
    payload = {"messages": messages}

    async with httpx.AsyncClient(timeout=90) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

        output = data.get("output")
        if isinstance(output, dict):
            text = output.get("content") or output.get("text") or str(output)
        elif isinstance(output, list) and output:
            first = output[0]
            text = first.get("content") if isinstance(first, dict) else str(first)
        else:
            text = str(output or "")

        if not text.strip():
            raise RuntimeError("Bytez returned an empty response.")

        return {"text": text.strip(), "files": []}
