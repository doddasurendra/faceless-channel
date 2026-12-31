import os
import shutil
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


def detect_best_drive(preferred: str = r"D:\FacelessYT\storage") -> str:
    """Choose the configured storage root if its drive has space, else pick the drive with most free space."""
    pref_path = Path(preferred)
    try:
        pref_drive = pref_path.anchor or "D:\\"
        if os.path.exists(pref_drive):
            usage = shutil.disk_usage(pref_drive)
            if usage.free > 5 * 1024**3:  # > 5 GB free
                return str(pref_path)
    except Exception:
        pass

    best_drive = None
    best_free = -1
    for letter in "DEFGHIJKLMNOPQRSTUVWXYZC":
        root = f"{letter}:\\"
        if os.path.exists(root):
            try:
                free = shutil.disk_usage(root).free
                if free > best_free:
                    best_free = free
                    best_drive = root
            except Exception:
                continue
    if best_drive:
        return str(Path(best_drive) / "FacelessYT" / "storage")
    return preferred


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    CHANNEL_NAME: str = "SurendraTechVerse"
    DEFAULT_LANGUAGE: str = "te"
    DEFAULT_VOICE_GENDER: str = "male"
    DEFAULT_VOICE_PROVIDER: str = "edge_tts"
    STORAGE_ROOT: str = r"D:\FacelessYT\storage"
    FREE_FIRST_MODE: bool = True
    DAILY_SCHEDULE_IST: str = "07:30"
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    TOKEN_ENCRYPTION_KEY: str = ""
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    SARVAM_API_KEY: str = ""
    ELEVENLABS_API_KEY: str = ""
    COLAB_VOICE_URL: str = ""
    HF_TOKEN: str = ""

    YOUTUBE_CLIENT_SECRETS_FILE: str = r"D:\FacelessYT\backend\client_secret.json"
    YOUTUBE_REDIRECT_URI: str = "http://127.0.0.1:8000/api/youtube/oauth/callback"

    def resolved_storage_root(self) -> Path:
        root = Path(detect_best_drive(self.STORAGE_ROOT))
        for sub in ("db", "projects", "temp", "music", "voices"):
            (root / sub).mkdir(parents=True, exist_ok=True)
        # Ensure OS temp dirs stay off full C:\ drive
        os.environ["TEMP"] = str(root / "temp")
        os.environ["TMP"] = str(root / "temp")
        return root


settings = Settings()
STORAGE_ROOT = settings.resolved_storage_root()
DB_PATH = STORAGE_ROOT / "db" / "automation.db"
