from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings, STORAGE_ROOT
from app.database import Base, engine, get_db, SessionLocal
from app.models import (
    ChannelSettings, TopicCandidate, VerificationReport, VideoProject,
    ScriptVersion, RenderArtifact, SeoThumbnail, YouTubeUpload,
    CommentRecord, AgentRunLog, AnalyticsSnapshot
)
from app.services.storage import list_drive_space
from app.agents.research_agent import run_daily_research, ingest_human_topic
from app.agents.fact_verification_agent import verify_topic
from app.agents.script_agent import generate_project_scripts, _assign_timestamps
from app.agents.voice_engine import (
    get_voice_catalog, resolve_voice_id, synthesize_sarvam_tts,
    enroll_elevenlabs_voice_clone, synthesize_elevenlabs_tts, synthesize_colab_hf_tts
)
from app.agents.video_production_agent import render_project_video
from app.agents.seo_thumbnail_agent import generate_seo_and_thumbnail
from app.agents.youtube_agent import (
    get_oauth_status, create_oauth_authorization_url, complete_oauth_callback, upload_approved_video
)
from app.agents.comments_agent import ingest_or_sync_comments, approve_and_post_reply
from app.agents.scheduler_agent import configure_scheduler, get_scheduler_status, generate_weekly_analytics

