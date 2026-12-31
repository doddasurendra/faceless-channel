import html
from pathlib import Path
from typing import Dict, Optional
from sqlalchemy.orm import Session

from app.models import VideoProject, TopicCandidate, ScriptVersion, SeoThumbnail, ChannelSettings
from app.services.storage import exports_dir
from app.services.logger import track_agent_run
from app.agents.visual_renderer import render_html_frames


def _build_thumbnail_html(headline: str, subtext: str, channel_name: str, badge: str) -> str:
    h = html.escape(headline)
    s = html.escape(subtext)
    ch = html.escape(channel_name)
    b = html.escape(badge)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1280px; height: 720px; overflow: hidden;
    font-family: 'Nirmala UI', 'Noto Sans Telugu', 'Noto Sans Devanagari', 'Segoe UI', sans-serif;
    background: radial-gradient(circle at 80% 30%, #103766 0%, #08182C 52%, #07090D 100%);
    color: #FFFFFF; position: relative;
  }}
  .grid {{
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(56,189,248,0.09) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56,189,248,0.09) 1px, transparent 1px);
    background-size: 48px 48px;
  }}
  .content {{
    position: relative; z-index: 2; height: 100%;
    display: flex; align-items: center; justify-content: space-between;
    padding: 58px 66px; gap: 40px;
  }}
  .left {{ flex: 1.35; display: flex; flex-direction: column; gap: 24px; }}
  .badge {{
    display: inline-block; align-self: flex-start;
    background: #FACC15; color: #07090D;
    padding: 10px 24px; border-radius: 10px;
    font-size: 24px; font-weight: 900; letter-spacing: 1.8px;
  }}
  h1 {{
    font-size: 66px; line-height: 1.15; font-weight: 900;
    color: #FFFFFF;
    text-shadow: 0 8px 28px rgba(0,0,0,0.85);
  }}
  .sub {{
    font-size: 30px; font-weight: 700; color: #38BDF8;
    border-left: 6px solid #F0C75E; padding-left: 18px;
  }}
  .brand {{
    margin-top: 8px; font-size: 22px; font-weight: 800; color: #F0C75E; letter-spacing: 1.5px;
  }}
  .right {{
    flex: 0.85; display: flex; align-items: center; justify-content: center;
  }}
  .emblem {{
    width: 390px; height: 390px; border-radius: 36px;
    background: linear-gradient(145deg, rgba(56,189,248,0.16), rgba(240,199,94,0.12));
    border: 3px solid rgba(240,199,94,0.65);
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 0 80px rgba(56,189,248,0.28);
  }}
</style>
</head>
<body>
  <div class="grid"></div>
  <div class="content">
    <div class="left">
      <div class="badge">{b}</div>
      <h1>{h}</h1>
      <div class="sub">{s}</div>
      <div class="brand">{ch} • 100% VERIFIED TECH</div>
    </div>
    <div class="right">
      <div class="emblem">
        <svg width="280" height="280" viewBox="0 0 280 280" fill="none" xmlns="http://www.w3.org/2000/svg">
          <circle cx="140" cy="140" r="112" stroke="#38BDF8" stroke-width="5" stroke-dasharray="14 10"/>
          <circle cx="140" cy="140" r="76" stroke="#F0C75E" stroke-width="6"/>
          <polygon points="140,42 224,90 224,190 140,238 56,190 56,90" stroke="#FACC15" stroke-width="4" fill="rgba(56,189,248,0.12)"/>
          <circle cx="140" cy="140" r="24" fill="#FACC15"/>
          <circle cx="140" cy="42" r="10" fill="#38BDF8"/>
          <circle cx="224" cy="90" r="10" fill="#38BDF8"/>
          <circle cx="224" cy="190" r="10" fill="#38BDF8"/>
          <circle cx="140" cy="238" r="10" fill="#38BDF8"/>
          <circle cx="56" cy="190" r="10" fill="#38BDF8"/>
          <circle cx="56" cy="90" r="10" fill="#38BDF8"/>
        </svg>
      </div>
    </div>
  </div>
