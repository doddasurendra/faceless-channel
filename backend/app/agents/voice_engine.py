import subprocess
from pathlib import Path
from typing import Dict, List
import edge_tts

VOICE_CATALOG: Dict[str, Dict[str, Dict[str, str]]] = {
    "te": {
        "male": {"voice_id": "te-IN-MohanNeural", "label": "Mohan (Telugu Male - Warm Narrator)", "provider": "edge_tts", "cost_per_min": 0.0},
        "female": {"voice_id": "te-IN-ShrutiNeural", "label": "Shruti (Telugu Female - Clear Narrator)", "provider": "edge_tts", "cost_per_min": 0.0},
    },
    "hi": {
        "male": {"voice_id": "hi-IN-MadhurNeural", "label": "Madhur (Hindi Male - Warm Narrator)", "provider": "edge_tts", "cost_per_min": 0.0},
        "female": {"voice_id": "hi-IN-SwaraNeural", "label": "Swara (Hindi Female - Clear Narrator)", "provider": "edge_tts", "cost_per_min": 0.0},
    },
    "en": {
        "male": {"voice_id": "en-IN-PrabhatNeural", "label": "Prabhat (Indian English Male - Warm Narrator)", "provider": "edge_tts", "cost_per_min": 0.0},
        "female": {"voice_id": "en-IN-NeerjaNeural", "label": "Neerja (Indian English Female - Clear Narrator)", "provider": "edge_tts", "cost_per_min": 0.0},
    },
}

PLUGGABLE_PROVIDERS = [
    {"id": "edge_tts", "name": "Edge TTS (Free Neural)", "cost_label": "$0.00 (Free Default)", "requires_approval": False},
    {"id": "sarvam_ai", "name": "Sarvam AI (Pluggable)", "cost_label": "Paid API (Requires Approval)", "requires_approval": True},
    {"id": "elevenlabs", "name": "ElevenLabs (Pluggable)", "cost_label": "Paid API (Requires Approval)", "requires_approval": True},
    {"id": "local_voice_clone", "name": "Local GPU Voice Cloner (Pluggable)", "cost_label": "$0.00 Local (30-60s Voice Sample)", "requires_approval": False},
]


def get_voice_catalog() -> Dict:
    return {"voices": VOICE_CATALOG, "providers": PLUGGABLE_PROVIDERS}


def resolve_voice_id(language: str, gender: str) -> str:
    lang_map = VOICE_CATALOG.get(language, VOICE_CATALOG["te"])
    entry = lang_map.get(gender, lang_map["male"])
    return entry["voice_id"]


def probe_duration_sec(media_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return round(float(out), 3)


async def synthesize_narration(
    text: str,
    output_wav: Path,
    voice_id: str,
    provider: str = "edge_tts",
    paid_approved: bool = False,
) -> float:
    """
    Generate consistent narrator audio at 48kHz stereo WAV and return exact duration in seconds.
    Never silently switches voices and never spends paid credits without explicit approval.
    """
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    if provider in ("sarvam_ai", "elevenlabs") and not paid_approved:
        raise PermissionError(
            f"Provider '{provider}' uses paid credits. Explicit approval is required before calling paid APIs."
        )
    if provider != "edge_tts":
        raise NotImplementedError(
            f"Pluggable provider '{provider}' is not configured with an active key/model yet. "
            "Refusing to silently switch voice — configure credentials or select 'edge_tts'."
        )

    temp_mp3 = output_wav.with_suffix(".mp3")
    communicate = edge_tts.Communicate(text=text, voice=voice_id, rate="+0%", pitch="+0Hz")
    await communicate.save(str(temp_mp3))

    # Convert to clean 48 kHz stereo WAV without silence padding or speed distortion
    cmd = [
        "ffmpeg", "-y", "-i", str(temp_mp3),
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(output_wav),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    if temp_mp3.exists():
        temp_mp3.unlink(missing_ok=True)

    return probe_duration_sec(output_wav)
