import os, uuid, subprocess, zipfile, requests
from bs4 import BeautifulSoup
import qrcode
from PIL import Image, ImageEnhance, ImageOps
from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import yt_dlp, edge_tts

STORAGE_DIR = "storage"
os.makedirs(STORAGE_DIR, exist_ok=True)

def download_media(url: str, audio_only: bool = False) -> dict:
    fid = str(uuid.uuid4())[:8]
    opts = {"outtmpl": f"{STORAGE_DIR}/{fid}.%(ext)s", "quiet": True, "no_warnings": True, "max_filesize": 45*1024*1024}
    if audio_only:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}]
    else:
        opts["format"] = "best[ext=mp4]/best"
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        fn = ydl.prepare_filename(info)
        if audio_only:
            fn = os.path.splitext(fn)[0] + ".mp3"
    return {"status": "success", "file_path": fn, "type": "audio" if audio_only else "video"}

def process_media(input_path: str, action: str, param: str = "") -> dict:
    if not os.path.exists(input_path): return {"status": "error", "message": "File not found"}
    fid, act = str(uuid.uuid4())[:8], action.lower().strip()
    if act == "extract_audio":
        out, ftype, cmd = f"{STORAGE_DIR}/{fid}.mp3", "audio", ["ffmpeg", "-y", "-i", input_path, "-vn", "-ab", "192k", f"{STORAGE_DIR}/{fid}.mp3"]
    elif act == "compress":
        out, ftype, cmd = f"{STORAGE_DIR}/{fid}.mp4", "video", ["ffmpeg", "-y", "-i", input_path, "-vcodec", "libx264", "-crf", "28", f"{STORAGE_DIR}/{fid}.mp4"]
    elif act == "extract_frame":
        out, ftype, cmd = f"{STORAGE_DIR}/{fid}.jpg", "photo", ["ffmpeg", "-y", "-ss", param or "00:00:01", "-i", input_path, "-vframes", "1", f"{STORAGE_DIR}/{fid}.jpg"]
    elif act == "convert":
        ext = (param or "mp4").lstrip(".")
        out, ftype, cmd = f"{STORAGE_DIR}/{fid}.{ext}", ("audio" if ext in ("mp3","wav","ogg","m4a") else "video"), ["ffmpeg", "-y", "-i", input_path, f"{STORAGE_DIR}/{fid}.{ext}"]
    else:
        return {"status": "error", "message": "Invalid action"}
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return {"status": "success", "file_path": out, "type": ftype} if p.returncode == 0 else {"status": "error", "message": p.stderr[:800]}

def edit_image(input_path: str, action: str, param: str = "") -> dict:
    if not os.path.exists(input_path): return {"status": "error", "message": "Image not found"}
    img, fid, act, ext = Image.open(input_path), str(uuid.uuid4())[:8], action.lower().strip(), "png"
    if act == "grayscale": img = ImageOps.grayscale(img)
    elif act == "contrast": img = ImageEnhance.Contrast(img).enhance(float(param or 1.5))
    elif act == "brightness": img = ImageEnhance.Brightness(img).enhance(float(param or 1.3))
    elif act == "resize":
        w, h = map(int, param.lower().split("x"))
        img = img.resize((w, h))
    elif act == "upscale": img = img.resize((img.width*2, img.height*2), Image.Resampling.LANCZOS)
    elif act == "convert":
        ext = (param or "png").lower().lstrip(".")
        if ext in ("jpg", "jpeg"): img = img.convert("RGB")
    out = f"{STORAGE_DIR}/{fid}.{ext}"
    img.save(out)
    return {"status": "success", "file_path": out, "type": "photo"}

def create_qr_code(data: str) -> dict:
    path = f"{STORAGE_DIR}/qr_{str(uuid.uuid4())[:8]}.png"
    qrcode.make(data).save(path)
    return {"status": "success", "file_path": path, "type": "photo"}