app = FastAPI(title="100% Faceless AI YouTube Automation Platform", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "https://faceless-channel.web.app",
        "https://faceless-channel.firebaseapp.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount storage for safe local preview of MP4 exports, thumbnails, and QC frames
app.mount("/media", StaticFiles(directory=str(STORAGE_ROOT)), name="media")


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        cfg = db.query(ChannelSettings).first()
        if not cfg:
            cfg = ChannelSettings(
                channel_name=settings.CHANNEL_NAME,
                default_language=settings.DEFAULT_LANGUAGE,
                voice_gender=settings.DEFAULT_VOICE_GENDER,
                voice_provider=settings.DEFAULT_VOICE_PROVIDER,
                voice_id=resolve_voice_id(settings.DEFAULT_LANGUAGE, settings.DEFAULT_VOICE_GENDER),
                daily_schedule_ist=settings.DAILY_SCHEDULE_IST,
                scheduler_enabled=True,
                free_first_mode=settings.FREE_FIRST_MODE,
                paid_api_approved=False,
                storage_root=str(STORAGE_ROOT),
            )
            db.add(cfg)
            db.commit()
            db.refresh(cfg)
        configure_scheduler(cfg.daily_schedule_ist, cfg.scheduler_enabled)
    finally:
        db.close()


def _to_media_url(abs_path: str) -> str:
    if not abs_path:
        return ""
    try:
        rel = Path(abs_path).resolve().relative_to(STORAGE_ROOT.resolve())
        return f"/media/{rel.as_posix()}"
    except Exception:
        return ""


# ---------- Pydantic Request Schemas ----------
class SettingsUpdate(BaseModel):
    channel_name: Optional[str] = None
    default_language: Optional[str] = None
    voice_gender: Optional[str] = None
    voice_provider: Optional[str] = None
    voice_id: Optional[str] = None
    daily_schedule_ist: Optional[str] = None
    scheduler_enabled: Optional[bool] = None
    free_first_mode: Optional[bool] = None
    paid_api_approved: Optional[bool] = None


class HumanTopicRequest(BaseModel):
    title: Optional[str] = ""
    notes: Optional[str] = ""
    url: Optional[str] = ""
    category: str = "AI & Tech"


class ScriptCreateRequest(BaseModel):
    topic_id: int
    language: Optional[str] = None
    voice_id: Optional[str] = None


class SceneUpdateRequest(BaseModel):
    scenes: List[dict]


class RenderRequest(BaseModel):
    format: str = "short"  # short | long
    only_scene_indices: Optional[List[int]] = None


class ThumbnailRequest(BaseModel):
    format: str = "long"
    custom_headline: Optional[str] = None
    custom_subtext: Optional[str] = None


class ApproveRenderRequest(BaseModel):
    auto_upload_to_youtube: bool = True
    privacy_status: str = "private"
    scheduled_at: Optional[str] = None


class SarvamConnectRequest(BaseModel):
    api_key: str = ""
    speaker: str = "shubh"
    activate_now: bool = True
    approve_paid_credits: bool = True


class ColabHFConnectRequest(BaseModel):
    endpoint_url: str
    hf_token: str = ""
    activate_now: bool = True


class ElevenLabsCloneRequest(BaseModel):
    api_key: str = ""
    voice_name: str = "SurendraNarrator"
    approve_paid_credits: bool = True


class UploadRequest(BaseModel):
    format: str = "short"
    privacy_status: str = "private"
    scheduled_at: Optional[str] = None
    human_approved: bool = False


class CommentSyncRequest(BaseModel):
    video_id: str = ""
    sample_comment: str = ""
    author: str = "Viewer"


class CommentApproveRequest(BaseModel):
    edited_reply: str = ""


# ---------- Overview & Settings ----------
@app.get("/api/overview")
def api_overview(db: Session = Depends(get_db)):
    cfg = db.query(ChannelSettings).first()
    logs = db.query(AgentRunLog).order_by(AgentRunLog.id.desc()).limit(25).all()
    total_cost = sum(l.cost_usd or 0.0 for l in db.query(AgentRunLog).all())
    return {
        "settings": {
            "channel_name": cfg.channel_name if cfg else settings.CHANNEL_NAME,
            "default_language": cfg.default_language if cfg else "te",
            "voice_gender": cfg.voice_gender if cfg else "male",
            "voice_provider": cfg.voice_provider if cfg else "edge_tts",
            "voice_id": cfg.voice_id if cfg else "te-IN-MohanNeural",
            "daily_schedule_ist": cfg.daily_schedule_ist if cfg else "07:30",
            "scheduler_enabled": cfg.scheduler_enabled if cfg else True,
            "free_first_mode": cfg.free_first_mode if cfg else True,
            "paid_api_approved": cfg.paid_api_approved if cfg else False,
            "storage_root": str(STORAGE_ROOT),
            "cloned_voice_path": cfg.cloned_voice_path if cfg else None,
        },
        "counts": {
            "topics": db.query(TopicCandidate).count(),
            "verified_topics": db.query(TopicCandidate).filter(TopicCandidate.status == "VERIFIED").count(),
            "projects": db.query(VideoProject).count(),
            "renders": db.query(RenderArtifact).count(),
            "uploads": db.query(YouTubeUpload).filter(YouTubeUpload.status == "uploaded").count(),
            "pending_comments": db.query(CommentRecord).filter(CommentRecord.status == "pending").count(),
        },
        "total_spend_usd": round(total_cost, 4),
        "drives": list_drive_space(),
        "scheduler": get_scheduler_status(),
        "youtube": get_oauth_status(db),
        "recent_logs": [
            {
                "id": l.id,
                "agent_name": l.agent_name,
                "action": l.action,
                "status": l.status,
                "output_summary": l.output_summary,
                "cost_usd": l.cost_usd,
                "duration_ms": l.duration_ms,
                "created_at": l.created_at.isoformat() if l.created_at else "",
            }
            for l in logs
        ],
    }


@app.put("/api/settings")
def api_update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)):
    cfg = db.query(ChannelSettings).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Settings not initialized")
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(cfg, k, v)
    if ("default_language" in data or "voice_gender" in data) and "voice_id" not in data:
        cfg.voice_id = resolve_voice_id(cfg.default_language, cfg.voice_gender)
    db.commit()
    db.refresh(cfg)
    configure_scheduler(cfg.daily_schedule_ist, cfg.scheduler_enabled)
    return {"ok": True, "voice_id": cfg.voice_id, "channel_name": cfg.channel_name}


