import os
import logging
from providers.openrouter import ask_openrouter
from providers.gemini import ask_gemini
from providers.deepseek import ask_deepseek
from providers.bytez import ask_bytez

async def generate_reply(message, history=None, media_b64=None, media_mime=None):
    errors = []
    use_gemini_first = bool(media_b64 and os.getenv("GEMINI_API_KEY", "").strip())
    order = ["gemini", "openrouter", "deepseek", "bytez"] if use_gemini_first else ["openrouter", "gemini", "deepseek", "bytez"]

    for provider in order:
        if provider == "openrouter" and os.getenv("OPENROUTER_API_KEY", "").strip():
            try:
                res = await ask_openrouter(message, history=history)
                if res and (res.get("text", "").strip() or res.get("files")):
                    if not res.get("text", "").strip():
                        res["text"] = "Done. Here is your file."
                    return res
            except Exception as e:
                errors.append(f"OpenRouter: {str(e)[:200]}")
                logging.warning(f"OpenRouter failed: {e}")

        elif provider == "gemini" and os.getenv("GEMINI_API_KEY", "").strip():
            try:
                res = await ask_gemini(message, history=history, media_b64=media_b64, media_mime=media_mime)
                if res and (res.get("text", "").strip() or res.get("files")):
                    if not res.get("text", "").strip():
                        res["text"] = "Done. Here is your file."
                    return res
            except Exception as e:
                errors.append(f"Gemini: {str(e)[:200]}")
                logging.warning(f"Gemini failed: {e}")

        elif provider == "deepseek" and os.getenv("DEEPSEEK_API_KEY", "").strip():
            try:
                res = await ask_deepseek(message, history=history)
                if res and (res.get("text", "").strip() or res.get("files")):
                    if not res.get("text", "").strip():
                        res["text"] = "Done. Here is your file."
                    return res
            except Exception as e:
                errors.append(f"DeepSeek: {str(e)[:200]}")
                logging.warning(f"DeepSeek failed: {e}")

        elif provider == "bytez" and os.getenv("BYTEZ_API_KEY", "").strip():
            try:
                res = await ask_bytez(message, history=history)
                if res and (res.get("text", "").strip() or res.get("files")):
                    if not res.get("text", "").strip():
                        res["text"] = "Done. Here is your file."
                    return res
            except Exception as e:
                errors.append(f"Bytez: {str(e)[:200]}")
                logging.warning(f"Bytez failed: {e}")

    return {
        "text": "⚠️ Provider Error:\n" + ("\n".join(f"• {err}" for err in errors) or "• No API keys configured."),
        "files": []
    }