def create_document(title: str, content: str, doc_type: str = "pdf") -> dict:
    fid, dt = str(uuid.uuid4())[:8], doc_type.lower().strip(".")
    if dt == "docx":
        path = f"{STORAGE_DIR}/{fid}.docx"
        doc = Document()
        doc.add_heading(title, 0)
        for p in content.split("\n"): doc.add_paragraph(p)
        doc.save(path)
    elif dt == "xlsx":
        path = f"{STORAGE_DIR}/{fid}.xlsx"
        wb = Workbook()
        ws = wb.active
        for line in content.split("\n"): ws.append([c.strip() for c in line.split(",")])
        wb.save(path)
    elif dt == "pptx":
        path = f"{STORAGE_DIR}/{fid}.pptx"
        prs = Presentation()
        s0 = prs.slides.add_slide(prs.slide_layouts[0])
        s0.shapes.title.text = title
        for sec in content.split("\n\n"):
            lines = [l.strip() for l in sec.split("\n") if l.strip()]
            if lines:
                sl = prs.slides.add_slide(prs.slide_layouts[1])
                sl.shapes.title.text = lines[0][:80]
                sl.placeholders[1].text = "\n".join(lines[1:]) or lines[0]
        prs.save(path)
    else:
        path = f"{STORAGE_DIR}/{fid}.pdf"
        c = canvas.Canvas(path, pagesize=letter)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(50, 750, title)
        c.setFont("Helvetica", 10)
        y = 720
        for line in content.split("\n"):
            c.drawString(50, y, line[:95])
            y -= 15
            if y < 50: c.showPage(); y = 750
        c.save()
    return {"status": "success", "file_path": path, "type": "document"}

async def generate_voice(text: str, voice: str = "en-US-AriaNeural") -> dict:
    path = f"{STORAGE_DIR}/v_{str(uuid.uuid4())[:8]}.mp3"
    await edge_tts.Communicate(text, voice).save(path)
    return {"status": "success", "file_path": path, "type": "voice"}