# ---------- Research & Fact Verification ----------
@app.get("/api/topics")
def api_list_topics(db: Session = Depends(get_db)):
    rows = db.query(TopicCandidate).order_by(TopicCandidate.rank_score.desc(), TopicCandidate.id.desc()).limit(50).all()
    out = []
    for t in rows:
        latest_ver = (
            db.query(VerificationReport)
            .filter(VerificationReport.topic_id == t.id)
            .order_by(VerificationReport.id.desc())
            .first()
        )
        out.append({
            "id": t.id,
            "title": t.title,
            "summary": t.summary,
            "category": t.category,
            "source_name": t.source_name,
            "source_url": t.source_url,
            "published_at": t.published_at,
            "mode": t.mode,
            "rank_score": t.rank_score,
            "reason": t.reason,
            "status": t.status,
            "verification": {
                "status": latest_ver.status,
                "verified_claims": latest_ver.verified_claims,
                "primary_sources": latest_ver.primary_sources,
                "illustrative_labels": latest_ver.illustrative_labels,
                "reviewer_notes": latest_ver.reviewer_notes,
            } if latest_ver else None,
        })
    return out


@app.post("/api/research/daily")
async def api_run_daily_research(db: Session = Depends(get_db)):
    topics = await run_daily_research(db, max_topics=5)
    return {"count": len(topics), "topic_ids": [t.id for t in topics]}


@app.post("/api/research/human")
async def api_human_topic(payload: HumanTopicRequest, db: Session = Depends(get_db)):
    row = await ingest_human_topic(db, payload.title, payload.notes, payload.url, payload.category)
    return {"id": row.id, "title": row.title, "mode": row.mode, "rank_score": row.rank_score}


@app.post("/api/topics/{topic_id}/verify")
async def api_verify_topic(topic_id: int, db: Session = Depends(get_db)):
    rep = await verify_topic(db, topic_id)
    return {
        "topic_id": topic_id,
        "status": rep.status,
        "verified_claims": rep.verified_claims,
        "primary_sources": rep.primary_sources,
        "reviewer_notes": rep.reviewer_notes,
    }


# ---------- Projects, Scripts & Scene Tables ----------
@app.get("/api/projects")
def api_list_projects(db: Session = Depends(get_db)):
    projects = db.query(VideoProject).order_by(VideoProject.id.desc()).all()
    result = []
    for p in projects:
        scripts = [
            {
                "id": s.id,
                "format": s.format,
                "title": s.title,
                "scenes": s.scenes,
                "scene_count": len(s.scenes or []),
                "estimated_duration_sec": s.estimated_duration_sec,
                "estimated_cost_usd": s.estimated_cost_usd,
                "estimated_render_sec": s.estimated_render_sec,
                "approved": s.approved,
            }
            for s in p.scripts
        ]
        renders = [
            {
                "id": r.id,
                "format": r.format,
                "file_path": r.file_path,
                "media_url": _to_media_url(r.file_path),
                "duration_sec": r.duration_sec,
                "width": r.width,
                "height": r.height,
                "audio_sample_rate": r.audio_sample_rate,
                "audio_channels": r.audio_channels,
                "qc_passed": r.qc_passed,
                "qc_report": r.qc_report,
                "preview_frames": [_to_media_url(fp) for fp in (r.preview_frames or [])],
                "human_approved": r.human_approved,
            }
            for r in p.renders
        ]
        seo_items = [
            {
                "id": x.id,
                "format": x.format,
                "seo_title": x.seo_title,
                "description": x.description,
                "tags": x.tags,
                "hashtags": x.hashtags,
                "thumbnail_path": x.thumbnail_path,
                "thumbnail_url": _to_media_url(x.thumbnail_path),
                "thumbnail_headline": x.thumbnail_headline,
                "thumbnail_subtext": x.thumbnail_subtext,
            }
            for x in p.seo_items
        ]
        result.append({
            "id": p.id,
            "topic_id": p.topic_id,
            "title": p.title,
            "language": p.language,
            "voice_provider": p.voice_provider,
            "voice_id": p.voice_id,
            "status": p.status,
            "created_at": p.created_at.isoformat() if p.created_at else "",
            "scripts": scripts,
            "renders": renders,
            "seo_items": seo_items,
        })
    return result


@app.post("/api/projects/generate-scripts")
def api_generate_scripts(payload: ScriptCreateRequest, db: Session = Depends(get_db)):
    res = generate_project_scripts(db, payload.topic_id, payload.language, payload.voice_id)
    return {
        "project_id": res["project"].id,
        "short_script_id": res["short_script"].id,
        "long_script_id": res["long_script"].id,
    }


