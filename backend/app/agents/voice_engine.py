import base64
import subprocess
from pathlib import Path
from typing import Dict, Optional
import edge_tts
import httpx

from app.config import settings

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

SARVAM_VOICES: Dict[str, Dict[str, str]] = {
    "male": {"speaker": "shubh", "label": "Shubh (Sarvam AI Bulbul v3 - Warm Male)"},
    "female": {"speaker": "ritu", "label": "Ritu (Sarvam AI Bulbul v3 - Clear Female)"},
}

SARVAM_LANG_MAP = {
    "te": "te-IN",
    "hi": "hi-IN",
    "en": "en-IN",
}

PLUGGABLE_PROVIDERS = [
    {"id": "edge_tts", "name": "Edge TTS (Free Neural)", "cost_label": "$0.00 (Free Default)", "requires_approval": False},
    {"id": "colab_hf_clone", "name": "Hugging Face / Google Colab Voice Clone", "cost_label": "$0.00 (Free GPU Voice Clone)", "requires_approval": False},
    {"id": "sarvam_ai", "name": "Sarvam AI (Bulbul v3 Indian Voices)", "cost_label": "Paid API (Requires Approval)", "requires_approval": True},
    {"id": "elevenlabs", "name": "ElevenLabs (Pluggable)", "cost_label": "Paid API (Requires Approval)", "requires_approval": True},
]


def get_voice_catalog() -> Dict:
    return {
        "voices": VOICE_CATALOG,
        "sarvam_voices": SARVAM_VOICES,
        "sarvam_configured": bool((settings.SARVAM_API_KEY or "").strip()),
        "elevenlabs_configured": bool((settings.ELEVENLABS_API_KEY or "").strip()),
        "colab_hf_configured": bool((settings.COLAB_VOICE_URL or "").strip()),
        "colab_hf_url": (settings.COLAB_VOICE_URL or "").strip(),
        "providers": PLUGGABLE_PROVIDERS,
    }


def resolve_voice_id(language: str, gender: str, provider: str = "edge_tts") -> str:
    if provider == "sarvam_ai":
        return SARVAM_VOICES.get(gender, SARVAM_VOICES["male"])["speaker"]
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


def _infer_sarvam_lang(language: Optional[str], voice_id: str) -> str:
    if language and language in SARVAM_LANG_MAP:
        return SARVAM_LANG_MAP[language]
    if voice_id.startswith("hi"):
        return "hi-IN"
    if voice_id.startswith("en"):
        return "en-IN"
    return "te-IN"