def web_search(query: str) -> dict:
    r = requests.post("https://duckduckgo.com", data={"q": query}, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")
    res = [{"title": i.select_one(".result__a").get_text(strip=True), "url": i.select_one(".result__a").get("href",""), "snippet": i.select_one(".result__snippet").get_text(strip=True) if i.select_one(".result__snippet") else ""} for i in soup.select(".result")[:5] if i.select_one(".result__a")]
    return {"status": "success", "results": res}

def scrape_webpage(url: str) -> dict:
    soup = BeautifulSoup(requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"}).text, "html.parser")
    for s in soup(["script", "style"]): s.decompose()
    return {"status": "success", "content": " ".join(soup.get_text().split())[:6000]}

def inspect_apk(apk_path: str) -> dict:
    if not os.path.exists(apk_path): return {"status": "error", "message": "APK not found"}
    with zipfile.ZipFile(apk_path, "r") as z: files = z.namelist()
    return {"status": "success", "total_files": len(files), "sample": files[:60], "dex": [f for f in files if f.endswith(".dex")]}

def compile_binary(source_code: str, language: str = "c", target_os: str = "windows", filename: str = "app") -> dict:
    fid, lang, tgt = str(uuid.uuid4())[:6], language.lower().strip(), target_os.lower().strip()
    name = "".join(c for c in filename if c.isalnum() or c in ("_", "-")) or "app"
    if lang in ("c", "cpp", "c++"):
        ext = "cpp" if lang in ("cpp", "c++") else "c"
        src = f"{STORAGE_DIR}/{name}_{fid}.{ext}"
        open(src, "w").write(source_code)
        cc = "c++" if ext == "cpp" else "cc"
        if tgt == "windows": out, cmd = f"{STORAGE_DIR}/{name}.exe", ["python", "-m", "ziglang", cc, "-target", "x86_64-windows-gnu", "-O2", src, "-o", f"{STORAGE_DIR}/{name}.exe"]
        elif tgt == "linux": out, cmd = f"{STORAGE_DIR}/{name}_linux", ["python", "-m", "ziglang", cc, "-target", "x86_64-linux-musl", "-O2", src, "-o", f"{STORAGE_DIR}/{name}_linux"]
        else: out, cmd = f"{STORAGE_DIR}/{name}_android", ["clang++" if ext=="cpp" else "clang", "-O2", src, "-o", f"{STORAGE_DIR}/{name}_android"]
    elif lang == "go":
        src = f"{STORAGE_DIR}/{name}_{fid}.go"
        open(src, "w").write(source_code)
        env = os.environ.copy(); env["CGO_ENABLED"] = "0"
        if tgt == "windows": env["GOOS"], env["GOARCH"], out = "windows", "amd64", f"{STORAGE_DIR}/{name}.exe"
        elif tgt == "linux": env["GOOS"], env["GOARCH"], out = "linux", "amd64", f"{STORAGE_DIR}/{name}_linux"
        else: out = f"{STORAGE_DIR}/{name}_android"
        p = subprocess.run(["go", "build", "-ldflags=-s -w", "-o", out, src], env=env, capture_output=True, text=True, timeout=60)
        os.remove(src)
        return {"status": "success", "file_path": out, "type": "document"} if p.returncode == 0 else {"status": "error", "message": p.stderr[:1200]}
    else: return {"status": "error", "message": "Use c, cpp, or go"}
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    os.remove(src)
    return {"status": "success", "file_path": out, "type": "document"} if p.returncode == 0 else {"status": "error", "message": p.stderr[:1200]}

TOOL_DECLARATIONS = [{"functionDeclarations": [
    {"name": "download_media", "description": "Download video/audio from URL", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}, "audio_only": {"type": "BOOLEAN"}}, "required": ["url"]}},
    {"name": "process_media", "description": "Process media: extract_audio, compress, extract_frame, convert", "parameters": {"type": "OBJECT", "properties": {"input_path": {"type": "STRING"}, "action": {"type": "STRING"}, "param": {"type": "STRING"}}, "required": ["input_path", "action"]}},
    {"name": "edit_image", "description": "Edit image: grayscale, contrast, brightness, resize, upscale, convert", "parameters": {"type": "OBJECT", "properties": {"input_path": {"type": "STRING"}, "action": {"type": "STRING"}, "param": {"type": "STRING"}}, "required": ["input_path", "action"]}},
    {"name": "create_qr_code", "description": "Create QR code image", "parameters": {"type": "OBJECT", "properties": {"data": {"type": "STRING"}}, "required": ["data"]}},
    {"name": "create_document", "description": "Create pdf, docx, xlsx, or pptx", "parameters": {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "content": {"type": "STRING"}, "doc_type": {"type": "STRING"}}, "required": ["title", "content", "doc_type"]}},
    {"name": "generate_voice", "description": "Generate voice note from text", "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING"}, "voice": {"type": "STRING"}}, "required": ["text"]}},
    {"name": "web_search", "description": "Search live web", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "scrape_webpage", "description": "Read webpage URL", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "inspect_apk", "description": "Inspect APK file structure", "parameters": {"type": "OBJECT", "properties": {"apk_path": {"type": "STRING"}}, "required": ["apk_path"]}},
    {"name": "compile_binary", "description": "Compile C, C++, or Go to windows .exe, linux, or android binary", "parameters": {"type": "OBJECT", "properties": {"source_code": {"type": "STRING"}, "language": {"type": "STRING"}, "target_os": {"type": "STRING"}, "filename": {"type": "STRING"}}, "required": ["source_code", "language", "target_os", "filename"]}}
]}]

import hashlib

def verify_file(file_path: str) -> dict:
    if not os.path.exists(file_path):
        return {"status": "error", "message": "File not found"}
    h256, hmd5 = hashlib.sha256(), hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h256.update(chunk)
            hmd5.update(chunk)
    info = {
        "status": "success",
        "size_bytes": os.path.getsize(file_path),
        "sha256": h256.hexdigest(),
        "md5": hmd5.hexdigest(),
    }
    if file_path.lower().endswith(".apk"):
        p = subprocess.run(["apksigner", "verify", "--verbose", file_path], capture_output=True, text=True)
        info["apk_signature"] = (p.stdout + p.stderr).strip()[:1000]
    return info

