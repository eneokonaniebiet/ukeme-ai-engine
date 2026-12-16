import httpx
from config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
)
from core.persona import UKEME_PERSONA

async def ask_deepseek(message, history=None):
    if not DEEPSEEK_API_KEY:
        raise RuntimeError("DeepSeek API key is missing.")

    messages = [{"role": "system", "content": UKEME_PERSONA}]

    if history:
        for item in history:
            role = "assistant" if item.get("role") == "model" else item.get("role", "user")
            messages.append({"role": role, "content": item.get("content", "")})

    messages.append({"role": "user", "content": message})

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": DEEPSEEK_MODEL or "deepseek-chat",
        "messages": messages,
        "temperature": 0.85,
        "max_tokens": 4000,
    }

    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

    text = data["choices"][0]["message"].get("content", "").strip()
    if not text:
        raise RuntimeError("DeepSeek returned an empty response.")
    return {"text": text, "files": []}
