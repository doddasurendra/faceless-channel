import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Dict, List
from app.config import STORAGE_ROOT


def list_drive_space() -> List[Dict]:
    drives = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        root = f"{letter}:\\"
        if os.path.exists(root):
            try:
                usage = shutil.disk_usage(root)
                drives.append({
                    "drive": f"{letter}:",
                    "root": root,
                    "total_gb": round(usage.total / (1024**3), 2),
                    "used_gb": round(usage.used / (1024**3), 2),
                    "free_gb": round(usage.free / (1024**3), 2),
                    "active_storage": str(STORAGE_ROOT).upper().startswith(f"{letter}:"),
                })
            except Exception:
                continue
    return drives


def project_dir(project_id: int) -> Path:
    d = STORAGE_ROOT / "projects" / f"project_{project_id}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def scene_cache_dir(project_id: int, fmt: str, scene_index: int) -> Path:
    d = project_dir(project_id) / fmt / "scenes" / f"scene_{scene_index:03d}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def exports_dir(project_id: int) -> Path:
    d = project_dir(project_id) / "exports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def previews_dir(project_id: int, fmt: str) -> Path:
    d = project_dir(project_id) / fmt / "previews"
    d.mkdir(parents=True, exist_ok=True)
    return d


def scene_fingerprint(scene: dict, voice_id: str, fmt: str) -> str:
    payload = json.dumps({
        "narration": scene.get("narration", ""),
        "visual_type": scene.get("visual_type", ""),
        "visual_prompt": scene.get("visual_prompt", ""),
        "diagram_data": scene.get("diagram_data", {}),
        "on_screen_text": scene.get("on_screen_text", ""),
        "camera_motion": scene.get("camera_motion", ""),
        "chapter": scene.get("chapter", ""),
        "voice_id": voice_id,
        "format": fmt,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def ensure_ambient_music_track() -> Path:
    """Generate a subtle, royalty-free $0.00 dark ambient synth pad loop locally with FFmpeg if absent."""
    music_path = STORAGE_ROOT / "music" / "dark_broadcast_ambient.wav"
    if music_path.exists() and music_path.stat().st_size > 10000:
        return music_path
    music_path.parent.mkdir(parents=True, exist_ok=True)
    import subprocess
    # Soft warm harmonic drone (A2=110Hz, E3=164.81Hz, A3=220Hz, C#4=277.18Hz) low-passed for subtle broadcast bed
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "aevalsrc='0.18*sin(2*PI*110*t)+0.12*sin(2*PI*164.81*t)+0.08*sin(2*PI*220*t)+0.05*sin(2*PI*277.18*t)*(0.5+0.5*sin(2*PI*0.15*t))':s=48000:d=120",
        "-af", "lowpass=f=650,highpass=f=60,afade=t=in:st=0:d=3,afade=t=out:st=117:d=3,volume=0.22",
        "-ac", "2", "-ar", "48000",
        str(music_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return music_path
