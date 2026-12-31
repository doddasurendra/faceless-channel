import re
import uuid
from datetime import datetime, timezone
from typing import List
from sqlalchemy.orm import Session

from app.models import CommentRecord, ChannelSettings
from app.services.logger import track_agent_run
from app.agents.youtube_agent import load_youtube_client

SPAM_PATTERNS = re.compile(r"(http://|https://|subscribe\s+back|whatsapp|telegram|crypto\s+profit|dm\s+me|click\s+link)", re.IGNORECASE)


def detect_language(text: str) -> str:
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    return "en"


def classify_comment(text: str) -> str:
    if SPAM_PATTERNS.search(text):
        return "spam"
    if "?" in text or any(w in text.lower() for w in ("how", "what", "why", "when", "ela", "enti", "kaise", "kya", "link", "source")):
        return "question"
    return "feedback"


def draft_reply_in_viewer_language(text: str, lang: str, category: str, channel_name: str) -> str:
    if category == "spam":
        return "[Flagged as spam — recommended to ignore or hide rather than reply]"
    if lang == "te":
        if category == "question":
            return f"మీ మంచి ప్రశ్నకు ధన్యవాదాలు! ఈ అంశానికి సంబంధించిన అధికారిక సోర్స్ లింక్ వీడియో డిస్క్రిప్షన్‌లో ఉంది. త్వరలోనే దీనిపై మరిన్ని వివరాలతో మరో వీడియో చేస్తాము — {channel_name}."
        return f"మీ ప్రోత్సాహానికి మరియు ఫీడ్‌బ్యాక్‌కు హృదయపూర్వక ధన్యవాదాలు! ఇలాంటి మరిన్ని టెక్ వివరణల కోసం {channel_name} తో जुड़े ఉండండి."
    if lang == "hi":
        if category == "question":
            return f"आपके बेहतरीन सवाल के लिए धन्यवाद! इस विषय से जुड़ा आधिकारिक स्रोत लिंक वीडियो डिस्क्रिप्शन में दिया गया है। जल्द ही इस पर और विस्तार से वीडियो लाएंगे — {channel_name}।"
        return f"आपके प्यार और फीडबैक के लिए बहुत धन्यवाद! ऐसे ही सत्यापित टेक वीडियो के लिए {channel_name} से जुड़े रहें।"
    if category == "question":
        return f"Thanks for the great question! We've linked the verified primary source in the video description, and we'll cover a deeper follow-up on this soon on {channel_name}."
    return f"Thank you so much for watching and sharing your feedback! Stay tuned to {channel_name} for more verified AI, Quantum & Tech explainers."


def ingest_or_sync_comments(db: Session, video_id: str = "", sample_comment: str = "", author: str = "Viewer") -> List[CommentRecord]:
    cfg = db.query(ChannelSettings).first()
    channel_name = cfg.channel_name if cfg else "SurendraTechVerse"

    with track_agent_run(db, "CommentsAgent", "sync_and_draft", f"video_id={video_id}") as run:
        saved: List[CommentRecord] = []
        raw_items = []

        if sample_comment.strip():
            raw_items.append({
                "id": f"local_{uuid.uuid4().hex[:10]}",
                "video_id": video_id or "preview_local",
                "author": author or "Viewer",
                "text": sample_comment.strip(),
            })
        elif video_id:
            youtube = load_youtube_client(db)
            if youtube:
                resp = youtube.commentThreads().list(
                    part="snippet", videoId=video_id, maxResults=20, textFormat="plainText"
                ).execute()
                for item in resp.get("items", []):
                    sn = item["snippet"]["topLevelComment"]["snippet"]
                    raw_items.append({
                        "id": item["snippet"]["topLevelComment"]["id"],
                        "video_id": video_id,
                        "author": sn.get("authorDisplayName", "Viewer"),
                        "text": sn.get("textDisplay", ""),
                    })

        for entry in raw_items:
            existing = db.query(CommentRecord).filter(CommentRecord.youtube_comment_id == entry["id"]).first()
            if existing:
                saved.append(existing)
                continue
            lang = detect_language(entry["text"])
            cat = classify_comment(entry["text"])
            draft = draft_reply_in_viewer_language(entry["text"], lang, cat, channel_name)
            translated = entry["text"] if lang == "en" else f"[{lang.upper()} comment] {entry['text']}"
            rec = CommentRecord(
                youtube_comment_id=entry["id"],
                youtube_video_id=entry["video_id"],
                author_name=entry["author"],
                original_text=entry["text"],
                detected_language=lang,
                translated_text=translated,
                category=cat,
                drafted_reply=draft,
                status="pending",
            )
            db.add(rec)
            db.commit()
            db.refresh(rec)
            saved.append(rec)

        run["output_summary"] = f"Processed {len(saved)} comments into approval queue."
        return saved


def approve_and_post_reply(db: Session, comment_id: int, edited_reply: str = "") -> CommentRecord:
    rec = db.query(CommentRecord).filter(CommentRecord.id == comment_id).first()
    if not rec:
        raise ValueError(f"Comment {comment_id} not found")
    if edited_reply.strip():
        rec.drafted_reply = edited_reply.strip()

    with track_agent_run(db, "CommentsAgent", "post_approved_reply", f"comment_id={comment_id}") as run:
        youtube = load_youtube_client(db)
        if youtube and not rec.youtube_comment_id.startswith("local_"):
            youtube.comments().insert(
                part="snippet",
                body={"snippet": {"parentId": rec.youtube_comment_id, "textOriginal": rec.drafted_reply}},
            ).execute()
            rec.status = "posted"
            rec.posted_at = datetime.now(timezone.utc)
        else:
            rec.status = "approved"
        db.commit()
        db.refresh(rec)
        run["output_summary"] = f"Comment #{comment_id} reply status -> {rec.status}"
        return rec
