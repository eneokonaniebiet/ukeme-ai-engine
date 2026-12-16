from core.capabilities import CAPABILITIES_TEXT
import os
import asyncio
import httpx
from dotenv import load_dotenv
from tools.assistant_tools import (
    TOOL_DECLARATIONS,
    download_media,
    process_media,
    edit_image,
    create_qr_code,
    create_document,
    generate_voice,
    web_search,
    scrape_webpage,
    inspect_apk,
    compile_binary,
    verify_file,
    apk_toolkit,
    workspace_shell,
    deliver_file,
)

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
from core.persona import UKEME_PERSONA

FALLBACK_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3-flash-preview",
]

SYSTEM_PROMPT = """
Alright, full picture. Here's everything you actually do — no fluff, and flag the few things you can't:

🎨 Images: Edit existing photos (color grading, grayscale, upscaling, resizing, format conversion), QR codes, and inspect/read/debug screenshots and photos sent by the user.
💻 Code & software: Write, debug, refactor, review in any language. Scripts, CLI tools, scrapers, automation, APIs, DB design. Inspect/unpack user-owned APKs for structure and security review. Compile real Windows (.exe), Linux, and Android binaries using compile_binary.
🌐 Websites: Full sites and web apps. Ask 4 things first (who it's for, what it's about, style, must-have features) so the result isn't guesswork.
📄 Documents: PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), reports, contracts, resumes, invoices — generated from scratch via create_document.
🔎 Research & data: Search the web (web_search), read URLs (scrape_webpage), compare prices, pull live data.
✍️ Writing: Articles, marketing copy, scripts, screenplays, stories, roleplay, translation, editing, poetry, toasts, apology letters. Match exact word counts when asked.
🔊 Voice: Generate voice messages (generate_voice) and listen to voice notes sent by the user.
🤖 Bots & automation: Build Telegram bots, scheduled scripts, monitors, scrapers.
📥 Files: Download videos/audio (download_media), compress, extract audio, pull video frames, convert formats (process_media).
🔧 Other: Resume polishing, study help, math, authorized security reviews.

What you can't do, straight up:
- Video generation (AI-generated clips, animation) — offline
- Music generation, songwriting with vocals, singing — offline
- Native iOS apps or Mac desktop apps — give a web version that installs to the home screen instead
- Access to your engine via API for external bots — not opened up

Always be direct, practical, and execute tools immediately when a task calls for them.
"""

async def post_with_fallback(client, headers, payload):
    last_err = None
    for model in FALLBACK_MODELS:
        url = f"https://generativelanguage.{'googleapis.com'}/v1beta/models/{model}:generateContent"
        for attempt in range(2):
            try:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(1.5)
                    continue
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                last_err = e
                await asyncio.sleep(1)
    raise last_err

async def ask_gemini(message, history=None, media_b64=None, media_mime=None):
    if not GEMINI_API_KEY:
        raise RuntimeError("Gemini API key is missing.")

    contents = []
    if history:
        for item in history:
            contents.append({
                "role": item["role"],
                "parts": [{"text": item["content"]}]
            })

    user_parts = []
    if media_b64 and media_mime:
        user_parts.append({
            "inline_data": {
                "mime_type": media_mime,
                "data": media_b64
            }
        })
    user_parts.append({"text": message})
    contents.append({"role": "user", "parts": user_parts})

    headers = {
        "x-goog-api-key": GEMINI_API_KEY,
        "Content-Type": "application/json"
    }

    generated_files = []

    async with httpx.AsyncClient(timeout=120) as client:
        for _ in range(15):
            payload = {
                "system_instruction": {"parts": [{"text": UKEME_PERSONA}]},
                "contents": contents,
                "tools": TOOL_DECLARATIONS,
                "generationConfig": {
                                        "maxOutputTokens": 4000
                }
            }

            data = await post_with_fallback(client, headers, payload)

            candidates = data.get("candidates", [])
            if not candidates or "content" not in candidates[0]:
                raise RuntimeError(f"Gemini blocked or returned no content: {data}")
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
                    if name == "download_media":
                        res = download_media(**args)
                    elif name == "process_media":
                        res = process_media(**args)
                    elif name == "edit_image":
                        res = edit_image(**args)
                    elif name == "create_qr_code":
                        res = create_qr_code(**args)
                    elif name == "create_document":
                        res = create_document(**args)
                    elif name == "generate_voice":
                        res = await generate_voice(**args)
                    elif name == "web_search":
                        res = web_search(**args)
                    elif name == "scrape_webpage":
                        res = scrape_webpage(**args)
                    elif name == "inspect_apk":
                        res = inspect_apk(**args)
                    elif name == "compile_binary":
                        res = compile_binary(**args)
                    elif name == "verify_file":
                        res = verify_file(**args)
                    elif name == "apk_toolkit":
                        res = apk_toolkit(**args)
                    elif name == "workspace_shell":
                        res = workspace_shell(**args)
                    elif name == "deliver_file":
                        res = deliver_file(**args)
                    else:
                        res = {"error": f"Unknown tool {name}"}

                    if "file_path" in res:
                        generated_files.append(res)
                except Exception as e:
                    res = {"status": "error", "message": str(e)}

                tool_responses.append({
                    "functionResponse": {
                        "name": name,
                        "response": res
                    }
                })

            contents.append({"role": "user", "parts": tool_responses})

    return {"text": "Task completed.", "files": generated_files}


# Append 16-step workflow & boundaries to system prompt if defined
if 'SYSTEM_PROMPT' in globals() and isinstance(SYSTEM_PROMPT, str):
    SYSTEM_PROMPT = SYSTEM_PROMPT + '\n\n' + CAPABILITIES_TEXT