def apk_toolkit(action: str, target_path: str) -> dict:
    if not os.path.exists(target_path):
        return {"status": "error", "message": "Target path not found"}
    fid, act = str(uuid.uuid4())[:6], action.lower().strip()
    if act == "decode":
        out_dir = f"{STORAGE_DIR}/apk_src_{fid}"
        p = subprocess.run(["apktool", "d", "-f", target_path, "-o", out_dir], capture_output=True, text=True, timeout=120)
        return {"status": "success", "decoded_dir": out_dir, "log": p.stdout[-800:]} if p.returncode == 0 else {"status": "error", "message": p.stderr[:1000]}
    elif act == "build":
        out_apk = f"{STORAGE_DIR}/built_{fid}.apk"
        p = subprocess.run(["apktool", "b", target_path, "-o", out_apk], capture_output=True, text=True, timeout=120)
        return {"status": "success", "file_path": out_apk, "type": "document"} if p.returncode == 0 else {"status": "error", "message": p.stderr[:1000]}
    elif act == "sign":
        ks = f"{STORAGE_DIR}/dev.keystore"
        if not os.path.exists(ks):
            subprocess.run(["keytool", "-genkey", "-v", "-keystore", ks, "-alias", "dev", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000", "-storepass", "android", "-keypass", "android", "-dname", "CN=Dev,O=Local,C=NG"], capture_output=True)
        aligned_apk = f"{STORAGE_DIR}/aligned_{fid}.apk"
        za = subprocess.run(["zipalign", "-f", "4", target_path, aligned_apk], capture_output=True, text=True, timeout=60)
        align_target = aligned_apk if za.returncode == 0 and os.path.exists(aligned_apk) else target_path
        signed_apk = f"{STORAGE_DIR}/signed_{fid}.apk"
        p = subprocess.run(["apksigner", "sign", "--ks", ks, "--ks-pass", "pass:android", "--out", signed_apk, align_target], capture_output=True, text=True, timeout=60)
        if align_target != target_path and os.path.exists(align_target):
            os.remove(align_target)
        return {"status": "success", "file_path": signed_apk, "type": "document"} if p.returncode == 0 else {"status": "error", "message": p.stderr[:1000]}
    return {"status": "error", "message": "Actions: decode, build, sign"}

TOOL_DECLARATIONS[0]["functionDeclarations"].extend([
    {"name": "verify_file", "description": "Verify file integrity, SHA256/MD5 hashes, and APK cryptographic signatures.", "parameters": {"type": "OBJECT", "properties": {"file_path": {"type": "STRING"}}, "required": ["file_path"]}},
    {"name": "apk_toolkit", "description": "Decompile (decode), recompile (build), or cryptographically sign (sign) your own APK files.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "target_path": {"type": "STRING"}}, "required": ["action", "target_path"]}}
])


def workspace_shell(cmd: str) -> dict:
    os.makedirs(STORAGE_DIR, exist_ok=True)
    p = subprocess.run(
        cmd,
        shell=True,
        cwd=STORAGE_DIR,
        capture_output=True,
        text=True,
        timeout=300,
    )
    out = (p.stdout[-4000:] + "\n" + p.stderr[-2000:]).strip()
    return {
        "status": "success" if p.returncode == 0 else "error",
        "exit_code": p.returncode,
        "output": out or "(no output)",
    }

def deliver_file(file_path: str, file_type: str = "document") -> dict:
    full_path = file_path if file_path.startswith(f"{STORAGE_DIR}/") else os.path.join(STORAGE_DIR, file_path)
    if not os.path.exists(full_path):
        return {"status": "error", "message": f"File not found: {full_path}"}
    return {"status": "success", "file_path": full_path, "type": file_type}

TOOL_DECLARATIONS[0]["functionDeclarations"].extend([
    {
        "name": "workspace_shell",
        "description": "Execute a shell command inside the storage/ workspace to inspect, edit, build, or package files.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"cmd": {"type": "STRING"}},
            "required": ["cmd"],
        },
    },
    {
        "name": "deliver_file",
        "description": "Send a finished file from storage/ directly to the user in Telegram.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "file_path": {"type": "STRING"},
                "file_type": {"type": "STRING"},
            },
            "required": ["file_path"],
        },
    },
])