async def synthesize_sarvam_tts(
    text: str,
    output_wav: Path,
    speaker: str = "shubh",
    language: str = "te",
    api_key: Optional[str] = None,
) -> float:
    key = (api_key or settings.SARVAM_API_KEY or "").strip()
    if not key:
        raise ValueError("SARVAM_API_KEY is not configured in backend/.env. Connect Sarvam AI in Voice & Language Studio.")

    target_lang = _infer_sarvam_lang(language, speaker)
    valid_speaker = speaker if speaker in ("shubh", "ritu", "meera", "pavithra", "maitreyi", "arvind", "amol", "amartya") else "shubh"

    payload = {
        "model": "bulbul:v3",
        "text": text[:2400],
        "target_language_code": target_lang,
        "speaker": valid_speaker,
        "speech_sample_rate": 24000,
        "pace": 1.0,
        "temperature": 0.6,
    }
    headers = {
        "Content-Type": "application/json",
        "api-subscription-key": key,
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post("https://api.sarvam.ai/text-to-speech", json=payload, headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"Sarvam AI TTS error ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()

    audios = data.get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam AI returned no audio payload.")

    raw_wav = output_wav.with_suffix(".sarvam_raw.wav")
    raw_wav.write_bytes(base64.b64decode(audios[0]))

    # Normalize to broadcast 48 kHz stereo PCM WAV without speed/silence distortion
    cmd = [
        "ffmpeg", "-y", "-i", str(raw_wav),
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(output_wav),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    raw_wav.unlink(missing_ok=True)
    return probe_duration_sec(output_wav)


async def enroll_elevenlabs_voice_clone(
    sample_path: Path,
    voice_name: str = "MyChannelNarrator",
    api_key: Optional[str] = None,
) -> str:
    """Upload the user's 30-60s voice sample ONCE to ElevenLabs Instant Voice Cloning and return permanent voice_id."""
    key = (api_key or settings.ELEVENLABS_API_KEY or "").strip()
    if not key:
        raise ValueError("ELEVENLABS_API_KEY is required to clone your voice.")
    if not sample_path.exists():
        raise FileNotFoundError(f"Voice sample not found at {sample_path}")

    headers = {"xi-api-key": key}
    with open(sample_path, "rb") as f:
        files = {"files": (sample_path.name, f, "audio/mpeg")}
        data = {
            "name": voice_name,
            "description": "Permanent channel narrator voice cloned from one-time user recording.",
            "remove_background_noise": "true",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post("https://api.elevenlabs.io/v1/voices/add", headers=headers, data=data, files=files)
            if resp.status_code not in (200, 201):
                raise RuntimeError(f"ElevenLabs Voice Clone error ({resp.status_code}): {resp.text[:300]}")
            res_json = resp.json()
    vid = res_json.get("voice_id")
    if not vid:
        raise RuntimeError("ElevenLabs did not return a voice_id.")
    return vid


async def synthesize_elevenlabs_tts(
    text: str,
    output_wav: Path,
    voice_id: str,
    api_key: Optional[str] = None,
) -> float:
    """Synthesize Telugu/Hindi/English narration in the user's permanently cloned ElevenLabs voice."""
    key = (api_key or settings.ELEVENLABS_API_KEY or "").strip()
    if not key:
        raise ValueError("ELEVENLABS_API_KEY is not configured in backend/.env.")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.52,
            "similarity_boost": 0.82,
            "style": 0.25,
            "use_speaker_boost": True,
        },
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code != 200:
            raise RuntimeError(f"ElevenLabs TTS error ({resp.status_code}): {resp.text[:300]}")
        raw_mp3 = output_wav.with_suffix(".el_raw.mp3")
        raw_mp3.write_bytes(resp.content)

    cmd = [
        "ffmpeg", "-y", "-i", str(raw_mp3),
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(output_wav),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    raw_mp3.unlink(missing_ok=True)
    return probe_duration_sec(output_wav)


async def synthesize_colab_hf_tts(
    text: str,
    output_wav: Path,
    language: str = "te",
    endpoint_url: Optional[str] = None,
    hf_token: Optional[str] = None,
    reference_audio_path: Optional[Path] = None,
) -> float:
    """
    Call the user's $0.00 Google Colab or Hugging Face Space voice-cloning endpoint.
    Supports:
      1. Direct FastAPI / Colab notebook endpoint (`POST <url>/tts` returning audio/wav or JSON `{audio_base64}`)
      2. Raw base URL (`POST <url>` returning audio bytes)
    """
    base_url = (endpoint_url or settings.COLAB_VOICE_URL or "").strip().rstrip("/")
    if not base_url:
        raise ValueError("COLAB_VOICE_URL is not configured. Paste your Colab / Hugging Face URL in Voice & Language Studio.")

    headers: Dict[str, str] = {"Content-Type": "application/json"}
    token = (hf_token or settings.HF_TOKEN or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    payload: Dict = {"text": text, "language": language}
    if reference_audio_path and reference_audio_path.exists():
        payload["reference_audio_base64"] = base64.b64encode(reference_audio_path.read_bytes()).decode("ascii")
        payload["reference_filename"] = reference_audio_path.name

    target_url = base_url if base_url.endswith("/tts") else f"{base_url}/tts"
    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        resp = await client.post(target_url, json=payload, headers=headers)
        if resp.status_code == 404 and target_url.endswith("/tts"):
            resp = await client.post(base_url, json=payload, headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"Colab/HuggingFace Voice Clone error ({resp.status_code}): {resp.text[:300]}")

        ctype = resp.headers.get("content-type", "").lower()
        raw_audio = output_wav.with_suffix(".colab_raw.wav")
        if "application/json" in ctype:
            data = resp.json()
            b64 = data.get("audio_base64") or (data.get("audios")[0] if data.get("audios") else None)
            if not b64:
                raise RuntimeError(f"Colab/HF JSON response missing audio_base64: {str(data)[:200]}")
            raw_audio.write_bytes(base64.b64decode(b64))
        else:
            raw_audio.write_bytes(resp.content)

    cmd = [
        "ffmpeg", "-y", "-i", str(raw_audio),
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(output_wav),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    raw_audio.unlink(missing_ok=True)
    return probe_duration_sec(output_wav)


async def synthesize_narration(
    text: str,
    output_wav: Path,
    voice_id: str,
    provider: str = "edge_tts",
    paid_approved: bool = False,
    language: str = "te",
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

    if provider == "colab_hf_clone":
        return await synthesize_colab_hf_tts(text=text, output_wav=output_wav, language=language)

    if provider == "sarvam_ai":
        return await synthesize_sarvam_tts(text=text, output_wav=output_wav, speaker=voice_id, language=language)

    if provider == "elevenlabs":
        return await synthesize_elevenlabs_tts(text=text, output_wav=output_wav, voice_id=voice_id)

    if provider != "edge_tts":
        raise NotImplementedError(
            f"Pluggable provider '{provider}' is not configured with an active key/model yet. "
            "Refusing to silently switch voice — configure credentials or select 'edge_tts'."
        )

    temp_mp3 = output_wav.with_suffix(".mp3")
    communicate = edge_tts.Communicate(text=text, voice=voice_id, rate="+0%", pitch="+0Hz")
    await communicate.save(str(temp_mp3))

    cmd = [
        "ffmpeg", "-y", "-i", str(temp_mp3),
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(output_wav),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    if temp_mp3.exists():
        temp_mp3.unlink(missing_ok=True)

    return probe_duration_sec(output_wav)
