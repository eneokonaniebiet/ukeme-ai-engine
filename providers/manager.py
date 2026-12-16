from providers.gemini import ask_gemini

async def generate_reply(message, history=None, media_b64=None, media_mime=None):
    return await ask_gemini(message, history=history, media_b64=media_b64, media_mime=media_mime)