@app.put("/api/scripts/{script_id}/scenes")
def api_update_scenes(script_id: int, payload: SceneUpdateRequest, db: Session = Depends(get_db)):
    sv = db.query(ScriptVersion).filter(ScriptVersion.id == script_id).first()
    if not sv:
        raise HTTPException(status_code=404, detail="Script not found")
    proj = db.query(VideoProject).filter(VideoProject.id == sv.project_id).first()
    dur = _assign_timestamps(payload.scenes, proj.language if proj else "te")
    sv.scenes = payload.scenes
    sv.estimated_duration_sec = dur
    sv.full_script = "\n\n".join(f"[{s['time_range']}] ({s.get('chapter','')}) {s['narration']}" for s in payload.scenes)
    db.commit()
    return {"ok": True, "estimated_duration_sec": dur, "scene_count": len(payload.scenes)}


@app.post("/api/scripts/{script_id}/approve")
def api_approve_script(script_id: int, db: Session = Depends(get_db)):
    sv = db.query(ScriptVersion).filter(ScriptVersion.id == script_id).first()
    if not sv:
        raise HTTPException(status_code=404, detail="Script not found")
    sv.approved = True
    sv.approved_at = datetime.now(timezone.utc)
    proj = db.query(VideoProject).filter(VideoProject.id == sv.project_id).first()
    if proj and proj.status == "script_ready":
        proj.status = "script_approved"
    db.commit()
    return {"ok": True, "script_id": script_id, "approved": True}


# ---------- Voice Studio ----------
@app.get("/api/voices")
def api_voices():
    return get_voice_catalog()


def _save_env_key(key_name: str, key_value: str) -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    updated = False
    new_lines = []
    for line in lines:
        if line.startswith(f"{key_name}="):
            new_lines.append(f"{key_name}={key_value}")
            updated = True
        else:
            new_lines.append(line)
    if not updated:
        new_lines.append(f"{key_name}={key_value}")
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


@app.get("/api/voices/sarvam/status")
def api_sarvam_status(db: Session = Depends(get_db)):
    cfg = db.query(ChannelSettings).first()
    return {
        "configured": bool((settings.SARVAM_API_KEY or "").strip()),
        "active": bool(cfg and cfg.voice_provider == "sarvam_ai"),
        "paid_api_approved": bool(cfg and cfg.paid_api_approved),
        "model": "bulbul:v3",
        "speaker": cfg.voice_id if (cfg and cfg.voice_provider == "sarvam_ai") else "shubh",
    }


@app.post("/api/voices/sarvam/connect")
def api_sarvam_connect(payload: SarvamConnectRequest, db: Session = Depends(get_db)):
    key = payload.api_key.strip()
    if key:
        _save_env_key("SARVAM_API_KEY", key)
        settings.SARVAM_API_KEY = key
    if not (settings.SARVAM_API_KEY or "").strip():
        raise HTTPException(status_code=400, detail="Please enter your Sarvam AI API subscription key.")

    cfg = db.query(ChannelSettings).first()
    if cfg and payload.activate_now:
        if not payload.approve_paid_credits:
            raise HTTPException(status_code=403, detail="Explicit approval is required before activating paid Sarvam AI voice credits.")
        cfg.voice_provider = "sarvam_ai"
        cfg.voice_id = payload.speaker or "shubh"
        cfg.paid_api_approved = True
        db.commit()
    return {
        "ok": True,
        "configured": True,
        "active": bool(cfg and cfg.voice_provider == "sarvam_ai"),
        "speaker": cfg.voice_id if cfg else payload.speaker,
        "model": "bulbul:v3",
    }


@app.post("/api/voices/sarvam/test")
async def api_sarvam_test(db: Session = Depends(get_db)):
    cfg = db.query(ChannelSettings).first()
    if not (settings.SARVAM_API_KEY or "").strip():
        raise HTTPException(status_code=400, detail="Sarvam AI key not configured yet.")
    if not (cfg and cfg.paid_api_approved):
        raise HTTPException(status_code=403, detail="Approve Sarvam AI paid credits first.")

    lang = cfg.default_language if cfg else "te"
    speaker = cfg.voice_id if (cfg and cfg.voice_provider == "sarvam_ai") else "shubh"
    sample_text = (
        "నమస్కారం! సర్వం ఏఐ వాయిస్ ఇంజిన్ విజయవంతంగా కనెక్ట్ అయింది."
        if lang == "te"
        else ("नमस्ते! सर्वम एआई वॉइस इंजन सफलतापूर्वक जुड़ गया है।" if lang == "hi" else "Hello! Sarvam AI voice engine is now connected.")
    )
    out_wav = STORAGE_ROOT / "voices" / "sarvam_test_preview.wav"
    dur = await synthesize_sarvam_tts(sample_text, out_wav, speaker=speaker, language=lang)
    return {"ok": True, "duration_sec": dur, "audio_url": _to_media_url(str(out_wav)), "speaker": speaker}


