import os
import json
import asyncio
import httpx
from core.persona import UKEME_PERSONA
from tools.assistant_tools import (
    TOOL_DECLARATIONS,
    download_media, process_media, edit_image, create_qr_code,
    create_document, generate_voice, web_search, scrape_webpage,
    inspect_apk, compile_binary, verify_file, apk_toolkit,
    workspace_shell, deliver_file, repack_apk,
)

OPENROUTER_URL = "https://openrouter.ai" + "/api/v1/chat/completions"

def _convert_tools_to_openai():
    tools = []
    for fn in TOOL_DECLARATIONS[0]["functionDeclarations"]:
        params = json.loads(json.dumps(fn["parameters"]))
        params["type"] = "object"
        for prop in params.get("properties", {}).values():
            if "type" in prop:
                prop["type"] = prop["type"].lower()
        tools.append({
            "type": "function",
            "function": {
                "name": fn["name"],
                "description": fn["description"],
                "parameters": params,
            },
        })
    return tools

async def ask_openrouter(message, history=None):
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is missing.")

    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    messages = [{"role": "system", "content": UKEME_PERSONA}]

    if history:
        for item in history:
            role = "assistant" if item.get("role") == "model" else item.get("role", "user")
            messages.append({"role": role, "content": item.get("content", "")})

    messages.append({"role": "user", "content": message})

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://onrender.com",
        "X-Title": "UKEME AI Engine",
    }

    tools = _convert_tools_to_openai()
    generated_files = []

    async with httpx.AsyncClient(timeout=120) as client:
        for _ in range(15):
            payload = {"model": model, "messages": messages, "tools": tools, "max_tokens": 4000}
            resp = None
            for attempt in range(3):
                resp = await client.post(OPENROUTER_URL, headers=headers, json=payload)
                if resp.status_code in (400, 404) and "tools" in payload:
                    payload.pop("tools", None)
                    resp = await client.post(OPENROUTER_URL, headers=headers, json=payload)
                if resp.status_code in (429, 502, 503):
                    await asyncio.sleep(2 * (attempt + 1))
                    continue
                break

            resp.raise_for_status()
            data = resp.json()
            choice = data["choices"][0]["message"]
            messages.append(choice)
            tool_calls = choice.get("tool_calls") or []

            if not tool_calls:
                text = (choice.get("content") or "").strip()
                return {"text": text or "Done.", "files": generated_files}

            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                raw_args = tc["function"].get("arguments") or "{}"
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                try:
                    if fn_name == "download_media": res = download_media(**args)
                    elif fn_name == "process_media": res = process_media(**args)
                    elif fn_name == "edit_image": res = edit_image(**args)
                    elif fn_name == "create_qr_code": res = create_qr_code(**args)
                    elif fn_name == "create_document": res = create_document(**args)
                    elif fn_name == "generate_voice": res = await generate_voice(**args)
                    elif fn_name == "web_search": res = web_search(**args)
                    elif fn_name == "scrape_webpage": res = scrape_webpage(**args)
                    elif fn_name == "inspect_apk": res = inspect_apk(**args)
                    elif fn_name == "compile_binary": res = compile_binary(**args)
                    elif fn_name == "verify_file": res = verify_file(**args)
                    elif fn_name == "apk_toolkit": res = apk_toolkit(**args)
                    elif fn_name == "workspace_shell": res = workspace_shell(**args)
                    elif fn_name == "deliver_file": res = deliver_file(**args)
                    elif fn_name == "repack_apk": res = repack_apk(**args)
                    else: res = {"error": f"Unknown tool {fn_name}"}

                    if isinstance(res, dict) and "file_path" in res:
                        generated_files.append(res)
                except Exception as e:
                    res = {"status": "error", "message": str(e)}

                messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(res)})

    return {"text": "Task completed.", "files": generated_files}
