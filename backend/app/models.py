from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class ChannelSettings(Base):
    __tablename__ = "channel_settings"

    id = Column(Integer, primary_key=True, index=True)
    channel_name = Column(String(120), default="SurendraTechVerse", nullable=False)
    default_language = Column(String(16), default="te", nullable=False)
    voice_gender = Column(String(16), default="male", nullable=False)
    voice_provider = Column(String(32), default="edge_tts", nullable=False)
    voice_id = Column(String(64), default="te-IN-MohanNeural", nullable=False)
    cloned_voice_path = Column(String(512), nullable=True)
    daily_schedule_ist = Column(String(16), default="07:30", nullable=False)
    scheduler_enabled = Column(Boolean, default=True, nullable=False)
    free_first_mode = Column(Boolean, default=True, nullable=False)
    paid_api_approved = Column(Boolean, default=False, nullable=False)
    storage_root = Column(String(512), nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class TopicCandidate(Base):
    __tablename__ = "topic_candidates"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(300), nullable=False)
    summary = Column(Text, default="")
    category = Column(String(64), default="AI & Tech")
    source_name = Column(String(120), default="Official Source")
    source_url = Column(String(1024), default="")
    published_at = Column(String(64), default="")
    mode = Column(String(16), default="agent")  # agent | human
    raw_notes = Column(Text, default="")
    rank_score = Column(Float, default=80.0)
    reason = Column(Text, default="")
    status = Column(String(32), default="new")  # new | VERIFIED | NEEDS_REVIEW | REJECTED | selected
    created_at = Column(DateTime, default=utcnow)

    verifications = relationship("VerificationReport", back_populates="topic", cascade="all, delete-orphan")
    projects = relationship("VideoProject", back_populates="topic", cascade="all, delete-orphan")


class VerificationReport(Base):
    __tablename__ = "verification_reports"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topic_candidates.id"), nullable=False, index=True)
    status = Column(String(32), nullable=False)  # VERIFIED | NEEDS_REVIEW | REJECTED
    verified_claims = Column(JSON, default=list)
    primary_sources = Column(JSON, default=list)
    illustrative_labels = Column(JSON, default=list)
    reviewer_notes = Column(Text, default="")
    checked_at = Column(DateTime, default=utcnow)

    topic = relationship("TopicCandidate", back_populates="verifications")


class VideoProject(Base):
    __tablename__ = "video_projects"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topic_candidates.id"), nullable=True, index=True)
    title = Column(String(300), nullable=False)
    language = Column(String(16), default="te", nullable=False)
    voice_provider = Column(String(32), default="edge_tts", nullable=False)
    voice_id = Column(String(64), default="te-IN-MohanNeural", nullable=False)
    status = Column(String(32), default="draft")  # draft | script_ready | script_approved | rendering | qc_passed | approved | uploaded
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    topic = relationship("TopicCandidate", back_populates="projects")
    scripts = relationship("ScriptVersion", back_populates="project", cascade="all, delete-orphan")
    renders = relationship("RenderArtifact", back_populates="project", cascade="all, delete-orphan")
    seo_items = relationship("SeoThumbnail", back_populates="project", cascade="all, delete-orphan")
    uploads = relationship("YouTubeUpload", back_populates="project", cascade="all, delete-orphan")


class ScriptVersion(Base):
    __tablename__ = "script_versions"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("video_projects.id"), nullable=False, index=True)
    format = Column(String(16), nullable=False)  # short | long
    title = Column(String(300), nullable=False)
    full_script = Column(Text, default="")
    scenes = Column(JSON, default=list)  # list of scene dicts
    estimated_duration_sec = Column(Float, default=0.0)
    estimated_cost_usd = Column(Float, default=0.0)
    estimated_render_sec = Column(Float, default=0.0)
    approved = Column(Boolean, default=False)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    project = relationship("VideoProject", back_populates="scripts")


class RenderArtifact(Base):
    __tablename__ = "render_artifacts"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("video_projects.id"), nullable=False, index=True)
    format = Column(String(16), nullable=False)  # short | long
    file_path = Column(String(1024), nullable=False)
    duration_sec = Column(Float, default=0.0)
    width = Column(Integer, default=1080)
    height = Column(Integer, default=1920)
    audio_sample_rate = Column(Integer, default=48000)
    audio_channels = Column(Integer, default=2)
    audio_lufs = Column(Float, default=-14.0)
    qc_passed = Column(Boolean, default=False)
    qc_report = Column(JSON, default=dict)
    preview_frames = Column(JSON, default=list)
    subtitle_overlap_ok = Column(Boolean, default=True)
    human_approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    project = relationship("VideoProject", back_populates="renders")


class SeoThumbnail(Base):
    __tablename__ = "seo_thumbnails"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("video_projects.id"), nullable=False, index=True)
    format = Column(String(16), default="long")
    seo_title = Column(String(120), default="")
    description = Column(Text, default="")
    tags = Column(JSON, default=list)
    hashtags = Column(JSON, default=list)
    thumbnail_path = Column(String(1024), default="")
    thumbnail_headline = Column(String(160), default="")
    thumbnail_subtext = Column(String(160), default="")
    created_at = Column(DateTime, default=utcnow)

    project = relationship("VideoProject", back_populates="seo_items")


class YouTubeCredential(Base):
    __tablename__ = "youtube_credentials"

    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(String(128), default="")
    channel_title = Column(String(200), default="")
    encrypted_token = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class YouTubeUpload(Base):
    __tablename__ = "youtube_uploads"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("video_projects.id"), nullable=False, index=True)
    format = Column(String(16), default="short")
    privacy_status = Column(String(32), default="private")  # private | unlisted | public
    scheduled_at = Column(String(64), nullable=True)
    human_approved = Column(Boolean, default=False)
    youtube_video_id = Column(String(64), nullable=True)
    status = Column(String(32), default="queued")  # queued | uploading | uploaded | failed
    error_message = Column(Text, default="")
    uploaded_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    project = relationship("VideoProject", back_populates="uploads")


class CommentRecord(Base):
    __tablename__ = "comment_records"

    id = Column(Integer, primary_key=True, index=True)
    youtube_comment_id = Column(String(128), unique=True, index=True)
    youtube_video_id = Column(String(64), default="")
    author_name = Column(String(120), default="Viewer")
    original_text = Column(Text, nullable=False)
    detected_language = Column(String(32), default="en")
    translated_text = Column(Text, default="")
    category = Column(String(32), default="question")  # question | feedback | spam
    drafted_reply = Column(Text, default="")
    status = Column(String(32), default="pending")  # pending | approved | posted | ignored
    posted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class AgentRunLog(Base):
    __tablename__ = "agent_run_logs"

    id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String(80), nullable=False, index=True)
    action = Column(String(120), nullable=False)
    status = Column(String(32), default="success")  # running | success | failed
    input_summary = Column(Text, default="")
    output_summary = Column(Text, default="")
    cost_usd = Column(Float, default=0.0)
    duration_ms = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)


class AnalyticsSnapshot(Base):
    __tablename__ = "analytics_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    period_start = Column(String(32), nullable=False)
    period_end = Column(String(32), nullable=False)
    views = Column(Integer, default=0)
    watch_time_hours = Column(Float, default=0.0)
    subscribers_gained = Column(Integer, default=0)
    avg_view_duration_sec = Column(Float, default=0.0)
    top_videos = Column(JSON, default=list)
    summary_text = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
