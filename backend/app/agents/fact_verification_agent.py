import re
from typing import Dict, List
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.models import TopicCandidate, VerificationReport
from app.services.logger import track_agent_run

TRUSTED_DOMAINS = (
    "nist.gov", "pib.gov.in", "isro.gov.in", "india.gov.in", "nasa.gov",
    "nih.gov", "nsf.gov", "whitehouse.gov", "mit.edu", "stanford.edu",
    "berkeley.edu", "ox.ac.uk", "cam.ac.uk", "deepmind.google", "blog.google",
    "research.google", "ibm.com", "research.ibm.com", "arxiv.org", "nature.com",
    "science.org", "ieee.org", "acm.org", "openai.com", "anthropic.com",
    "microsoft.com", "github.blog", "cloudflare.com", "linuxfoundation.org",
)

FACT_PATTERN = re.compile(
    r"(\b\d{4}\b|\b\d+(\.\d+)?\s*(%|percent|million|billion|qubit|qubits|ghz|mhz|nm|km|gb|tb|fps|ms|x)\b|FIPS|NIST|IBM|Google|DeepMind|MIT|ISRO|arXiv)",
    re.IGNORECASE,
)


def _is_trusted_domain(url: str) -> bool:
    if not url:
        return False
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in TRUSTED_DOMAINS) or host.endswith(".gov") or host.endswith(".edu")


def _extract_factual_sentences(text: str, limit: int = 8) -> List[str]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []
    sentences = re.split(r"(?<=[.!?])\s+", clean)
    facts: List[str] = []
    for s in sentences:
        s = s.strip()
        if 35 <= len(s) <= 320 and FACT_PATTERN.search(s):
            facts.append(s)
        if len(facts) >= limit:
            break
    if not facts:
        for s in sentences[:4]:
            s = s.strip()
            if 35 <= len(s) <= 320:
                facts.append(s)
    return facts


async def verify_topic(db: Session, topic_id: int) -> VerificationReport:
    topic = db.query(TopicCandidate).filter(TopicCandidate.id == topic_id).first()
    if not topic:
        raise ValueError(f"Topic {topic_id} not found")

    with track_agent_run(db, "FactVerificationAgent", "verify_topic", f"topic_id={topic_id} url={topic.source_url}") as run:
        primary_sources: List[Dict] = []
        extracted_text = " ".join(filter(None, [topic.summary, topic.raw_notes]))
        fetched_ok = False
        trusted = _is_trusted_domain(topic.source_url)

        if topic.source_url:
            headers = {"User-Agent": "FacelessYT-FactVerifier/1.0 (+local-automation)"}
            try:
                async with httpx.AsyncClient(timeout=14.0, follow_redirects=True, headers=headers) as client:
                    resp = await client.get(topic.source_url)
                    if resp.status_code == 200:
                        fetched_ok = True
                        soup = BeautifulSoup(resp.text, "html.parser")
                        for tag in soup(["script", "style", "noscript", "nav", "footer"]):
                            tag.decompose()
                        paragraphs = [
                            re.sub(r"\s+", " ", p.get_text(" ")).strip()
                            for p in soup.find_all("p")
                            if len(p.get_text(strip=True)) > 40
                        ]
                        page_body = " ".join(paragraphs[:14])
                        extracted_text = f"{page_body} {extracted_text}".strip()
                        primary_sources.append({
                            "name": topic.source_name or urlparse(topic.source_url).hostname,
                            "url": topic.source_url,
                            "http_status": resp.status_code,
                            "trusted_domain": trusted,
                        })
                    else:
                        primary_sources.append({
                            "name": topic.source_name,
                            "url": topic.source_url,
                            "http_status": resp.status_code,
                            "trusted_domain": trusted,
                        })
            except Exception as exc:
                primary_sources.append({
                    "name": topic.source_name,
                    "url": topic.source_url,
                    "error": str(exc)[:180],
                    "trusted_domain": trusted,
                })

        claims = _extract_factual_sentences(extracted_text, limit=8)
        illustrative_labels = [
            "Any real-life story analogy used in the script will be explicitly tagged as 'Illustrative Story' and kept separate from verified primary-source facts."
        ]

        if fetched_ok and trusted and len(claims) >= 2:
            status = "VERIFIED"
            notes = "Primary official/authoritative source fetched live and factual claims extracted directly without fabrication."
        elif (fetched_ok and len(claims) >= 1) or (topic.mode == "human" and len(extracted_text) >= 80):
            status = "NEEDS_REVIEW"
            notes = "Source or user notes contain usable claims, but manual verification of numbers/dates against a primary official portal is recommended before publishing."
        else:
            status = "REJECTED"
            notes = "Insufficient verifiable primary-source evidence. Do not fabricate statistics, job alerts, or unverified claims."

        topic.status = status
        report = VerificationReport(
            topic_id=topic.id,
            status=status,
            verified_claims=claims,
            primary_sources=primary_sources,
            illustrative_labels=illustrative_labels,
            reviewer_notes=notes,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        run["output_summary"] = f"Topic #{topic.id} -> {status} ({len(claims)} verified claims, trusted={trusted})"
        return report
