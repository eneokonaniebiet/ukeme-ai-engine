from core.capabilities import CAPABILITIES_TEXT
import httpx
from config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
)

async def ask_deepseek(message, history=None):
    messages = [
        {
            "role": "system",
            "content": (
                "You are UKEME AI, a helpful, intelligent "
                "and friendly AI assistant. Give clear answers."
            ),
        }
    ]

    if history:
        messages.extend(history)

    messages.append({
        "role": "user",
        "content": message,
    })

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 2000,
    }

    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
        )

        response.raise_for_status()
        data = response.json()

    return data["choices"][0]["message"]["content"]


# Append 16-step workflow & boundaries to system prompt if defined
if 'SYSTEM_PROMPT' in globals() and isinstance(SYSTEM_PROMPT, str):
    SYSTEM_PROMPT = SYSTEM_PROMPT + '\n\n' + CAPABILITIES_TEXT
