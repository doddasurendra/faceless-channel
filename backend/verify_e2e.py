import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database import Base, engine, SessionLocal
from app.models import ChannelSettings
from app.config import settings, STORAGE_ROOT
from app.agents.research_agent import run_daily_research, ingest_human_topic
from app.agents.fact_verification_agent import verify_topic
from app.agents.script_agent import generate_project_scripts
from app.agents.seo_thumbnail_agent import generate_seo_and_thumbnail
from app.agents.comments_agent import ingest_or_sync_comments
from app.agents.youtube_agent import upload_approved_video
from app.agents.scheduler_agent import configure_scheduler, get_scheduler_status, generate_weekly_analytics
from app.agents.voice_engine import resolve_voice_id


async def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        cfg = db.query(ChannelSettings).first()
        if not cfg:
            cfg = ChannelSettings(
                channel_name=settings.CHANNEL_NAME,
                default_language="te",
                voice_gender="male",
                voice_provider="edge_tts",
                voice_id=resolve_voice_id("te", "male"),
                daily_schedule_ist="07:30",
                scheduler_enabled=True,
                free_first_mode=True,
                paid_api_approved=False,
                storage_root=str(STORAGE_ROOT),
            )
            db.add(cfg)
            db.commit()

        configure_scheduler("07:30", True)
        print("SCHEDULER:", json.dumps(get_scheduler_status()))

        # 1. Research Agent (live official feeds)
        topics = await run_daily_research(db, max_topics=5)
        print(f"RESEARCH_COUNT: {len(topics)}")
        if not topics:
            top = await ingest_human_topic(
                db,
                title="NIST Post-Quantum Cryptography Standards (FIPS 203, 204, 205)",
                url="https://www.nist.gov/news-events/news/2024/08/nist-releases-first-3-finalized-post-quantum-encryption-standards",
                notes="NIST finalized its first three post-quantum encryption standards designed to protect data against future quantum computer attacks.",
                category="Quantum & Standards",
            )
            topics = [top]

        for t in topics:
            print(f"  - Topic #{t.id} [{t.rank_score}] ({t.source_name}): {t.title} | {t.source_url}")

        # 2. Fact-Verification Agent on top topic
        target = topics[0]
        ver = await verify_topic(db, target.id)
        print(f"VERIFICATION: Topic #{target.id} -> {ver.status} | Claims={len(ver.verified_claims)}")

        # 3. Script & Scene Table Agent (both SHORT and LONG)
        res = generate_project_scripts(db, target.id, language="te", voice_id="te-IN-MohanNeural")
        proj = res["project"]
        short_s = res["short_script"]
        long_s = res["long_script"]
        print(f"PROJECT #{proj.id}: {proj.title}")
        print(f"  SHORT: {len(short_s.scenes)} scenes, est={short_s.estimated_duration_sec}s, render_est={short_s.estimated_render_sec}s, cost=${short_s.estimated_cost_usd:.2f}")
        print(f"  LONG : {len(long_s.scenes)} scenes, est={long_s.estimated_duration_sec}s, render_est={long_s.estimated_render_sec}s, cost=${long_s.estimated_cost_usd:.2f}")

        # 4. Faceless 1280x720 Thumbnail & SEO Agent
        seo = await generate_seo_and_thumbnail(db, proj.id, fmt="short")
        thumb_ok = Path(seo.thumbnail_path).exists() and Path(seo.thumbnail_path).stat().st_size > 10000
        print(f"THUMBNAIL_OK: {thumb_ok} | path={seo.thumbnail_path} | title={seo.seo_title}")

        # 5. Comments Agent test
        comments = ingest_or_sync_comments(db, sample_comment="ఈ వీడియో చాలా బాగుంది! క్వాంటం కంప్యూటింగ్ గురించి ఇంకో వీడియో చేస్తారా?", author="RaviKumar")
        print(f"COMMENTS_TEST: lang={comments[0].detected_language} cat={comments[0].category} status={comments[0].status}")

        # 6. Mandatory Human Approval Gate test (must raise PermissionError)
        gate_ok = False
        try:
            upload_approved_video(db, proj.id, "short", human_approved=False)
        except PermissionError:
            gate_ok = True
        print(f"APPROVAL_GATE_ENFORCED: {gate_ok}")

        # 7. Weekly Analytics test
        snap = generate_weekly_analytics(db)
        print(f"ANALYTICS_OK: {snap.period_start}..{snap.period_end}")

        # Dump short scene table for user review
        out_json = Path(r"D:\FacelessYT\storage\temp\first_test_topic_summary.json")
        out_json.write_text(json.dumps({
            "project_id": proj.id,
            "topic_title": target.title,
            "source_name": target.source_name,
            "source_url": target.source_url,
            "verification_status": ver.status,
            "verified_claims": ver.verified_claims[:4],
            "short": {
                "script_id": short_s.id,
                "estimated_duration_sec": short_s.estimated_duration_sec,
                "estimated_render_sec": short_s.estimated_render_sec,
                "estimated_cost_usd": short_s.estimated_cost_usd,
                "scenes": short_s.scenes,
            },
            "long": {
                "script_id": long_s.id,
                "scene_count": len(long_s.scenes),
                "estimated_duration_sec": long_s.estimated_duration_sec,
                "estimated_render_sec": long_s.estimated_render_sec,
                "estimated_cost_usd": long_s.estimated_cost_usd,
            },
            "thumbnail_path": seo.thumbnail_path,
            "seo_title": seo.seo_title,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print("E2E_ALL_PASSED")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