@app.post("/api/voices/upload-sample")
async def api_upload_voice_sample(file: UploadFile = File(...), db: Session = Depends(get_db)):
    ext = Path(file.filename or "sample.wav").suffix or ".wav"
    dest = STORAGE_ROOT / "voices" / f"my_voice_sample{ext}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    dest.write_bytes(content)
    cfg = db.query(ChannelSettings).first()
    if cfg:
        cfg.cloned_voice_path = str(dest)
        db.commit()
    return {"ok": True, "saved_path": str(dest), "audio_url": _to_media_url(str(dest))}


@app.post("/api/voices/colab-hf/connect")
def api_connect_colab_hf(payload: ColabHFConnectRequest, db: Session = Depends(get_db)):
    url = payload.endpoint_url.strip().rstrip("/")
    if not url.startswith("http"):
        raise HTTPException(status_code=400, detail="Please enter a valid https:// Colab or Hugging Face URL.")
    _save_env_key("COLAB_VOICE_URL", url)
    settings.COLAB_VOICE_URL = url
    if payload.hf_token.strip():
        _save_env_key("HF_TOKEN", payload.hf_token.strip())
        settings.HF_TOKEN = payload.hf_token.strip()

    cfg = db.query(ChannelSettings).first()
    if cfg and payload.activate_now:
        cfg.voice_provider = "colab_hf_clone"
        cfg.voice_id = "my_colab_hf_cloned_voice"
        db.commit()
    return {"ok": True, "voice_provider": "colab_hf_clone", "endpoint_url": url}


@app.post("/api/voices/colab-hf/test")
async def api_test_colab_hf(db: Session = Depends(get_db)):
    cfg = db.query(ChannelSettings).first()
    lang = cfg.default_language if cfg else "te"
    sample_text = (
        "నమస్కారం! హగ్గింగ్ ఫేస్ మరియు గూగుల్ కోలాబ్ ద్వారా నా సొంత వాయిస్ కనెక్ట్ అయింది."
        if lang == "te"
        else "Hello! My free Hugging Face and Google Colab cloned voice is now connected."
    )
    ref_path = Path(cfg.cloned_voice_path) if (cfg and cfg.cloned_voice_path) else None
    out_wav = STORAGE_ROOT / "voices" / "colab_hf_cloned_preview.wav"
    dur = await synthesize_colab_hf_tts(sample_text, out_wav, language=lang, reference_audio_path=ref_path)
    return {"ok": True, "duration_sec": dur, "audio_url": _to_media_url(str(out_wav))}


@app.post("/api/voices/elevenlabs/clone")
async def api_clone_elevenlabs_voice(payload: ElevenLabsCloneRequest, db: Session = Depends(get_db)):
    if not payload.approve_paid_credits:
        raise HTTPException(status_code=403, detail="Explicit approval is required before using ElevenLabs credits.")
    key = payload.api_key.strip()
    if key:
        _save_env_key("ELEVENLABS_API_KEY", key)
        settings.ELEVENLABS_API_KEY = key
    if not (settings.ELEVENLABS_API_KEY or "").strip():
        raise HTTPException(status_code=400, detail="Please enter your ElevenLabs API key.")

    cfg = db.query(ChannelSettings).first()
    if not cfg or not cfg.cloned_voice_path or not Path(cfg.cloned_voice_path).exists():
        raise HTTPException(status_code=400, detail="Upload your 30-60s voice sample first (Step 1).")

    cloned_id = await enroll_elevenlabs_voice_clone(
        sample_path=Path(cfg.cloned_voice_path),
        voice_name=payload.voice_name or f"{cfg.channel_name}Narrator",
        api_key=settings.ELEVENLABS_API_KEY,
    )
    cfg.voice_provider = "elevenlabs"
    cfg.voice_id = cloned_id
    cfg.paid_api_approved = True
    db.commit()
    return {"ok": True, "voice_provider": "elevenlabs", "cloned_voice_id": cloned_id}


