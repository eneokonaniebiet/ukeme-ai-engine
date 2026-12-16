import logging
from providers.gemini import ask_gemini
from providers.deepseek import ask_deepseek

async def generate_reply(message, history=None, media_b64=None, media_mime=None):
    gemini_err = None
    try:
        res = await ask_gemini(message, history=history, media_b64=media_b64, media_mime=media_mime)
        if res and (res.get("text", "").strip() or res.get("files")):
            if not res.get("text", "").strip():
                res["text"] = "Done. Here is your file."
            return res
    except Exception as e:
        gemini_err = e
        logging.warning(f"Gemini primary failed, failing over to DeepSeek: {e}")

    # Auto-failover to DeepSeek for text/writing/coding/reasoning requests
    try:
        return await ask_deepseek(message, history=history)
    except Exception as ds_err:
        logging.error(f"Both providers failed. Gemini: {gemini_err} | DeepSeek: {ds_err}")
        return {
            "text": "Engine hit a temporary API snag on both providers — send that again in a few seconds.",
            "files": []
        }