def repack_apk(apk_path: str, new_app_name: str = "", find_text: str = "", replace_text: str = "") -> dict:
    if not os.path.exists(apk_path):
        return {"status": "error", "message": f"APK not found: {apk_path}"}
    fid = str(uuid.uuid4())[:6]
    work_dir = f"{STORAGE_DIR}/work_{fid}"
    unsigned_apk = f"{STORAGE_DIR}/unsigned_{fid}.apk"
    aligned_apk = f"{STORAGE_DIR}/aligned_{fid}.apk"
    signed_apk = f"{STORAGE_DIR}/repacked_{fid}.apk"
    ks = f"{STORAGE_DIR}/dev.keystore"

    d = subprocess.run(["apktool", "d", "-f", apk_path, "-o", work_dir], capture_output=True, text=True, timeout=180)
    if d.returncode != 0:
        return {"status": "error", "message": f"apktool decode failed: {d.stderr[-1000:]}"}

    edits_made = 0
    if new_app_name:
        strings_xml = os.path.join(work_dir, "res", "values", "strings.xml")
        if os.path.exists(strings_xml):
            with open(strings_xml, "r", encoding="utf-8", errors="ignore") as sf:
                sdata = sf.read()
            import re
            sdata_new, n = re.subn(r'(<string name="app_name">)(.*?)(</string>)', rf'\g<1>{new_app_name}\g<3>', sdata)
            if n > 0:
                with open(strings_xml, "w", encoding="utf-8") as sf:
                    sf.write(sdata_new)
                edits_made += n

    if find_text:
        for root, _, files in os.walk(work_dir):
            for fn in files:
                if fn.endswith((".xml", ".smali", ".json", ".html", ".txt")):
                    fp = os.path.join(root, fn)
                    try:
                        with open(fp, "r", encoding="utf-8") as tf:
                            txt = tf.read()
                        if find_text in txt:
                            with open(fp, "w", encoding="utf-8") as tf:
                                tf.write(txt.replace(find_text, replace_text))
                            edits_made += 1
                    except Exception:
                        pass

    b = subprocess.run(["apktool", "b", work_dir, "-o", unsigned_apk], capture_output=True, text=True, timeout=180)
    if b.returncode != 0 or not os.path.exists(unsigned_apk):
        return {"status": "error", "message": f"apktool build failed: {b.stderr[-1000:]}"}

    za = subprocess.run(["zipalign", "-f", "4", unsigned_apk, aligned_apk], capture_output=True, text=True, timeout=60)
    align_target = aligned_apk if za.returncode == 0 and os.path.exists(aligned_apk) else unsigned_apk

    if not os.path.exists(ks):
        subprocess.run([
            "keytool", "-genkey", "-v", "-keystore", ks, "-alias", "dev",
            "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
            "-storepass", "android", "-keypass", "android",
            "-dname", "CN=UKEME,O=Dev,C=NG"
        ], capture_output=True)

    sg = subprocess.run([
        "apksigner", "sign", "--ks", ks, "--ks-pass", "pass:android",
        "--out", signed_apk, align_target
    ], capture_output=True, text=True, timeout=60)
    if sg.returncode != 0 or not os.path.exists(signed_apk):
        return {"status": "error", "message": f"apksigner failed: {sg.stderr[-1000:]}"}

    vf = subprocess.run(["apksigner", "verify", "--verbose", signed_apk], capture_output=True, text=True)

    return {
        "status": "success",
        "file_path": signed_apk,
        "type": "document",
        "edits_made": edits_made,
        "verified": vf.returncode == 0,
        "signature_info": (vf.stdout + vf.stderr).strip()[:500],
    }

TOOL_DECLARATIONS[0]["functionDeclarations"].append({
    "name": "repack_apk",
    "description": "Decompile APK, optionally rename app or replace text, rebuild, zipalign, sign, and return installable APK.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "apk_path": {"type": "STRING"},
            "new_app_name": {"type": "STRING"},
            "find_text": {"type": "STRING"},
            "replace_text": {"type": "STRING"},
        },
        "required": ["apk_path"],
    },
})
