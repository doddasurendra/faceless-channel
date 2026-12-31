import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional
from sqlalchemy.orm import Session
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from app.config import settings
from app.models import YouTubeCredential, YouTubeUpload, VideoProject, RenderArtifact, SeoThumbnail
from app.services.security import encrypt_secret, decrypt_secret
from app.services.logger import track_agent_run

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/youtube.readonly",
]

_PKCE_VERIFIERS: Dict[str, str] = {}


def _client_secrets_exists() -> bool:
    return Path(settings.YOUTUBE_CLIENT_SECRETS_FILE).exists()


def get_oauth_status(db: Session) -> Dict:
    cred = db.query(YouTubeCredential).order_by(YouTubeCredential.id.desc()).first()
    return {
        "client_secrets_configured": _client_secrets_exists(),
        "client_secrets_path": settings.YOUTUBE_CLIENT_SECRETS_FILE,
        "connected": cred is not None,
        "channel_id": cred.channel_id if cred else "",
        "channel_title": cred.channel_title if cred else "",
        "redirect_uri": settings.YOUTUBE_REDIRECT_URI,
    }


def create_oauth_authorization_url() -> str:
    if not _client_secrets_exists():
        raise FileNotFoundError(
            f"Google OAuth client_secret.json not found at {settings.YOUTUBE_CLIENT_SECRETS_FILE}. "
            "Download OAuth 2.0 Desktop/Web credentials from Google Cloud Console and save it there."
        )
    flow = Flow.from_client_secrets_file(
        settings.YOUTUBE_CLIENT_SECRETS_FILE,
        scopes=YOUTUBE_SCOPES,
        redirect_uri=settings.YOUTUBE_REDIRECT_URI,
    )
    auth_url, state = flow.authorization_url(access_type="offline", include_granted_scopes="true", prompt="consent")
    if getattr(flow, "code_verifier", None):
        _PKCE_VERIFIERS[state] = flow.code_verifier
    return auth_url


def complete_oauth_callback(db: Session, code: str, state: str = "") -> Dict:
    with track_agent_run(db, "YouTubePublishAgent", "oauth_callback", "Exchanging OAuth code") as run:
        flow = Flow.from_client_secrets_file(
            settings.YOUTUBE_CLIENT_SECRETS_FILE,
            scopes=YOUTUBE_SCOPES,
            redirect_uri=settings.YOUTUBE_REDIRECT_URI,
            state=state or None,
        )
        verifier = _PKCE_VERIFIERS.pop(state, None)
        if verifier:
            flow.code_verifier = verifier
        flow.fetch_token(code=code)
        creds = flow.credentials
        youtube = build("youtube", "v3", credentials=creds)
        ch_resp = youtube.channels().list(part="snippet", mine=True).execute()
        items = ch_resp.get("items", [])
        ch_id = items[0]["id"] if items else ""
        ch_title = items[0]["snippet"]["title"] if items else "Connected Channel"

        token_payload = creds.to_json()
        enc = encrypt_secret(token_payload)
        row = YouTubeCredential(channel_id=ch_id, channel_title=ch_title, encrypted_token=enc)
        db.add(row)
        db.commit()
        run["output_summary"] = f"Connected YouTube channel: {ch_title} ({ch_id})"
        return {"connected": True, "channel_id": ch_id, "channel_title": ch_title}


def load_youtube_client(db: Session):
    row = db.query(YouTubeCredential).order_by(YouTubeCredential.id.desc()).first()
    if not row:
        return None
    token_json = json.loads(decrypt_secret(row.encrypted_token))
    creds = Credentials.from_authorized_user_info(token_json, YOUTUBE_SCOPES)
    return build("youtube", "v3", credentials=creds)


def upload_approved_video(
    db: Session,
    project_id: int,
    fmt: str,
    privacy_status: str = "private",
    scheduled_at: Optional[str] = None,
    human_approved: bool = False,
) -> YouTubeUpload:
    """
    MANDATORY HUMAN APPROVAL GATE: refuses to upload unless human_approved is explicitly True.
    """
    if not human_approved:
        raise PermissionError("Mandatory Human Approval Gate: explicit human_approved=True is required before uploading to YouTube.")

    render = (
        db.query(RenderArtifact)
        .filter(RenderArtifact.project_id == project_id, RenderArtifact.format == fmt)
        .order_by(RenderArtifact.id.desc())
        .first()
    )
    if not render or not Path(render.file_path).exists():
        raise FileNotFoundError(f"Rendered {fmt} MP4 not found for project {project_id}")

    seo = (
        db.query(SeoThumbnail)
        .filter(SeoThumbnail.project_id == project_id, SeoThumbnail.format == fmt)
        .order_by(SeoThumbnail.id.desc())
        .first()
    )
    project = db.query(VideoProject).filter(VideoProject.id == project_id).first()

    upload_row = YouTubeUpload(
        project_id=project_id,
        format=fmt,
        privacy_status=privacy_status,
        scheduled_at=scheduled_at,
        human_approved=True,
        status="uploading",
    )
    db.add(upload_row)
    db.commit()
    db.refresh(upload_row)

    with track_agent_run(db, "YouTubePublishAgent", "upload_video", f"project={project_id} fmt={fmt} privacy={privacy_status}") as run:
        youtube = load_youtube_client(db)
        if not youtube:
            upload_row.status = "failed"
            upload_row.error_message = "YouTube OAuth 2.0 account not connected yet. Connect via YouTube Account & Uploads tab."
            db.commit()
            run["output_summary"] = upload_row.error_message
            return upload_row

        try:
            body = {
                "snippet": {
                    "title": (seo.seo_title if seo else project.title)[:100],
                    "description": seo.description if seo else project.title,
                    "tags": seo.tags if seo else [],
                    "categoryId": "28",  # Science & Technology
                },
                "status": {
                    "privacyStatus": "private" if scheduled_at else privacy_status,
                    "selfDeclaredMadeForKids": False,
                },
            }
            if scheduled_at:
                body["status"]["publishAt"] = scheduled_at

            media = MediaFileUpload(render.file_path, mimetype="video/mp4", resumable=True)
            req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
            resp = req.execute()
            vid = resp.get("id")

            if vid and seo and seo.thumbnail_path and Path(seo.thumbnail_path).exists():
                youtube.thumbnails().set(
                    videoId=vid,
                    media_body=MediaFileUpload(seo.thumbnail_path, mimetype="image/png"),
                ).execute()

            upload_row.youtube_video_id = vid
            upload_row.status = "uploaded"
            upload_row.uploaded_at = datetime.now(timezone.utc)
            if project:
                project.status = "uploaded"
            db.commit()
            run["output_summary"] = f"Uploaded video ID={vid} ({privacy_status})"
            return upload_row
        except Exception as exc:
            upload_row.status = "failed"
            upload_row.error_message = str(exc)[:500]
            db.commit()
            raise
