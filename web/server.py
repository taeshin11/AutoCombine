"""KidsClip AutoEditor — Web Server."""

import sys
import os
import uuid
import threading
import time
import hashlib
import secrets
from pathlib import Path
from functools import wraps

# Ensure project root is on path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from flask import Flask, render_template, request, jsonify, send_file, abort, session, redirect, url_for

from core.scanner import scan_folder
from core.renderer import RenderPipeline, PipelineProgress
from config.defaults import EXPORT_PRESETS
from utils.logger import setup_logger

log = setup_logger("web")

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = secrets.token_hex(32)

# ── Auth ──
PASSWORD = "spinai74kim"
PASSWORD_HASH = hashlib.sha256(PASSWORD.encode()).hexdigest()

# Active jobs: {job_id: {status, progress, message, output_path, ...}}
_jobs: dict[str, dict] = {}


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("authenticated"):
            if request.is_json or request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "로그인이 필요합니다."}), 401
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ──────────── Pages ────────────

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        pw = request.form.get("password", "")
        if hashlib.sha256(pw.encode()).hexdigest() == PASSWORD_HASH:
            session["authenticated"] = True
            return redirect(url_for("index"))
        error = "비밀번호가 틀렸습니다."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    presets = list(EXPORT_PRESETS.keys())
    return render_template("index.html", presets=presets)


# ──────────── API ────────────

@app.route("/api/scan", methods=["POST"])
@login_required
def api_scan():
    """Scan a server folder and return file info."""
    folder = request.json.get("folder", "").strip()
    if not folder:
        return jsonify({"ok": False, "error": "폴더 경로를 입력해주세요."})

    scan = scan_folder(folder)
    if not scan.is_valid:
        return jsonify({"ok": False, "error": "\n".join(scan.errors)})

    return jsonify({
        "ok": True,
        "video_count": scan.video_count,
        "music_name": scan.music_file.name if scan.music_file else "",
        "music_duration": round(scan.music_duration, 1),
        "videos": [f.name for f in scan.video_files],
    })


@app.route("/api/start", methods=["POST"])
@login_required
def api_start():
    """Start a render job."""
    data = request.json
    folder = data.get("folder", "").strip()
    if not folder:
        return jsonify({"ok": False, "error": "폴더 경로를 입력해주세요."})

    # Build export settings from preset or custom
    preset_name = data.get("export_preset", "YouTube 1080p (권장)")
    if preset_name in EXPORT_PRESETS:
        export_settings = dict(EXPORT_PRESETS[preset_name])
    else:
        export_settings = dict(EXPORT_PRESETS["YouTube 1080p (권장)"])

    job_id = str(uuid.uuid4())[:8]
    job = {
        "id": job_id,
        "status": "running",
        "phase": 0,
        "total_phases": 5,
        "phase_name": "시작 중...",
        "progress": 0.0,
        "message": "",
        "output_path": None,
        "folder": folder,
    }
    _jobs[job_id] = job

    # Build pipeline
    gemini_key = data.get("gemini_api_key", "").strip()
    if gemini_key:
        job["total_phases"] = 6

    wm_path = data.get("watermark_path", "").strip() or None
    outro_path = data.get("outro_video_path", "").strip() or None

    pipeline = RenderPipeline(
        folder_path=folder,
        cut_style=data.get("cut_style", "normal"),
        transition_mode=data.get("transition_mode", "auto"),
        scene_order=data.get("scene_order", "ai"),
        gemini_api_key=gemini_key,
        watermark_path=wm_path,
        watermark_position=data.get("watermark_position", "bottom_right"),
        watermark_scale=float(data.get("watermark_scale", 0.1)),
        watermark_opacity=float(data.get("watermark_opacity", 0.7)),
        outro_video_path=outro_path,
        export_settings=export_settings,
    )

    def on_progress(p: PipelineProgress):
        job["phase"] = p.phase
        job["total_phases"] = p.total_phases
        job["phase_name"] = p.phase_name
        job["progress"] = round(p.overall * 100, 1)

    pipeline.set_progress_callback(on_progress)

    def run():
        try:
            success, msg = pipeline.run()
            if success:
                job["status"] = "done"
                job["output_path"] = msg
                job["message"] = Path(msg).name
                job["progress"] = 100
            else:
                job["status"] = "error"
                job["message"] = msg
        except Exception as e:
            job["status"] = "error"
            job["message"] = str(e)

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"ok": True, "job_id": job_id})


