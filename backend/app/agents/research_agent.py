import re
from datetime import datetime, timezone
from typing import Dict, List, Optional
import feedparser
import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.models import TopicCandidate
from app.services.logger import track_agent_run

OFFICIAL_SOURCES = [
    {
        "name": "NIST Official News",
        "url": "https://www.nist.gov/news-events/news/rss.xml",
        "category": "Quantum & Standards",
        "authority": 96.0,
    },
    {
        "name": "Google DeepMind Blog",
        "url": "https://deepmind.google/blog/rss.xml",
        "category": "AI Research",
        "authority": 95.0,
    },
    {
        "name": "MIT News - AI",
        "url": "https://news.mit.edu/topic/mitartificial-intelligence2-rss.xml",
        "category": "Science & AI",
        "authority": 94.0,
    },
    {
        "name": "Google AI & Tech Blog",
        "url": "https://blog.google/technology/ai/rss/",
        "category": "AI & Software",
        "authority": 92.0,
    },
    {
        "name": "IBM Research Blog",
        "url": "https://research.ibm.com/blog/rss",
        "category": "Quantum & Enterprise AI",
        "authority": 93.0,
    },
    {
        "name": "arXiv CS.AI",
        "url": "https://export.arxiv.org/rss/cs.AI",
        "category": "AI Papers",
        "authority": 90.0,
    },
]

RELEVANCE_KEYWORDS = [
    "quantum", "ai", "agent", "model", "post-quantum", "cryptography", "chip",
    "processor", "neural", "science", "education", "career", "software",
    "algorithm", "robotics", "compute", "security", "research", "breakthrough",
    "standard", "open source", "llm", "reasoning", "semiconductor",
]


def _clean_html(text: str) -> str:
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


def _score_entry(title: str, summary: str, authority: float) -> tuple[float, str]:
    haystack = f"{title} {summary}".lower()
    hits = [kw for kw in RELEVANCE_KEYWORDS if kw in haystack]
    bonus = min(len(hits) * 1.8, 9.0)
    score = round(min(99.0, authority * 0.92 + bonus), 1)
    if hits:
        reason = f"High-authority official source covering {', '.join(hits[:4])} — strong educational & tech interest."
    else:
        reason = "Published by a primary official research/government portal; suitable for fact-checked explainer."
    return score, reason


async def run_daily_research(db: Session, max_topics: int = 5) -> List[TopicCandidate]:
    """Agent Mode: scan official feeds daily and store top 5 ranked topics."""
    with track_agent_run(db, "ResearchAgent", "daily_scan", f"Scanning {len(OFFICIAL_SOURCES)} official feeds") as run:
        collected: List[Dict] = []
        headers = {"User-Agent": "FacelessYT-ResearchAgent/1.0 (+local-automation)"}
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, headers=headers) as client:
            for src in OFFICIAL_SOURCES:
                try:
                    resp = await client.get(src["url"])
                    if resp.status_code != 200:
                        continue
                    parsed = feedparser.parse(resp.text)
                    for entry in parsed.entries[:4]:
                        title = _clean_html(getattr(entry, "title", ""))
                        link = getattr(entry, "link", "").strip()
                        summary = _clean_html(getattr(entry, "summary", "") or getattr(entry, "description", ""))
                        published = getattr(entry, "published", "") or getattr(entry, "updated", "")
                        if not title or not link:
                            continue
                        score, reason = _score_entry(title, summary, src["authority"])
                        collected.append({
                            "title": title[:290],
                            "summary": summary[:1200],
                            "category": src["category"],
                            "source_name": src["name"],
                            "source_url": link,
                            "published_at": published[:60],
                            "rank_score": score,
                            "reason": reason,
                        })
                except Exception:
                    continue

        # Sort by score and ensure source diversity
        collected.sort(key=lambda x: x["rank_score"], reverse=True)
        selected: List[Dict] = []
        seen_urls = set()
        seen_sources: Dict[str, int] = {}
        for item in collected:
            if item["source_url"] in seen_urls:
                continue
            if seen_sources.get(item["source_name"], 0) >= 2:
                continue
            seen_urls.add(item["source_url"])
            seen_sources[item["source_name"]] = seen_sources.get(item["source_name"], 0) + 1
            selected.append(item)
            if len(selected) >= max_topics:
                break

        saved: List[TopicCandidate] = []
        for item in selected:
            existing = db.query(TopicCandidate).filter(TopicCandidate.source_url == item["source_url"]).first()
            if existing:
                saved.append(existing)
                continue
            row = TopicCandidate(
                title=item["title"],
                summary=item["summary"],
                category=item["category"],
                source_name=item["source_name"],
                source_url=item["source_url"],
                published_at=item["published_at"],
                mode="agent",
                rank_score=item["rank_score"],
                reason=item["reason"],
                status="new",
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            saved.append(row)

        run["output_summary"] = f"Collected {len(collected)} official entries; saved/ranked top {len(saved)} topics."
        return saved


async def ingest_human_topic(
    db: Session,
    title: Optional[str] = None,
    notes: Optional[str] = None,
    url: Optional[str] = None,
    category: str = "AI & Tech",
) -> TopicCandidate:
    """Human Mode: user-submitted topic, notes, or URL always takes top priority (rank_score=100)."""
    with track_agent_run(db, "ResearchAgent", "human_ingest", f"title={title or ''} url={url or ''}") as run:
        fetched_title = (title or "").strip()
        fetched_summary = (notes or "").strip()
        source_name = "User Submission"
        source_url = (url or "").strip()

        if source_url:
            headers = {"User-Agent": "FacelessYT-ResearchAgent/1.0 (+local-automation)"}
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers=headers) as client:
                    resp = await client.get(source_url)
                    if resp.status_code == 200:
                        soup = BeautifulSoup(resp.text, "html.parser")
                        for tag in soup(["script", "style", "noscript", "nav", "footer"]):
                            tag.decompose()
                        page_title = soup.title.string.strip() if soup.title and soup.title.string else ""
                        if not fetched_title and page_title:
                            fetched_title = page_title[:280]
                        meta_desc = soup.find("meta", attrs={"name": "description"})
                        meta_text = meta_desc["content"].strip() if meta_desc and meta_desc.get("content") else ""
                        paragraphs = [
                            re.sub(r"\s+", " ", p.get_text(" ")).strip()
                            for p in soup.find_all("p")
                            if len(p.get_text(strip=True)) > 45
                        ]
                        extracted = " ".join(paragraphs[:8])[:2500]
                        combined = "\n".join(filter(None, [fetched_summary, meta_text, extracted]))
                        fetched_summary = combined[:3000]
                        source_name = httpx.URL(source_url).host or "Submitted URL"
            except Exception as exc:
                fetched_summary = (fetched_summary + f"\n[URL fetch note: {exc}]").strip()

        if not fetched_title:
            fetched_title = (fetched_summary[:90] + "...") if fetched_summary else "Untitled Topic"

        row = TopicCandidate(
            title=fetched_title[:290],
            summary=fetched_summary[:1800],
            category=category,
            source_name=source_name,
            source_url=source_url,
            published_at=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            mode="human",
            raw_notes=(notes or "")[:4000],
            rank_score=100.0,
            reason="Human Mode submission — prioritized above automated daily suggestions.",
            status="new",
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        run["output_summary"] = f"Saved Human Mode topic #{row.id}: {row.title}"
        return row