</body>
</html>"""


def _clean_headline(text: str, max_len: int = 58) -> str:
    text = text.strip()
    if len(text) <= max_len:
        return text
    cut = text[:max_len].rsplit(" ", 1)[0].strip()
    return cut or text[:max_len]


async def generate_seo_and_thumbnail(
    db: Session,
    project_id: int,
    fmt: str = "long",
    custom_headline: Optional[str] = None,
    custom_subtext: Optional[str] = None,
) -> SeoThumbnail:
    project = db.query(VideoProject).filter(VideoProject.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found")

    topic = db.query(TopicCandidate).filter(TopicCandidate.id == project.topic_id).first() if project.topic_id else None
    cfg = db.query(ChannelSettings).first()
    channel_name = cfg.channel_name if cfg else "SurendraTechVerse"

    lang = project.language
    base_title = project.title.strip()
    source_name = topic.source_name if topic else "Official Source"
    source_url = topic.source_url if topic else ""

    with track_agent_run(db, "SeoThumbnailAgent", f"generate_{fmt}", f"project={project_id} lang={lang}") as run:
        if lang == "te":
            seo_title = (f"{base_title[:68]} | తెలుగులో పూర్తి వివరణ" if fmt == "long" else f"{base_title[:65]} #Shorts | తెలుగు")[:99]
            headline = custom_headline or _clean_headline(base_title, 58)
            subtext = custom_subtext or f"తెలుగులో సులభమైన వివరణ • {source_name}"
            badge = "TELUGU TECH EXPLAINER" if fmt == "long" else "TELUGU TECH SHORTS"
            hashtags = ["#TeluguTech", "#AIExplained", "#TechNewsTelugu", f"#{channel_name.replace(' ', '')}"]
        elif lang == "hi":
            seo_title = (f"{base_title[:68]} | हिंदी में पूरी जानकारी" if fmt == "long" else f"{base_title[:65]} #Shorts | हिंदी")[:99]
            headline = custom_headline or _clean_headline(base_title, 58)
            subtext = custom_subtext or f"आसान डायग्राम के साथ • {source_name}"
            badge = "HINDI TECH EXPLAINER" if fmt == "long" else "HINDI TECH SHORTS"
            hashtags = ["#HindiTech", "#AIExplained", "#TechNewsHindi", f"#{channel_name.replace(' ', '')}"]
        else:
            seo_title = (f"{base_title[:72]} | Visual Explainer" if fmt == "long" else f"{base_title[:68]} #Shorts")[:99]
            headline = custom_headline or _clean_headline(base_title, 58)
            subtext = custom_subtext or f"Step-by-Step Visual Breakdown • {source_name}"
            badge = "VERIFIED TECH EXPLAINER" if fmt == "long" else "TECH SHORTS"
            hashtags = ["#AIExplained", "#QuantumTech", "#TechNews", f"#{channel_name.replace(' ', '')}"]

        if fmt == "short":
            hashtags.append("#Shorts")

        chapters_text = ""
        if fmt == "long":
            chapters_text = (
                "\nChapters:\n"
                "0:00 Hook\n"
                "0:30 Story & Core Problem\n"
                "2:00 Concepts One-by-One\n"
                "7:30 Real Example & Aha! Twist\n"
                "9:00 Summary & Career Roadmap\n"
            )

        source_block = f"\nPrimary Verified Source:\n- {source_name}: {source_url}\n" if source_url else f"\nSource: {source_name}\n"
        description = (
            f"{seo_title}\n\n"
            f"100% Faceless visual breakdown by {channel_name}. Every technical claim is fact-checked against primary official documentation. "
            f"Illustrative analogies are clearly labeled.\n"
            f"{chapters_text}"
            f"{source_block}\n"
            f"{' '.join(hashtags)}"
        )

        tags = [
            channel_name, topic.category if topic else "AI & Tech",
            "AI", "Quantum Technology", "Tech Explainer", "Science", "Career Guide",
            "Telugu Tech" if lang == "te" else ("Hindi Tech" if lang == "hi" else "Tech Education"),
        ]

        thumb_path = exports_dir(project_id) / f"thumbnail_{fmt}_1280x720.png"
        thumb_html = _build_thumbnail_html(headline, subtext, channel_name, badge)
        await render_html_frames([{"output_path": str(thumb_path), "html": thumb_html}], 1280, 720)

        record = SeoThumbnail(
            project_id=project_id,
            format=fmt,
            seo_title=seo_title,
            description=description,
            tags=tags,
            hashtags=hashtags,
            thumbnail_path=str(thumb_path),
            thumbnail_headline=headline,
            thumbnail_subtext=subtext,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        run["output_summary"] = f"Generated {fmt.upper()} SEO metadata & 1280x720 faceless thumbnail at {thumb_path.name}"
        return record
