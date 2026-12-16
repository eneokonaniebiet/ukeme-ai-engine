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
        gemini_err = str(e)
        logging.warning(f"Gemini primary failed, failing over to DeepSeek: {gemini_err}")

    try:
        return await ask_deepseek(message, history=history)
    except Exception as ds_err:
        ds_err_str = str(ds_err)
        logging.error(f"Both providers failed. Gemini: {gemini_err} | DeepSeek: {ds_err_str}")
        return {
            "text": f"⚠️ Provider Error:\n• Gemini: {gemini_err[:250]}\n• DeepSeek: {ds_err_str[:250]}",
            "files": []
        }
