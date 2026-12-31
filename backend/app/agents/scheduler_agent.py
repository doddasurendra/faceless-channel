import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ChannelSettings, VideoProject, RenderArtifact, YouTubeUpload, AnalyticsSnapshot
from app.services.logger import track_agent_run
from app.agents.research_agent import run_daily_research
from app.agents.fact_verification_agent import verify_topic
from app.agents.script_agent import generate_project_scripts

IST = ZoneInfo("Asia/Kolkata")
scheduler = BackgroundScheduler(timezone=IST)


def _run_daily_pipeline_job():
    """
    Daily IST Automation: Research -> Verify -> Script & Scene Table -> Queue for Human Approval.
    NEVER auto-uploads or spends paid credits.
    """
    db: Session = SessionLocal()
    try:
        with track_agent_run(db, "DailySchedulerAgent", "daily_ist_pipeline", "Scheduled IST automation run") as run:
            topics = asyncio.run(run_daily_research(db, max_topics=5))
            if not topics:
                run["output_summary"] = "No fresh topics fetched from official feeds."
                return
            top = topics[0]
            rep = asyncio.run(verify_topic(db, top.id))
            if rep.status in ("VERIFIED", "NEEDS_REVIEW"):
                res = generate_project_scripts(db, top.id)
                run["output_summary"] = (
                    f"Queued project #{res['project'].id} ({top.title[:60]}) for human script approval. "
                    f"Verification={rep.status}."
                )
            else:
                run["output_summary"] = f"Top topic #{top.id} was {rep.status}; waiting for human selection."
    finally:
        db.close()


def generate_weekly_analytics(db: Session) -> AnalyticsSnapshot:
    now = datetime.now(IST)
    start = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    end = now.strftime("%Y-%m-%d")
    with track_agent_run(db, "AnalyticsAgent", "weekly_report", f"{start} to {end}") as run:
        total_projects = db.query(VideoProject).count()
        qc_passed = db.query(RenderArtifact).filter(RenderArtifact.qc_passed == True).count()
        uploaded = db.query(YouTubeUpload).filter(YouTubeUpload.status == "uploaded").count()

        snap = AnalyticsSnapshot(
            period_start=start,
            period_end=end,
            views=0,
            watch_time_hours=0.0,
            subscribers_gained=0,
            avg_view_duration_sec=0.0,
            top_videos=[],
            summary_text=(
                f"Weekly Pipeline Summary ({start} to {end}): {total_projects} total projects, "
                f"{qc_passed} QC-passed renders, {uploaded} YouTube uploads. "
                "Connect YouTube OAuth 2.0 to pull live watch-time & subscriber metrics."
            ),
        )
        db.add(snap)
        db.commit()
        db.refresh(snap)
        run["output_summary"] = snap.summary_text
        return snap


def configure_scheduler(schedule_ist: str = "07:30", enabled: bool = True):
    hour, minute = 7, 30
    try:
        parts = schedule_ist.strip().split(":")
        hour, minute = int(parts[0]), int(parts[1])
    except Exception:
        pass

    if not scheduler.running:
        scheduler.start()

    if scheduler.get_job("daily_ist_automation"):
        scheduler.remove_job("daily_ist_automation")

    if enabled:
        scheduler.add_job(
            _run_daily_pipeline_job,
            trigger=CronTrigger(hour=hour, minute=minute, timezone=IST),
            id="daily_ist_automation",
            replace_existing=True,
            misfire_grace_time=3600,  # 1-hour misfire catch-up
            coalesce=True,
        )


def get_scheduler_status() -> dict:
    job = scheduler.get_job("daily_ist_automation") if scheduler.running else None
    return {
        "running": scheduler.running,
        "timezone": "Asia/Kolkata (IST)",
        "next_run_ist": job.next_run_time.isoformat() if (job and job.next_run_time) else None,
        "misfire_catchup_sec": 3600,
    }