@app.post("/api/voices/elevenlabs/test")
async def api_test_elevenlabs_voice(db: Session = Depends(get_db)):
    cfg = db.query(ChannelSettings).first()
    if not cfg or cfg.voice_provider != "elevenlabs" or not cfg.voice_id:
        raise HTTPException(status_code=400, detail="Clone and activate your ElevenLabs voice first.")
    lang = cfg.default_language or "te"
    sample_text = (
        "నమస్కారం! ఇది నా సొంత క్లోన్ చేసిన వాయిస్. ఇకపై ప్రతి వీడియో ఇదే స్వరంతో వస్తుంది."
        if lang == "te"
        else "Hello! This is my permanently cloned channel narrator voice."
    )
    out_wav = STORAGE_ROOT / "voices" / "my_cloned_voice_preview.wav"
    dur = await synthesize_elevenlabs_tts(sample_text, out_wav, voice_id=cfg.voice_id)
    return {"ok": True, "duration_sec": dur, "audio_url": _to_media_url(str(out_wav)), "voice_id": cfg.voice_id}


# ---------- Faceless Video Rendering & QC ----------
@app.post("/api/projects/{project_id}/render")
async def api_render_video(project_id: int, payload: RenderRequest, db: Session = Depends(get_db)):
    artifact = await render_project_video(db, project_id, payload.format, payload.only_scene_indices)
    return {
        "render_id": artifact.id,
        "format": artifact.format,
        "file_path": artifact.file_path,
        "media_url": _to_media_url(artifact.file_path),
        "duration_sec": artifact.duration_sec,
        "qc_passed": artifact.qc_passed,
        "qc_report": artifact.qc_report,
        "preview_frames": [_to_media_url(p) for p in (artifact.preview_frames or [])],
    }


