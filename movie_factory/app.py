from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CLIPS = DATA / "clips"
OUTPUT = DATA / "output"
MANIFEST = ROOT / "manifest.json"
for folder in (CLIPS, OUTPUT):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Medusa Movie Factory", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
ALLOWED = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024


def load_manifest() -> dict[str, Any]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def scene_dir(scene_number: int) -> Path:
    if not 1 <= scene_number <= 30:
        raise HTTPException(400, "Scene number must be between 1 and 30")
    path = CLIPS / f"scene-{scene_number:02d}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_clips() -> list[dict[str, Any]]:
    result = []
    for number in range(1, 31):
        folder = scene_dir(number)
        files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED)
        result.append({
            "scene": number,
            "clip_count": len(files),
            "files": [p.name for p in files],
            "status": "ready" if files else "missing"
        })
    return result


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/status")
def status() -> dict[str, Any]:
    manifest = load_manifest()
    clips = list_clips()
    present = sum(x["clip_count"] > 0 for x in clips)
    ffmpeg = shutil.which("ffmpeg")
    movie = OUTPUT / "medusa-rough-cut.mp4"
    return {
        "title": manifest["title"],
        "scene_count": 30,
        "scenes_with_footage": present,
        "scenes_missing_footage": 30 - present,
        "clips": clips,
        "ffmpeg_available": bool(ffmpeg),
        "rough_cut_ready": movie.exists(),
        "rough_cut_bytes": movie.stat().st_size if movie.exists() else 0,
        "note": "This tool assembles footage you provide. It does not generate AI video by itself."
    }


@app.post("/api/upload/{scene_number}")
async def upload(scene_number: int, files: list[UploadFile] = File(...)) -> dict[str, Any]:
    folder = scene_dir(scene_number)
    saved = []
    for upload_file in files:
        suffix = Path(upload_file.filename or "").suffix.lower()
        if suffix not in ALLOWED:
            raise HTTPException(400, f"Unsupported video format: {suffix}")
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(upload_file.filename or "clip").name)
        if not safe_name:
            safe_name = "clip" + suffix
        destination = folder / safe_name
        counter = 1
        while destination.exists():
            destination = folder / f"{Path(safe_name).stem}_{counter}{suffix}"
            counter += 1
        size = 0
        with destination.open("wb") as output_file:
            while chunk := await upload_file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    output_file.close()
                    destination.unlink(missing_ok=True)
                    raise HTTPException(413, "Each uploaded clip must be 2 GB or smaller")
                output_file.write(chunk)
        saved.append(destination.name)
        await upload_file.close()
    return {"scene": scene_number, "saved": saved, "status": "uploaded"}


@app.post("/api/render")
def render() -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise HTTPException(503, "FFmpeg is not installed. Install FFmpeg and restart the app.")
    ordered = []
    for number in range(1, 31):
        folder = scene_dir(number)
        ordered.extend(sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED))
    if not ordered:
        raise HTTPException(400, "No footage uploaded yet.")
    missing = [n for n in range(1, 31) if not any(p.parent.name == f"scene-{n:02d}" for p in ordered)]
    if missing:
        raise HTTPException(400, f"Footage missing for scenes: {', '.join(map(str, missing))}")
    concat_file = OUTPUT / "concat-list.txt"
    output_path = OUTPUT / "medusa-rough-cut.mp4"
    # Re-encode to normalize mixed source formats, frame rates and audio layouts.
    with concat_file.open("w", encoding="utf-8") as handle:
        for clip in ordered:
            escaped = str(clip.resolve()).replace("'", "'\\''")
            handle.write(f"file '{escaped}'\\n")
    command = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=24,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output_path)
    ]
    process = subprocess.run(command, capture_output=True, text=True, timeout=60 * 60 * 6)
    if process.returncode != 0:
        raise HTTPException(500, "FFmpeg render failed: " + process.stderr[-2500:])
    return {"status": "rendered", "download": "/api/download", "bytes": output_path.stat().st_size}


@app.get("/api/download")
def download() -> FileResponse:
    movie = OUTPUT / "medusa-rough-cut.mp4"
    if not movie.exists():
        raise HTTPException(404, "Rough cut has not been rendered yet.")
    return FileResponse(movie, media_type="video/mp4", filename="Medusa-Rough-Cut.mp4")
