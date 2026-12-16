import os
import asyncio
import httpx
from dotenv import load_dotenv
from core.persona import UKEME_PERSONA
from tools.assistant_tools import (
    TOOL_DECLARATIONS,
    download_media, process_media, edit_image, create_qr_code,
    create_document, generate_voice, web_search, scrape_webpage,
    inspect_apk, compile_binary, verify_file, apk_toolkit,
    workspace_shell, deliver_file, repack_apk,
)

load_dotenv()

GEMINI_BASE = "https://googleapis.com" + "/v1beta"
STATIC_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-2.5-flash"]

async def get_available_models(client, headers):
    try:
        r = await client.get(f"{GEMINI_BASE}/models", headers=headers, timeout=15)
        if r.status_code == 200:
            found = []
            for m in r.json().get("models", []):
                name = m.get("name", "").replace("models/", "")
                methods = m.get("supportedGenerationMethods", [])
                if "generateContent" in methods and "flash" in name and "tts" not in name and "image" not in name:
                    found.append(name)
            if found:
                found.sort(reverse=True)
                return found[:4]
    except Exception:
        pass
    return STATIC_MODELS

async def post_with_fallback(client, headers, payload):
    models = await get_available_models(client, headers)
    last_err = None
    for model in models:
        url = f"{GEMINI_BASE}/models/{model}:generateContent"
        for _ in range(2):
            try:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code == 404:
                    last_err = RuntimeError(f"{model}: 404")
                    break
                if resp.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(1.5)
                    continue
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                last_err = e
                await asyncio.sleep(1)
    raise last_err or RuntimeError("All Gemini models failed.")

async def ask_gemini(message, history=None, media_b64=None, media_mime=None):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is missing.")

    contents = []
    if history:
        for item in history:
            contents.append({"role": item["role"], "parts": [{"text": item["content"]}]})

    user_parts = []
    if media_b64 and media_mime:
        user_parts.append({"inline_data": {"mime_type": media_mime, "data": media_b64}})
    user_parts.append({"text": message})
    contents.append({"role": "user", "parts": user_parts})

    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    generated_files = []

    async with httpx.AsyncClient(timeout=120) as client:
        for _ in range(15):
            payload = {
                "system_instruction": {"parts": [{"text": UKEME_PERSONA}]},
                "contents": contents,
                "tools": TOOL_DECLARATIONS,
                "generationConfig": {"maxOutputTokens": 4000},
            }
            data = await post_with_fallback(client, headers, payload)
            candidates = data.get("candidates", [])
            if not candidates or "content" not in candidates[0]:
                raise RuntimeError(f"Gemini returned no content: {data}")

            candidate = candidates[0]["content"]
            parts = candidate.get("parts", [])
            contents.append(candidate)

            function_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not function_calls:
                text_out = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
                return {"text": text_out or "Done.", "files": generated_files}

            tool_responses = []
            for fc in function_calls:
                name = fc["name"]
                args = fc.get("args", {})
                try:
                    if name == "download_media": res = download_media(**args)
                    elif name == "process_media": res = process_media(**args)
                    elif name == "edit_image": res = edit_image(**args)
                    elif name == "create_qr_code": res = create_qr_code(**args)
                    elif name == "create_document": res = create_document(**args)
                    elif name == "generate_voice": res = await generate_voice(**args)
                    elif name == "web_search": res = web_search(**args)
                    elif name == "scrape_webpage": res = scrape_webpage(**args)
                    elif name == "inspect_apk": res = inspect_apk(**args)
                    elif name == "compile_binary": res = compile_binary(**args)
                    elif name == "verify_file": res = verify_file(**args)
                    elif name == "apk_toolkit": res = apk_toolkit(**args)
                    elif name == "workspace_shell": res = workspace_shell(**args)
                    elif name == "deliver_file": res = deliver_file(**args)
                    elif name == "repack_apk": res = repack_apk(**args)
                    else: res = {"error": f"Unknown tool {name}"}

                    if isinstance(res, dict) and "file_path" in res:
                        generated_files.append(res)
                except Exception as e:
                    res = {"status": "error", "message": str(e)}

                tool_responses.append({"functionResponse": {"name": name, "response": res}})

            contents.append({"role": "user", "parts": tool_responses})

    return {"text": "Task completed.", "files": generated_files}