@app.post("/api/renders/{render_id}/approve")
async def api_approve_render(
    render_id: int,
    payload: Optional[ApproveRenderRequest] = None,
    db: Session = Depends(get_db),
):
    r = db.query(RenderArtifact).filter(RenderArtifact.id == render_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Render not found")
    r.human_approved = True
    proj = db.query(VideoProject).filter(VideoProject.id == r.project_id).first()
    if proj:
        proj.status = "approved"
    db.commit()

    req = payload or ApproveRenderRequest()
    upload_result = None
    if req.auto_upload_to_youtube:
        # Ensure SEO metadata & 1280x720 faceless thumbnail exist before direct upload
        existing_seo = (
            db.query(SeoThumbnail)
            .filter(SeoThumbnail.project_id == r.project_id, SeoThumbnail.format == r.format)
            .order_by(SeoThumbnail.id.desc())
            .first()
        )
        if not existing_seo:
            await generate_seo_and_thumbnail(db, r.project_id, r.format)

        up = upload_approved_video(
            db,
            project_id=r.project_id,
            fmt=r.format,
            privacy_status=req.privacy_status,
            scheduled_at=req.scheduled_at,
            human_approved=True,
        )
        upload_result = {
            "upload_id": up.id,
            "status": up.status,
            "privacy_status": up.privacy_status,
            "youtube_video_id": up.youtube_video_id,
            "youtube_url": f"https://youtu.be/{up.youtube_video_id}" if up.youtube_video_id else None,
            "error_message": up.error_message,
        }

    return {
        "ok": True,
        "render_id": render_id,
        "human_approved": True,
        "direct_upload": upload_result,
    }


# ---------- SEO & Faceless Thumbnail ----------
@app.post("/api/projects/{project_id}/seo-thumbnail")
async def api_generate_seo_thumb(project_id: int, payload: ThumbnailRequest, db: Session = Depends(get_db)):
    rec = await generate_seo_and_thumbnail(db, project_id, payload.format, payload.custom_headline, payload.custom_subtext)
    return {
        "id": rec.id,
        "seo_title": rec.seo_title,
        "description": rec.description,
        "tags": rec.tags,
        "hashtags": rec.hashtags,
        "thumbnail_path": rec.thumbnail_path,
        "thumbnail_url": _to_media_url(rec.thumbnail_path),
    }


# ---------- YouTube OAuth & Approval-Gated Uploads ----------
@app.get("/api/youtube/status")
def api_youtube_status(db: Session = Depends(get_db)):
    return get_oauth_status(db)


@app.get("/api/youtube/oauth/start")
def api_youtube_oauth_start():
    try:
        return {"auth_url": create_oauth_authorization_url()}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/youtube/oauth/callback", response_class=HTMLResponse)
@app.get("/api/youtube/oauth2callback", response_class=HTMLResponse)
def api_youtube_oauth_callback(code: str = Query(...), state: str = Query(""), db: Session = Depends(get_db)):
    info = complete_oauth_callback(db, code, state)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>YouTube Connected</title>
<meta http-equiv="refresh" content="2;url=https://faceless-channel.web.app" />
</head>
<body style="background:#07090D;color:#F8FAFC;font-family:'Segoe UI',sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;text-align:center;">
  <div style="border:2px solid #38BDF8;padding:36px;border-radius:16px;background:#08182C;">
    <h1 style="color:#FACC15;">YouTube Channel Connected!</h1>
    <p>Channel: <strong>{info.get('channel_title','')}</strong> ({info.get('channel_id','')})</p>
    <p style="color:#94A3B8;">Redirecting back to Faceless Channel Control Center...</p>
  </div>
</body></html>"""


@app.post("/api/projects/{project_id}/upload")
def api_upload_youtube(project_id: int, payload: UploadRequest, db: Session = Depends(get_db)):
    try:
        row = upload_approved_video(
            db, project_id, payload.format, payload.privacy_status, payload.scheduled_at, payload.human_approved
        )
        return {
            "upload_id": row.id,
            "status": row.status,
            "youtube_video_id": row.youtube_video_id,
            "error_message": row.error_message,
        }
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------- Comments Agent ----------
@app.get("/api/comments")
def api_list_comments(db: Session = Depends(get_db)):
    rows = db.query(CommentRecord).order_by(CommentRecord.id.desc()).limit(100).all()
    return [
        {
            "id": c.id,
            "youtube_comment_id": c.youtube_comment_id,
            "youtube_video_id": c.youtube_video_id,
            "author_name": c.author_name,
            "original_text": c.original_text,
            "detected_language": c.detected_language,
            "translated_text": c.translated_text,
            "category": c.category,
            "drafted_reply": c.drafted_reply,
            "status": c.status,
        }
        for c in rows
    ]


@app.post("/api/comments/sync")
def api_sync_comments(payload: CommentSyncRequest, db: Session = Depends(get_db)):
    rows = ingest_or_sync_comments(db, payload.video_id, payload.sample_comment, payload.author)
    return {"processed": len(rows)}


@app.post("/api/comments/{comment_id}/approve")
def api_approve_comment(comment_id: int, payload: CommentApproveRequest, db: Session = Depends(get_db)):
    rec = approve_and_post_reply(db, comment_id, payload.edited_reply)
    return {"id": rec.id, "status": rec.status, "drafted_reply": rec.drafted_reply}


# ---------- Analytics ----------
@app.get("/api/analytics")
def api_list_analytics(db: Session = Depends(get_db)):
    rows = db.query(AnalyticsSnapshot).order_by(AnalyticsSnapshot.id.desc()).limit(12).all()
    return [
        {
            "id": a.id,
            "period_start": a.period_start,
            "period_end": a.period_end,
            "views": a.views,
            "watch_time_hours": a.watch_time_hours,
            "subscribers_gained": a.subscribers_gained,
            "avg_view_duration_sec": a.avg_view_duration_sec,
            "summary_text": a.summary_text,
        }
        for a in rows
    ]


@app.post("/api/analytics/generate")
def api_generate_analytics(db: Session = Depends(get_db)):
    snap = generate_weekly_analytics(db)
    return {"id": snap.id, "summary_text": snap.summary_text}