@app.route("/api/progress/<job_id>")
@login_required
def api_progress(job_id):
    """Get job progress."""
    job = _jobs.get(job_id)
    if not job:
        return jsonify({"ok": False, "error": "작업을 찾을 수 없습니다."})

    return jsonify({
        "ok": True,
        "status": job["status"],
        "phase": job["phase"],
        "total_phases": job["total_phases"],
        "phase_name": job["phase_name"],
        "progress": job["progress"],
        "message": job["message"],
        "output_file": job.get("message") if job["status"] == "done" else None,
    })


@app.route("/api/download/<job_id>")
@login_required
def api_download(job_id):
    """Download the rendered video."""
    job = _jobs.get(job_id)
    if not job or job["status"] != "done" or not job["output_path"]:
        abort(404)

    path = Path(job["output_path"])
    if not path.exists():
        abort(404)

    return send_file(str(path), as_attachment=True, download_name=path.name)


@app.route("/api/browse", methods=["POST"])
@login_required
def api_browse():
    """List directories for server-side folder browsing."""
    path = request.json.get("path", "").strip()
    if not path:
        # Return drives on Windows
        if sys.platform == "win32":
            import string
            drives = []
            for letter in string.ascii_uppercase:
                drive = f"{letter}:\\"
                if os.path.exists(drive):
                    drives.append(drive)
            return jsonify({"ok": True, "dirs": drives, "current": ""})
        else:
            path = "/"

    p = Path(path)
    if not p.exists() or not p.is_dir():
        return jsonify({"ok": False, "error": "폴더가 존재하지 않습니다."})

    dirs = []
    files_info = {"videos": 0, "audio": 0}
    try:
        for item in sorted(p.iterdir()):
            if item.is_dir() and not item.name.startswith("."):
                dirs.append(item.name)
            elif item.is_file():
                ext = item.suffix.lower()
                if ext in {".mp4", ".webm", ".mov", ".avi", ".mkv"}:
                    files_info["videos"] += 1
                elif ext in {".mp3", ".wav", ".m4a", ".flac"}:
                    files_info["audio"] += 1
    except PermissionError:
        return jsonify({"ok": False, "error": "접근 권한이 없습니다."})

    return jsonify({
        "ok": True,
        "current": str(p),
        "parent": str(p.parent) if p.parent != p else None,
        "dirs": dirs,
        "files_info": files_info,
    })


def _get_local_ip():
    """Get this machine's LAN IP."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _start_tunnel(port: int):
    """Start cloudflared tunnel in background, return public URL."""
    import subprocess
    import shutil
    import re

    cf = shutil.which("cloudflared")
    if not cf:
        return None

    log.info("Cloudflare Tunnel 시작 중...")
    proc = subprocess.Popen(
        [cf, "tunnel", "--url", f"http://localhost:{port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    # Wait for the public URL to appear in output
    for _ in range(30):
        line = proc.stdout.readline()
        if not line:
            time.sleep(0.5)
            continue
        match = re.search(r'(https://[a-z0-9-]+\.trycloudflare\.com)', line)
        if match:
            url = match.group(1)
            log.info("Public URL: %s", url)
            return url
    return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="KidsClip AutoEditor Web Server")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--tunnel", action="store_true", help="Expose via Cloudflare Tunnel (internet access)")
    args = parser.parse_args()

    port = args.port
    local_ip = _get_local_ip()

    # Force UTF-8 console on Windows
    if sys.platform == "win32":
        import subprocess
        subprocess.run(["chcp", "65001"], shell=True, capture_output=True)
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print()
    print("=" * 50)
    print("  KidsClip AutoEditor - Web Server")
    print("=" * 50)
    print(f"  Local:   http://localhost:{port}")
    print(f"  Network: http://{local_ip}:{port}")

    tunnel_url = None
    if args.tunnel:
        tunnel_url = _start_tunnel(port)
        if tunnel_url:
            print(f"  Public:  {tunnel_url}")
        else:
            print("  Public:  (tunnel failed)")

    print()
    print(f"  Password: {PASSWORD}")
    print("=" * 50)
    print()

    if not args.no_browser:
        import webbrowser
        webbrowser.open(f"http://localhost:{port}")

    app.run(host="0.0.0.0", port=port, debug=False)
