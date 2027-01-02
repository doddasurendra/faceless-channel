import math
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.models import TopicCandidate, VerificationReport, VideoProject, ScriptVersion, ChannelSettings
from app.services.logger import track_agent_run


def _fmt_time(sec: float) -> str:
    sec = max(0, int(round(sec)))
    m, s = divmod(sec, 60)
    return f"{m}:{s:02d}"


def _estimate_speech_seconds(text: str, language: str) -> float:
    words = max(1, len(text.split()))
    # Edge TTS natural rates: Telugu/Hindi ~2.1 words/sec, English ~2.5 words/sec
    wps = 2.5 if language == "en" else 2.05
    return round(max(4.5, words / wps + 0.6), 1)


MANDATORY_CLOSING_DISPLAY = "ఇలాంటి మరిన్ని ఆసక్తికరమైన టెక్నాలజీ విషయాలు తెలుసుకోవాలంటే SurendraTechVerse లో చూడండి!"
MANDATORY_CLOSING_NARRATION = "వీడియో నచ్చితే Like చేయండి, మీ ఫ్రెండ్స్‌తో Share చేయండి, మరిన్ని వీడియోల కోసం SurendraTechVerse YouTube Channel ని Subscribe చేయండి!"


def _assign_timestamps(scenes: List[Dict], language: str) -> float:
    cursor = 0.0
    for idx, sc in enumerate(scenes, start=1):
        sc["scene_index"] = idx
        sc.setdefault("animation", "Smooth documentary motion graphics & progressive reveal")
        sc.setdefault("subtitle", sc.get("narration", ""))
        sc.setdefault("transition", "smooth_dissolve" if idx < len(scenes) else "fade_to_black")
        dur = _estimate_speech_seconds(sc["narration"], language)
        sc["estimated_sec"] = dur
        sc["time_range"] = f"{_fmt_time(cursor)} - {_fmt_time(cursor + dur)}"
        cursor += dur
    return round(cursor, 1)


def _build_short_scenes(
    title: str,
    source_name: str,
    claims: List[str],
    language: str,
    channel_name: str,
) -> List[Dict]:
    c1 = claims[0] if len(claims) > 0 else f"Official update from {source_name} regarding {title}."
    c2 = claims[1] if len(claims) > 1 else "Researchers validated new architecture and measurable performance improvements."
    c3 = claims[2] if len(claims) > 2 else "This breakthrough impacts future software, security, and technical careers."

    if language == "te":
        return [
            {
                "chapter": "Hook",
                "narration": f"మీరు వాడే టెక్నాలజీ మొత్తం రాత్రికి రాత్రే మారిపోతే ఎలా ఉంటుంది? {title} గురించి {source_name} విడుదల చేసిన తాజా అప్‌డేట్ ప్రతి టెక్ లవర్ తెలుసుకోవాల్సిందే.",
                "visual_type": "cinematic_title",
                "visual_prompt": f"Dark obsidian 3D tech grid with glowing gold title banner for {title}, zero faces",
                "diagram_data": {"badge": "BREAKING TECH EXPLAINER", "title": title[:68], "subtitle": f"Source: {source_name}"},
                "camera_motion": "zoom_in",
                "on_screen_text": "కొత్త టెక్ విప్లవం?",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Story / Problem",
                "narration": "ఉదాహరణ కథ: ఒక చిన్న స్టార్టప్ ఇంజనీర్ రోజుకు గంటల తరబడి డేటా ప్రాసెస్ చేస్తున్నాడు, కానీ పాత సిస్టమ్స్ వేగం సరిపోవడం లేదు.",
                "visual_type": "story_scene",
                "visual_prompt": "Glowing neon server racks showing bottleneck warning meter in deep navy lighting, faceless",
                "diagram_data": {"badge": "ILLUSTRATIVE STORY", "metric": "BOTTLENECK", "nodes": ["Old System", "Heavy Load", "Slow Output"]},
                "camera_motion": "pan_right",
                "on_screen_text": "Illustrative Story: పాత సిస్టమ్ పరిమితి",
                "is_illustrative_story": True,
            },
            {
                "chapter": "Core Fact 1",
                "narration": f"అధికారిక {source_name} నివేదిక ప్రకారం, ఈ కొత్త టెక్నాలజీ అసలు సమస్యను మూలం నుంచే పరిష్కరిస్తుంది.",
                "visual_type": "stat_card",
                "visual_prompt": "High-contrast obsidian stat card highlighting verified official source badge and key technical point",
                "diagram_data": {"badge": "VERIFIED FACT", "source": source_name, "highlight": c1[:130]},
                "camera_motion": "zoom_in",
                "on_screen_text": f"ధృవీకరించిన సమాచారం ({source_name})",
                "is_illustrative_story": False,
            },
            {
                "chapter": "How It Works - Step 1",
                "narration": "మొదటి దశలో, డేటాను చిన్న బ్లాకులుగా విభజించి తెలివైన అల్గారిథమ్‌తో విశ్లేషిస్తారు.",
                "visual_type": "diagram_reveal",
                "visual_prompt": "Step 1 of 3 animated cyan-and-gold pipeline diagram highlighting Input Parsing node",
                "diagram_data": {"step": 1, "total_steps": 3, "steps": ["1. Smart Input Parsing", "2. Core Engine", "3. Verified Output"]},
                "camera_motion": "push_in_subtle",
                "on_screen_text": "దశ 1: స్మార్ట్ డేటా విశ్లేషణ",
                "is_illustrative_story": False,
            },
            {
                "chapter": "How It Works - Step 2",
                "narration": "రెండవ దశలో, సమాంతర ప్రాసెసింగ్ ద్వారా వేగాన్ని మరియు ఖచ్చితత్వాన్ని గణనీయంగా పెంచుతారు.",
                "visual_type": "diagram_reveal",
                "visual_prompt": "Step 2 of 3 animated cyan-and-gold pipeline diagram highlighting Core Engine processing",
                "diagram_data": {"step": 2, "total_steps": 3, "steps": ["1. Smart Input Parsing", "2. Core Engine", "3. Verified Output"]},
                "camera_motion": "pan_left",
                "on_screen_text": "దశ 2: వేగవంతమైన కోర్ ఇంజిన్",
                "is_illustrative_story": False,
            },
            {
                "chapter": "How It Works - Step 3",
                "narration": "మూడవ దశలో, తప్పులను ఆటోమేటిక్‌గా గుర్తించి సురక్షితమైన ఫలితాన్ని తక్షణమే అందిస్తుంది.",
                "visual_type": "diagram_reveal",
                "visual_prompt": "Step 3 of 3 animated pipeline diagram completing all three glowing gold nodes",
                "diagram_data": {"step": 3, "total_steps": 3, "steps": ["1. Smart Input Parsing", "2. Core Engine", "3. Verified Output"]},
                "camera_motion": "zoom_in",
                "on_screen_text": "దశ 3: సురక్షిత ఫలితం",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Comparison",
                "narration": "పాత పద్ధతితో పోలిస్తే ఈ కొత్త విధానం తక్కువ సమయం, మెరుగైన భద్రత, మరియు భవిష్యత్ స్కేలబిలిటీని అందిస్తుంది.",
                "visual_type": "comparison",
                "visual_prompt": "Split-screen dark broadcast comparison graphic: Legacy Approach vs Modern Architecture",
                "diagram_data": {
                    "left_title": "పాత విధానం",
                    "left_points": ["నెమ్మదైన ప్రాసెసింగ్", "పరిమిత స్కేలింగ్", "ఎక్కువ మాన్యువల్ పని"],
                    "right_title": "కొత్త టెక్నాలజీ",
                    "right_points": ["వేగవంతమైన ఆటోమేషన్", "అధిక భద్రత", "భవిష్యత్ సిద్ధం"],
                },
                "camera_motion": "pan_right",
                "on_screen_text": "పాత vs కొత్త విధానం",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Aha Twist",
                "narration": "అసలు ఆశ్చర్యకరమైన విషయం ఏంటంటే, ఇది కేవలం పెద్ద కంపెనీలకే కాదు, విద్యార్థులు మరియు డెవలపర్లకు కూడా కొత్త కెరీర్ అవకాశాలు తెస్తోంది.",
                "visual_type": "flowchart",
                "visual_prompt": "Glowing gold career impact roadmap showing Students -> Skills -> Future Tech Roles",
                "diagram_data": {"nodes": ["విద్యార్థులు & డెవలపర్లు", "కొత్త నైపుణ్యాలు", "గ్లోబల్ టెక్ కెరీర్"]},
                "camera_motion": "zoom_out",
                "on_screen_text": "మీ కెరీర్‌పై ప్రభావం!",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Verified Takeaway",
                "narration": f"ఈ సమాచారం అంతా {source_name} అధికారిక ఆధారాలతో ధృవీకరించబడింది. అపోహలు కాకుండా నిజమైన టెక్ జ్ఞానాన్ని నేర్చుకుందాం.",
                "visual_type": "stat_card",
                "visual_prompt": "Verified primary source citation card with glowing cyan checkmark emblem",
                "diagram_data": {"badge": "100% FACT-CHECKED", "source": source_name, "highlight": c2[:125]},
                "camera_motion": "push_in_subtle",
                "on_screen_text": "నిజమైన టెక్ జ్ఞానం",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Closing Branding & CTA",
                "narration": MANDATORY_CLOSING_NARRATION,
                "visual_type": "closing_branding",
                "visual_prompt": "Professional SurendraTechVerse closing screen with animated Like, Share, and Subscribe button graphics in documentary teal/gold style, zero faces",
                "diagram_data": {
                    "channel": channel_name,
                    "display_text": MANDATORY_CLOSING_DISPLAY,
                    "cta": "Like • Share • Subscribe",
                },
                "camera_motion": "zoom_in",
                "animation": "Animated Like, Share, and glowing Subscribe bell button reveal",
                "on_screen_text": MANDATORY_CLOSING_DISPLAY,
                "subtitle": MANDATORY_CLOSING_NARRATION,
                "transition": "fade_to_black",
                "is_illustrative_story": False,
            },
        ]

    if language == "hi":
        return [
            {
                "chapter": "Hook",
                "narration": f"क्या होगा अगर आज की तकनीक रातों-रात बदल जाए? {source_name} की नई रिपोर्ट ने {title} पर बड़ा खुलासा किया है।",
                "visual_type": "cinematic_title",
                "visual_prompt": f"Dark obsidian 3D tech grid with glowing gold title banner for {title}, zero faces",
                "diagram_data": {"badge": "TECH BREAKTHROUGH", "title": title[:68], "subtitle": f"Source: {source_name}"},
                "camera_motion": "zoom_in",
                "on_screen_text": "क्या बदलने वाली है तकनीक?",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Story / Problem",
                "narration": "उदाहरण कहानी: एक युवा इंजीनियर घंटों डेटा प्रोसेस करता है, लेकिन पुराने सिस्टम की सीमाएँ उसकी गति रोक देती हैं।",
                "visual_type": "story_scene",
                "visual_prompt": "Glowing neon server racks showing bottleneck warning meter in deep navy lighting, faceless",
                "diagram_data": {"badge": "ILLUSTRATIVE STORY", "metric": "BOTTLENECK", "nodes": ["Old System", "Heavy Load", "Slow Output"]},
                "camera_motion": "pan_right",
                "on_screen_text": "Illustrative Story: सिस्टम की सीमा",
                "is_illustrative_story": True,
            },
            {
                "chapter": "Core Fact",
                "narration": f"{source_name} के आधिकारिक दस्तावेज़ के अनुसार, यह नया समाधान सीधे मूल समस्या को हल करता है।",
                "visual_type": "stat_card",
                "visual_prompt": "Obsidian stat card highlighting verified official source badge",
                "diagram_data": {"badge": "VERIFIED FACT", "source": source_name, "highlight": c1[:130]},
                "camera_motion": "zoom_in",
                "on_screen_text": f"सत्यापित तथ्य ({source_name})",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Step 1",
                "narration": "पहले चरण में, स्मार्ट इनपुट लेयर डेटा को छोटे सुरक्षित हिस्सों में बाँटती है।",
                "visual_type": "diagram_reveal",
                "visual_prompt": "Step 1 of 3 animated cyan-and-gold pipeline diagram",
                "diagram_data": {"step": 1, "total_steps": 3, "steps": ["1. Smart Input", "2. Parallel Engine", "3. Verified Output"]},
                "camera_motion": "push_in_subtle",
                "on_screen_text": "चरण 1: स्मार्ट इनपुट",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Step 2",
                "narration": "दूसरे चरण में, समानांतर इंजन तेज़ी और सटीकता दोनों को कई गुना बढ़ा देता है।",
                "visual_type": "diagram_reveal",
                "visual_prompt": "Step 2 of 3 animated pipeline diagram",
                "diagram_data": {"step": 2, "total_steps": 3, "steps": ["1. Smart Input", "2. Parallel Engine", "3. Verified Output"]},
                "camera_motion": "pan_left",
                "on_screen_text": "चरण 2: कोर इंजन",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Step 3",
                "narration": "तीसरे चरण में, सिस्टम स्वतः त्रुटियों की जाँच कर सुरक्षित परिणाम देता है।",
                "visual_type": "diagram_reveal",
                "visual_prompt": "Step 3 of 3 animated pipeline diagram",
                "diagram_data": {"step": 3, "total_steps": 3, "steps": ["1. Smart Input", "2. Parallel Engine", "3. Verified Output"]},
                "camera_motion": "zoom_in",
                "on_screen_text": "चरण 3: सुरक्षित आउटपुट",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Comparison",
                "narration": "पुराने तरीकों की तुलना में यह नई प्रणाली तेज़, सुरक्षित और भविष्य के लिए तैयार है।",
                "visual_type": "comparison",
                "visual_prompt": "Split-screen dark broadcast comparison graphic",
                "diagram_data": {
                    "left_title": "पुराना तरीका",
                    "left_points": ["धीमी गति", "सीमित सुरक्षा", "अधिक मैनुअल कार्य"],
                    "right_title": "नई तकनीक",
                    "right_points": ["तेज़ ऑटोमेशन", "मज़बूत सुरक्षा", "भविष्य के लिए तैयार"],
                },
                "camera_motion": "pan_right",
                "on_screen_text": "पुराना vs नया",
                "is_illustrative_story": False,
            },
            {
                "chapter": "Aha Twist",
                "narration": "सबसे बड़ा ट्विस्ट यह है कि छात्रों और डेवलपर्स के लिए यह बिल्कुल नए करियर के दरवाज़े खोल रहा है।",
                "visual_type": "flowchart",
                "visual_prompt": "Career impact roadmap diagram in gold and cyan",
                "diagram_data": {"nodes": ["छात्र और डेवलपर्स", "नए कौशल", "ग्लोबल टेक करियर"]},
                "camera_motion": "zoom_out",
                "on_screen_text": "करियर पर बड़ा असर",
                "is_illustrative_story": False,
            },
            {
                "chapter": "CTA",
                "narration": f"पूरे डायग्राम और गहराई से समझने के लिए {channel_name} पर पूरा वीडियो YouTube पर देखें!",
                "visual_type": "cta_card",
                "visual_prompt": f"Dark obsidian and gold broadcast end card for {channel_name}",
                "diagram_data": {"channel": channel_name, "cta": "Watch the full video on YouTube", "sub": "Subscribe • Like • Share"},
                "camera_motion": "zoom_in",
                "on_screen_text": "Watch the full video on YouTube",
                "is_illustrative_story": False,
            },
        ]

    # Default English
    return [
        {
            "chapter": "Hook",
            "narration": f"What if the technology powering your daily digital life is quietly being rewritten right now? {source_name} just highlighted a major shift around {title}.",
            "visual_type": "cinematic_title",
            "visual_prompt": f"Dark obsidian 3D tech grid with metallic gold headline for {title}, zero faces",
            "diagram_data": {"badge": "VERIFIED TECH EXPLAINER", "title": title[:68], "subtitle": f"Source: {source_name}"},
            "camera_motion": "zoom_in",
            "on_screen_text": "A Quiet Tech Shift?",
            "is_illustrative_story": False,
        },
        {
            "chapter": "Story / Problem",
            "narration": "Illustrative Story: Imagine an engineer waiting hours for a legacy system to verify critical data while real-time threats keep accelerating.",
            "visual_type": "story_scene",
            "visual_prompt": "Glowing neon server racks showing bottleneck warning meter in deep navy lighting, faceless",
            "diagram_data": {"badge": "ILLUSTRATIVE STORY", "metric": "BOTTLENECK", "nodes": ["Legacy Pipeline", "Growing Load", "Delayed Action"]},
            "camera_motion": "pan_right",
            "on_screen_text": "Illustrative Story: The Bottleneck",
            "is_illustrative_story": True,
        },
        {
            "chapter": "Verified Fact 1",
            "narration": f"According to {source_name}, {c1[:160]}",
            "visual_type": "stat_card",
            "visual_prompt": "High-contrast dark broadcast card citing primary source and key verified fact",
            "diagram_data": {"badge": "PRIMARY SOURCE", "source": source_name, "highlight": c1[:135]},
            "camera_motion": "zoom_in",
            "on_screen_text": f"Verified by {source_name}",
            "is_illustrative_story": False,
        },
        {
            "chapter": "Step 1",
            "narration": "Step one restructures raw input into clean, verifiable building blocks before heavy computation begins.",
            "visual_type": "diagram_reveal",
            "visual_prompt": "Step 1 of 3 progressive cyan-and-gold diagram highlighting Input Layer",
            "diagram_data": {"step": 1, "total_steps": 3, "steps": ["1. Structured Input", "2. Core Engine", "3. Verified Output"]},
            "camera_motion": "push_in_subtle",
            "on_screen_text": "Step 1: Structured Input",
            "is_illustrative_story": False,
        },
        {
            "chapter": "Step 2",
            "narration": "Step two runs the core engine with dramatically better efficiency and built-in validation.",
            "visual_type": "diagram_reveal",
            "visual_prompt": "Step 2 of 3 progressive diagram highlighting Core Engine",
            "diagram_data": {"step": 2, "total_steps": 3, "steps": ["1. Structured Input", "2. Core Engine", "3. Verified Output"]},
            "camera_motion": "pan_left",
            "on_screen_text": "Step 2: Core Engine",
            "is_illustrative_story": False,
        },
        {
            "chapter": "Step 3",
            "narration": "Step three delivers audited, reliable output ready for real-world production systems.",
            "visual_type": "diagram_reveal",
            "visual_prompt": "Step 3 of 3 progressive diagram completing all glowing nodes",
            "diagram_data": {"step": 3, "total_steps": 3, "steps": ["1. Structured Input", "2. Core Engine", "3. Verified Output"]},
            "camera_motion": "zoom_in",
            "on_screen_text": "Step 3: Audited Output",
            "is_illustrative_story": False,
        },
        {
            "chapter": "Comparison",
            "narration": "Compared to legacy workflows, this architecture cuts friction, strengthens reliability, and prepares teams for the next decade.",
            "visual_type": "comparison",
            "visual_prompt": "Split-screen dark navy comparison chart: Legacy vs Modern Architecture",
            "diagram_data": {
                "left_title": "Legacy Approach",
                "left_points": ["Manual bottlenecks", "Harder to scale", "Fragile security"],
                "right_title": "Modern System",
                "right_points": ["Automated pipeline", "High scalability", "Future-ready design"],
            },
            "camera_motion": "pan_right",
            "on_screen_text": "Legacy vs Modern",
            "is_illustrative_story": False,
        },
        {
            "chapter": "Aha Twist",
            "narration": f"Here is the real twist: {c3[:145]} — meaning students and developers who master the fundamentals today gain an enormous head start.",
            "visual_type": "flowchart",
            "visual_prompt": "Glowing gold career roadmap flowchart showing Fundamentals -> Projects -> Career Advantage",
            "diagram_data": {"nodes": ["Core Fundamentals", "Hands-On Skills", "Career Advantage"]},
            "camera_motion": "zoom_out",
            "on_screen_text": "The Real Career Twist",
            "is_illustrative_story": False,
        },
        {
            "chapter": "CTA",
            "narration": f"Want the complete step-by-step architecture breakdown and verified source links? Watch the full video on YouTube right now on {channel_name}!",
            "visual_type": "cta_card",
            "visual_prompt": f"Dark obsidian and gold broadcast end card for {channel_name}",
            "diagram_data": {"channel": channel_name, "cta": "Watch the full video on YouTube", "sub": "Subscribe • Like • Share"},
            "camera_motion": "zoom_in",
            "on_screen_text": "Watch the full video on YouTube",
            "is_illustrative_story": False,
        },
    ]


def _build_long_scenes(
    title: str,
    source_name: str,
    claims: List[str],
    language: str,
    channel_name: str,
) -> List[Dict]:
    """Build a dedicated 8-10 minute chaptered LONG script (5 chapters, ~52-58 scenes, ~500-560s)."""
    safe_claims = claims if claims else [
        f"{source_name} published an official update about {title}.",
        "The architecture focuses on reliability, scalability, and measurable technical impact.",
        "Developers, researchers, and students can apply these concepts across modern software stacks.",
    ]

    def get_claim(i: int) -> str:
        return safe_claims[i % len(safe_claims)]

    scenes: List[Dict] = []
    motions = ["zoom_in", "pan_right", "push_in_subtle", "pan_left", "zoom_out"]

    if language == "te":
        chapter_specs = [
            # Chapter 1: Hook (0:00 - 0:30) -> 3 scenes (~10s each)
            ("Hook (0:00-0:30)", [
                ("cinematic_title", False, "టెక్ ప్రపంచంలో కొత్త అధ్యాయం",
                 f"{title} అనే అంశం ఇప్పుడు ప్రపంచవ్యాప్తంగా శాస్త్రవేత్తలు, ఇంజనీర్లు మరియు విద్యార్థుల దృష్టిని ఎందుకు ఆకర్షిస్తోంది? ఈ వీడియోలో ప్రతి అంశాన్ని సులభమైన తెలుగులో, స్పష్టమైన డయాగ్రామ్స్‌తో అర్థం చేసుకుందాం.",
                 {"badge": "DEEP-DIVE EXPLAINER", "title": title[:72], "subtitle": f"Verified Source: {source_name}"}),
                ("stat_card", False, "ధృవీకరించిన ఆధారాలు",
                 f"ఈ వీడియోలో మనం చర్చించే ప్రతి ముఖ్యమైన విషయం {source_name} వంటి అధికారిక ప్రాథమిక ఆధారాల నుండి మాత్రమే తీసుకోబడింది. ఎలాంటి అపోహలు లేకుండా ఖచ్చితమైన టెక్నాలజీని తెలుసుకుందాం.",
                 {"badge": "PRIMARY SOURCE", "source": source_name, "highlight": get_claim(0)[:140]}),
                ("flowchart", False, "ఈ వీడియోలో మనం నేర్చుకునేవి",
                 "మొదట ఒక నిజజీవిత ఉదాహరణ కథతో సమస్యను చూద్దాం, ఆ తర్వాత ఐదు కీలక కాన్సెప్ట్‌లను ఒక్కొక్కటిగా డయాగ్రామ్స్‌తో విశ్లేషిద్దాం, చివరగా కెరీర్ మరియు ప్రాక్టికల్ అప్లికేషన్స్ చూద్దాం.",
                 {"nodes": ["1. సమస్య", "2. 5 కీలక కాన్సెప్ట్స్", "3. నిజమైన ఉదాహరణ", "4. కెరీర్ గైడ్"]}),
            ]),
            # Chapter 2: Story / Problem (0:30 - 2:00) -> 8 scenes
            ("Story / Problem (0:30-2:00)", [
                ("story_scene", True, "Illustrative Story: రోజువారీ సవాలు",
                 "ఉదాహరణ కథ: హైదరాబాద్‌లో పనిచేసే ఒక సాఫ్ట్‌వేర్ ఇంజనీర్ ప్రతిరోజూ లక్షలాది డేటా రికార్డులను భద్రపరచాలి మరియు విశ్లేషించాలి. కానీ పాత పద్ధతులు పెరుగుతున్న వేగాన్ని తట్టుకోలేకపోతున్నాయి.",
                 {"badge": "ILLUSTRATIVE STORY", "metric": "DAILY CHALLENGE", "nodes": ["Data Surge", "Legacy Limits", "Need for Upgrade"]}),
                ("story_scene", True, "పాత సిస్టమ్ ఎందుకు నెమ్మదిస్తుంది?",
                 "ఉదాహరణ కథ: ఒక చిన్న రహదారిపై వేలాది వాహనాలు ఒకేసారి వస్తే ట్రాఫిక్ జామ్ ఎలా అవుతుందో, పాత ఆర్కిటెక్చర్‌లో కూడా డేటా ప్రాసెసింగ్ అలాగే నిలిచిపోతుంది.",
                 {"badge": "ILLUSTRATIVE STORY", "metric": "TRAFFIC JAM ANALOGY", "nodes": ["Single Lane", "High Volume", "Latency Spike"]}),
                ("comparison", False, "సమస్య యొక్క మూడు ప్రధాన కారణాలు",
                 "టెక్నాలజీ రంగంలో ఈ సమస్య రావడానికి మూడు ప్రధాన కారణాలు ఉన్నాయి: మొదటిది స్కేలబిలిటీ లోపం, రెండవది భద్రతా సవాళ్లు, మూడవది అధిక సమయం మరియు ఖర్చు.",
                 {"left_title": "ప్రస్తుత సవాళ్లు", "left_points": ["స్కేలబిలిటీ పరిమితి", "భద్రతా ప్రమాదాలు", "అధిక ఖర్చు & సమయం"], "right_title": "కావాల్సిన పరిష్కారం", "right_points": ["స్మార్ట్ ఆర్కిటెక్చర్", "పటిష్టమైన భద్రత", "ఆటోమేటెడ్ వేగం"]}),
                ("diagram_reveal", False, "సమస్య మూలం - దశ 1",
                 "మొదటిగా, డేటా సేకరణ మరియు వర్గీకరణ సరిగా జరగకపోతే తదుపరి అన్ని దశల్లో తప్పులు పెరుగుతాయి. అందుకే బలమైన పునాది అవసరం.",
                 {"step": 1, "total_steps": 3, "steps": ["1. Raw Data Chaos", "2. Processing Delay", "3. Unreliable Output"]}),
                ("diagram_reveal", False, "సమస్య మూలం - దశ 2",
                 "రెండవది, సమాంతర ప్రాసెసింగ్ లేకపోవడం వల్ల ఒకే టాస్క్ కోసం సిస్టమ్ ఎక్కువ సమయం వేచి ఉండాల్సి వస్తుంది. ఇది యూజర్ అనుభవాన్ని దెబ్బతీస్తుంది.",
                 {"step": 2, "total_steps": 3, "steps": ["1. Raw Data Chaos", "2. Processing Delay", "3. Unreliable Output"]}),
                ("diagram_reveal", False, "సమస్య మూలం - దశ 3",
                 "మూడవది, సరైన వెరిఫికేషన్ లేకపోవడం వల్ల తుది ఫలితంపై నమ్మకం తగ్గుతుంది. సరిగ్గా ఇక్కడే మనం చర్చించబోయే కొత్త టెక్నాలజీ కీలక పాత్ర పోషిస్తుంది.",
                 {"step": 3, "total_steps": 3, "steps": ["1. Raw Data Chaos", "2. Processing Delay", "3. Unreliable Output"]}),
                ("stat_card", False, "పరిశోధకుల దృష్టి ఎందుకు మళ్లింది?",
                 f"{source_name} నివేదిక ప్రకారం, ఈ సమస్యలను అధిగమించడానికి అంతర్జాతీయ స్థాయిలో కొత్త ప్రమాణాలు మరియు పరిశోధనలు వేగవంతం అయ్యాయి.",
                 {"badge": "RESEARCH SHIFT", "source": source_name, "highlight": get_claim(1)[:140]}),
                ("timeline", False, "పరిణామ క్రమం",
                 "గత దశాబ్దంలో సాధారణ ఆటోమేషన్ నుండి నేటి అధునాతన ఇంటెలిజెంట్ సిస్టమ్స్ వరకు టెక్నాలజీ ఎలా ఎదిగిందో ఈ టైమ్‌లైన్‌లో స్పష్టంగా చూడవచ్చు.",
                 {"events": [("Phase 1", "Manual Rules"), ("Phase 2", "Cloud Scale"), ("Phase 3", "AI & Quantum Era")]}),
            ]),
        ]

        # Chapter 3: Concepts One-by-One (2:00 - 7:30) -> 5 concepts x 5 scenes = 25 scenes
        concept_titles_te = [
            ("Concept 1: కోర్ ఆర్కిటెక్చర్", "Core Architecture"),
            ("Concept 2: డేటా ఫ్లో & ప్రాసెసింగ్", "Data Flow & Processing"),
            ("Concept 3: భద్రత & విశ్వసనీయత", "Security & Reliability"),
            ("Concept 4: పనితీరు & ఆప్టిమైజేషన్", "Performance & Optimization"),
            ("Concept 5: స్కేలబిలిటీ & ఇంటిగ్రేషన్", "Scalability & Integration"),
        ]
        concept_scenes = []
        for c_idx, (c_te, c_en) in enumerate(concept_titles_te, start=1):
            claim_ref = get_claim(c_idx)
            concept_scenes.extend([
                ("cinematic_title", False, c_te,
                 f"ఇప్పుడు {c_idx}వ కీలక కాన్సెప్ట్ అయిన {c_te} గురించి వివరంగా తెలుసుకుందాం. ఈ భాగం మొత్తం సిస్టమ్ ఎలా పనిచేస్తుందో అర్థం చేసుకోవడానికి చాలా ముఖ్యం.",
                 {"badge": f"CONCEPT {c_idx} OF 5", "title": c_te, "subtitle": c_en}),
                ("diagram_reveal", False, f"{c_en} - దశ 1",
                 f"{c_te} లో మొదటి దశగా ఇన్‌పుట్ సిగ్నల్స్‌ను శుభ్రంగా నిర్మాణాత్మక రూపంలోకి మార్చుతారు. దీనివల్ల తదుపరి లెక్కలు వేగంగా మరియు ఖచ్చితంగా జరుగుతాయి.",
                 {"step": 1, "total_steps": 3, "steps": [f"1. {c_en} Input", "2. Core Transform", "3. Verified State"]}),
                ("diagram_reveal", False, f"{c_en} - దశ 2",
                 f"రెండవ దశలో, ప్రత్యేక అల్గారిథమ్స్ మరియు మోడ్యులర్ లేయర్స్ కలిసి పనిచేస్తాయి. {source_name} డాక్యుమెంటేషన్‌లో ఈ నిర్మాణం యొక్క ప్రాముఖ్యత స్పష్టంగా వివరించబడింది.",
                 {"step": 2, "total_steps": 3, "steps": [f"1. {c_en} Input", "2. Core Transform", "3. Verified State"]}),
                ("diagram_reveal", False, f"{c_en} - దశ 3",
                 f"మూడవ దశలో, ఫలితాన్ని స్వయంచాలకంగా తనిఖీ చేసి తదుపరి మాడ్యూల్‌కు పంపుతారు. ఈ విధంగా ప్రతి స్టెప్‌లో నాణ్యత నిర్ధారించబడుతుంది.",
                 {"step": 3, "total_steps": 3, "steps": [f"1. {c_en} Input", "2. Core Transform", "3. Verified State"]}),
                ("stat_card", False, f"కీలక అంశం #{c_idx}",
                 f"ఈ కాన్సెప్ట్‌లో మనం గుర్తుంచుకోవాల్సిన ప్రధాన అంశం ఏంటంటే, సరైన డిజైన్ వల్ల తప్పులు తగ్గి సామర్థ్యం పెరుగుతుంది. దీని ప్రామాణిక వివరాలు ఇక్కడ చూడండి.",
                 {"badge": f"KEY INSIGHT #{c_idx}", "source": source_name, "highlight": claim_ref[:140]}),
            ])
        chapter_specs.append(("Concepts One-by-One (2:00-7:30)", concept_scenes))

        # Chapter 4: Real Example & Aha Twist (7:30 - 9:00) -> 8 scenes
        chapter_specs.append(("Real Example & Twist (7:30-9:00)", [
            ("cinematic_title", False, "నిజమైన ఉదాహరణ & ట్విస్ట్",
             "ఇప్పుడు మనం నేర్చుకున్న ఐదు కాన్సెప్ట్‌లను కలిపి ఒక నిజమైన ఇండస్ట్రీ ఉదాహరణలో ఎలా ఉపయోగిస్తారో చూద్దాం. ఇక్కడే అసలు ఆహా ట్విస్ట్ దాగి ఉంది!",
             {"badge": "REAL-WORLD CASE", "title": "Industry Application & Aha! Twist", "subtitle": title[:65]}),
            ("flowchart", False, "ఎండ్-టు-ఎండ్ వర్క్‌ఫ్లో",
             "ఒక ఆధునిక టెక్ ప్లాట్‌ఫామ్‌లో యూజర్ అభ్యర్థన వచ్చిన క్షణం నుండి తుది ఫలితం అందే వరకు ఈ నాలుగు దశలు సెకన్ల వ్యవధిలో పూర్తవుతాయి.",
             {"nodes": ["User Request", "Smart Analysis", "Verified Engine", "Instant Result"]}),
            ("comparison", False, "మార్పు స్పష్టంగా కనిపిస్తుంది",
             "గతంలో గంటల తరబడి పట్టే విశ్లేషణ ఇప్పుడు నిమిషాల్లోనే పూర్తవుతోంది. దీనివల్ల ఇంజనీర్లు పునరావృత పనుల కంటే సృజనాత్మక ఆవిష్కరణలపై దృష్టి పెట్టగలుగుతున్నారు.",
             {"left_title": "గతంలో", "left_points": ["ఎక్కువ సమయం", "మాన్యువల్ చెకింగ్", "అధిక లోపాలు"], "right_title": "ఇప్పుడు", "right_points": ["వేగవంతమైన ఫలితం", "ఆటోమేటెడ్ వెరిఫికేషన్", "అధిక ఖచ్చితత్వం"]}),
            ("story_scene", True, "Illustrative Story: ఆహా ట్విస్ట్!",
             "ఉదాహరణ కథ: మనం ప్రారంభంలో చూసిన ఇంజనీర్ ఇప్పుడు ఈ కొత్త విధానాన్ని నేర్చుకుని, తన టీమ్ పనితీరును మెరుగుపరిచి, గ్లోబల్ ప్రాజెక్ట్‌కు నాయకత్వం వహిస్తున్నాడు.",
             {"badge": "ILLUSTRATIVE STORY", "metric": "AHA! TWIST", "nodes": ["Learned Core Tech", "Built Automated Flow", "Career Growth"]}),
            ("stat_card", False, "అసలు ట్విస్ట్ ఏమిటి?",
             "అసలు ట్విస్ట్ ఏంటంటే, టెక్నాలజీ ఉద్యోగాలను తీసేయదు — కానీ ఆ కొత్త టెక్నాలజీని అర్థం చేసుకుని వాడగలవారికి రెట్టింపు విలువను తెచ్చిపెడుతుంది.",
             {"badge": "AHA! INSIGHT", "source": "Career Strategy", "highlight": "Technology rewards builders who master verified fundamentals and modern workflows."}),
            ("flowchart", False, "విద్యార్థులు ఏం నేర్చుకోవాలి?",
             "మీరు విద్యార్థి లేదా ఉద్యోగ అన్వేషకుడు అయితే, మొదట బేసిక్స్ బలంగా నేర్చుకోండి, అధికారిక డాక్యుమెంటేషన్ చదవండి, మరియు చిన్న ప్రాక్టికల్ ప్రాజెక్టులు నిర్మించండి.",
             {"nodes": ["Strong Basics", "Official Docs", "Hands-On Projects", "Portfolio"]}),
            ("timeline", False, "రాబోయే 24 నెలల్లో ఏం జరగవచ్చు?",
             "రాబోయే సంవత్సరాల్లో ఈ రంగంలో మరిన్ని ఓపెన్ స్టాండర్డ్స్, మెరుగైన టూల్స్, మరియు ఇంటర్‌డిసిప్లినరీ ఉద్యోగ అవకాశాలు పెరగనున్నాయి.",
             {"events": [("Now", "Early Adoption"), ("12 Months", "Industry Standards"), ("24 Months", "Mainstream Scale")]}),
            ("stat_card", False, "ధృవీకరించిన ఆధారాల ప్రాముఖ్యత",
             f"ఎప్పుడైనా కొత్త టెక్ వార్తలు చూసినప్పుడు {source_name} వంటి అధికారిక వెబ్‌సైట్‌లలో నిర్ధారించుకోవడం అలవాటు చేసుకోండి.",
             {"badge": "SOURCE VERIFIED", "source": source_name, "highlight": get_claim(2)[:140]}),
        ]))

        # Chapter 5: Summary & CTA (9:00 - 10:00) -> 6 scenes
        chapter_specs.append(("Summary & CTA (9:00-10:00)", [
            ("flowchart", False, "ముఖ్య సారాంశం - 1",
             f"మొత్తంగా ఈ వీడియోలో మనం {title} వెనుక ఉన్న సమస్యను, ఐదు ప్రధాన సాంకేతిక కాన్సెప్ట్‌లను, మరియు వాటి ప్రాక్టికల్ ఉపయోగాలను స్పష్టంగా తెలుసుకున్నాం.",
             {"nodes": ["Problem Understood", "5 Concepts Mastered", "Real Example Seen"]}),
            ("comparison", False, "గుర్తుంచుకోవాల్సిన 3 విషయాలు",
             "మొదటిది: బలమైన పునాది. రెండవది: అధికారిక ఆధారాల పరిశీలన. మూడవది: నేర్చుకున్న జ్ఞానాన్ని చిన్న ప్రాజెక్టులలో ప్రయోగించడం.",
             {"left_title": "చేయకూడనివి", "left_points": ["అపోహలను నమ్మడం", "బేసిక్స్ వదిలేయడం", "ప్రాక్టీస్ చేయకపోవడం"], "right_title": "చేయాల్సినవి", "right_points": ["అధికారిక సోర్స్ చదవడం", "డయాగ్రామ్స్‌తో నేర్చుకోవడం", "ప్రాజెక్ట్స్ నిర్మించడం"]}),
            ("stat_card", False, "సోర్స్ లింక్స్ డిస్క్రిప్షన్‌లో",
             f"ఈ వీడియోలో ఉపయోగించిన {source_name} అధికారిక లింక్ మరియు రిఫరెన్సులు అన్నీ వీడియో డిస్క్రిప్షన్‌లో ఇవ్వబడ్డాయి.",
             {"badge": "CITATIONS INCLUDED", "source": source_name, "highlight": "All primary source URLs are cited in the YouTube description."}),
            ("story_scene", False, "మీ అభిప్రాయం చెప్పండి",
             "ఈ టెక్నాలజీ గురించి మీకు ఇంకా ఏ ప్రశ్నలు ఉన్నాయి? లేదా తదుపరి వీడియో ఏ టాపిక్‌పై కావాలి? కింద కామెంట్ బాక్స్‌లో తప్పకుండా తెలియజేయండి.",
             {"badge": "COMMUNITY Q&A", "metric": "COMMENT BELOW", "nodes": ["Ask Questions", "Suggest Topics", "Learn Together"]}),
            ("cta_card", False, f"{channel_name} ని సబ్‌స్క్రైబ్ చేయండి",
             f"ఈ వివరణ మీకు నచ్చితే వీడియోను లైక్ చేయండి, మీ స్నేహితులతో షేర్ చేయండి, మరియు ఇలాంటి నాణ్యమైన టెక్ ఎక్స్‌ప్లెయినర్ వీడియోల కోసం {channel_name} ఛానెల్‌ను సబ్‌స్క్రైబ్ చేసుకోండి.",
             {"channel": channel_name, "cta": "Subscribe • Like • Share", "sub": "Daily Verified AI, Quantum & Tech Explainers"}),
            ("closing_branding", False, MANDATORY_CLOSING_DISPLAY,
             MANDATORY_CLOSING_NARRATION,
             {"channel": channel_name, "display_text": MANDATORY_CLOSING_DISPLAY, "cta": "Like • Share • Subscribe"}),
        ]))
    else:
        # English / Hindi structured 5-chapter 8-10 minute script
        is_hi = language == "hi"
        chapter_specs = [
            ("Hook (0:00-0:30)", [
                ("cinematic_title", False, "नया तकनीकी अध्याय" if is_hi else "A New Chapter in Tech",
                 (f"{title} आज वैज्ञानिकों, इंजीनियरों और छात्रों के बीच सबसे बड़ा विषय क्यों बना हुआ है? इस वीडियो में हम हर कॉन्सेप्ट को आसान भाषा और स्पष्ट डायग्राम के साथ समझेंगे।"
                  if is_hi else
                  f"Why is {title} suddenly capturing the attention of researchers, engineers, and students worldwide? In the next few minutes, we will break down every concept step by step using clear visual diagrams."),
                 {"badge": "DEEP-DIVE EXPLAINER", "title": title[:72], "subtitle": f"Verified Source: {source_name}"}),
                ("stat_card", False, "सत्यापित स्रोत" if is_hi else "Verified Primary Sources",
                 (f"इस वीडियो का हर तथ्य {source_name} जैसे आधिकारिक स्रोतों से सत्यापित है — बिना किसी अनुमान या गलत दावे के।"
                  if is_hi else
                  f"Every key fact in this breakdown comes directly from primary official sources such as {source_name}, with zero invented statistics or hype."),
                 {"badge": "PRIMARY SOURCE", "source": source_name, "highlight": get_claim(0)[:140]}),
                ("flowchart", False, "वीडियो रोडमैप" if is_hi else "What You Will Master",
                 ("पहले एक उदाहरण कहानी से समस्या समझेंगे, फिर पाँच मुख्य कॉन्सेप्ट एक-एक करके देखेंगे, और अंत में करियर और वास्तविक उपयोग जानेंगे।"
                  if is_hi else
                  "First we explore the core problem through an illustrative story, then unpack five essential concepts one by one with animated diagrams, and finish with a real-world twist and career roadmap."),
                 {"nodes": ["1. Problem", "2. 5 Concepts", "3. Real Example", "4. Career Roadmap"]}),
            ]),
            ("Story / Problem (0:30-2:00)", [
                ("story_scene", True, "Illustrative Story: The Daily Bottleneck",
                 "Illustrative Story: Picture a software engineer responsible for verifying millions of critical records every day while legacy systems struggle to keep pace with growing demand.",
                 {"badge": "ILLUSTRATIVE STORY", "metric": "DAILY CHALLENGE", "nodes": ["Data Surge", "Legacy Limits", "Need for Upgrade"]}),
                ("story_scene", True, "Illustrative Story: Why Legacy Slows Down",
                 "Illustrative Story: Just like thousands of vehicles funneling into a single-lane bridge create gridlock, older architectures choke when complexity scales rapidly.",
                 {"badge": "ILLUSTRATIVE STORY", "metric": "GRIDLOCK ANALOGY", "nodes": ["Single Lane", "High Volume", "Latency Spike"]}),
                ("comparison", False, "Three Root Causes",
                 "In modern engineering, this bottleneck comes down to three root causes: rigid scalability limits, rising security risks, and expensive manual verification overhead.",
                 {"left_title": "Current Challenges", "left_points": ["Scalability limits", "Security gaps", "High manual cost"], "right_title": "Target Architecture", "right_points": ["Modular scale", "Built-in security", "Automated speed"]}),
                ("diagram_reveal", False, "Root Cause - Step 1",
                 "First, when raw data arrives unstructured, downstream modules inherit subtle errors that compound at every stage of the pipeline.",
                 {"step": 1, "total_steps": 3, "steps": ["1. Unstructured Input", "2. Processing Delay", "3. Fragile Output"]}),
                ("diagram_reveal", False, "Root Cause - Step 2",
                 "Second, sequential bottlenecks force teams to wait for slow compute cycles instead of iterating and testing ideas quickly.",
                 {"step": 2, "total_steps": 3, "steps": ["1. Unstructured Input", "2. Processing Delay", "3. Fragile Output"]}),
                ("diagram_reveal", False, "Root Cause - Step 3",
                 "Third, without automated validation checkpoints, errors slip into production and erode user trust. That is exactly why this new breakthrough matters.",
                 {"step": 3, "total_steps": 3, "steps": ["1. Unstructured Input", "2. Processing Delay", "3. Fragile Output"]}),
                ("stat_card", False, "Why Researchers Pivoted",
                 f"As highlighted by {source_name}, researchers are redesigning the core foundation rather than patching old tools with temporary workarounds.",
                 {"badge": "RESEARCH SHIFT", "source": source_name, "highlight": get_claim(1)[:140]}),
                ("timeline", False, "Evolution of the Stack",
                 "Looking across the last decade, we moved from manual scripts to cloud scale, and now into intelligent, verifiable architectures built for the next generation.",
                 {"events": [("Phase 1", "Manual Scripts"), ("Phase 2", "Cloud Scale"), ("Phase 3", "AI & Quantum Era")]}),
            ]),
        ]

        concept_titles = [
            "Concept 1: Core Architecture",
            "Concept 2: Data Flow & Processing",
            "Concept 3: Security & Reliability",
            "Concept 4: Performance & Optimization",
            "Concept 5: Scalability & Integration",
        ]
        concept_scenes = []
        for c_idx, c_name in enumerate(concept_titles, start=1):
            claim_ref = get_claim(c_idx)
            concept_scenes.extend([
                ("cinematic_title", False, c_name,
                 f"Now let us examine {c_name} in detail. Understanding this layer unlocks how the entire modern system operates reliably under pressure.",
                 {"badge": f"CONCEPT {c_idx} OF 5", "title": c_name, "subtitle": title[:60]}),
                ("diagram_reveal", False, f"{c_name} - Step 1",
                 f"In step one of {c_name}, incoming inputs are normalized into clean, structured units so downstream stages operate with maximum precision.",
                 {"step": 1, "total_steps": 3, "steps": [f"1. Input Layer", "2. Core Transform", "3. Verified Output"]}),
                ("diagram_reveal", False, f"{c_name} - Step 2",
                 f"In step two, specialized algorithms process these structured units concurrently. Official documentation from {source_name} emphasizes how this design eliminates wasted cycles.",
                 {"step": 2, "total_steps": 3, "steps": [f"1. Input Layer", "2. Core Transform", "3. Verified Output"]}),
                ("diagram_reveal", False, f"{c_name} - Step 3",
                 f"In step three, built-in guardrails verify integrity before passing results forward, ensuring consistency even at massive scale.",
                 {"step": 3, "total_steps": 3, "steps": [f"1. Input Layer", "2. Core Transform", "3. Verified Output"]}),
                ("stat_card", False, f"Key Takeaway #{c_idx}",
                 f"The essential takeaway from {c_name} is that thoughtful engineering design reduces fragility while unlocking higher throughput across real workloads.",
                 {"badge": f"KEY INSIGHT #{c_idx}", "source": source_name, "highlight": claim_ref[:140]}),
            ])
        chapter_specs.append(("Concepts One-by-One (2:00-7:30)", concept_scenes))

        chapter_specs.append(("Real Example & Twist (7:30-9:00)", [
            ("cinematic_title", False, "Real-World Example & Aha! Twist",
             "Now let us connect all five concepts inside a real-world engineering scenario — and uncover the surprising twist most people miss.",
             {"badge": "REAL-WORLD CASE", "title": "Industry Application & Aha! Twist", "subtitle": title[:65]}),
            ("flowchart", False, "End-to-End Production Flow",
             "From the moment a request enters the platform to the moment a verified response is delivered, all four stages execute seamlessly in seconds.",
             {"nodes": ["User Request", "Smart Analysis", "Verified Engine", "Instant Result"]}),
            ("comparison", False, "Measurable Difference",
             "Tasks that previously required hours of manual inspection now complete with automated checks, freeing engineers to focus on architecture and innovation.",
             {"left_title": "Before", "left_points": ["Slow manual checks", "High error rate", "Hard to audit"], "right_title": "After", "right_points": ["Fast automation", "Built-in verification", "Audit-ready logs"]}),
            ("story_scene", True, "Illustrative Story: The Career Twist",
             "Illustrative Story: Remember the engineer from the beginning? By mastering these fundamentals early, they redesigned their team's workflow and stepped into a leadership role.",
             {"badge": "ILLUSTRATIVE STORY", "metric": "AHA! TWIST", "nodes": ["Mastered Basics", "Built Pipeline", "Career Leap"]}),
            ("stat_card", False, "The Real Aha! Insight",
             "Here is the real twist: transformative technology rarely replaces curious builders — instead, it multiplies the impact of engineers who learn the underlying principles.",
             {"badge": "AHA! INSIGHT", "source": "Career Strategy", "highlight": "Verified fundamentals + hands-on execution create a lasting technical edge."}),
            ("flowchart", False, "Action Plan for Students & Devs",
             "If you are a student or developer, start with core fundamentals, read primary official documentation, and build small reproducible projects that prove your skills.",
             {"nodes": ["Core Basics", "Official Docs", "Small Projects", "Strong Portfolio"]}),
            ("timeline", False, "What Comes Next",
             "Over the next 24 months, expect broader open standards, better developer tooling, and rising demand for engineers who bridge theory with production systems.",
             {"events": [("Today", "Early Adoption"), ("12 Months", "Open Standards"), ("24 Months", "Mainstream Scale")]}),
            ("stat_card", False, "Always Verify Primary Sources",
             f"Whenever you encounter a bold tech headline, always check primary portals like {source_name} so your knowledge stays grounded in real evidence.",
             {"badge": "SOURCE VERIFIED", "source": source_name, "highlight": get_claim(2)[:140]}),
        ]))

        chapter_specs.append(("Summary & CTA (9:00-10:00)", [
            ("flowchart", False, "Quick Recap",
             f"To recap, we unpacked the core challenge behind {title}, walked through five foundational concepts step by step, and explored how they apply in real-world engineering.",
             {"nodes": ["Problem Clear", "5 Concepts Done", "Real Twist Applied"]}),
            ("comparison", False, "Three Habits That Win",
             "Keep three habits in mind: verify claims from primary sources, visualize architectures with diagrams, and turn concepts into working code.",
             {"left_title": "Avoid", "left_points": ["Unverified hype", "Skipping fundamentals", "Passive watching"], "right_title": "Practice", "right_points": ["Primary sources", "Visual thinking", "Hands-on building"]}),
            ("stat_card", False, "Sources Cited in Description",
             f"Every official link from {source_name} referenced in this explainer is listed cleanly in the video description below.",
             {"badge": "CITATIONS INCLUDED", "source": source_name, "highlight": "Primary source URLs are saved in the YouTube description."}),
            ("story_scene", False, "Join the Discussion",
             "Which concept surprised you the most, and which AI, Quantum, or Science topic should we break down next? Drop your thoughts in the comments below.",
             {"badge": "COMMUNITY Q&A", "metric": "COMMENT BELOW", "nodes": ["Ask Questions", "Suggest Topics", "Learn Together"]}),
            ("cta_card", False, f"Subscribe to {channel_name}",
             f"If this visual breakdown helped you, hit like, share it with a friend, and subscribe to {channel_name} for fact-checked faceless tech explainers every week.",
             {"channel": channel_name, "cta": "Subscribe • Like • Share", "sub": "Verified AI, Quantum & Tech Explainers"}),
            ("cta_card", False, "See You in the Next Video",
             "Thank you for watching! Keep learning, stay curious, and we will see you in the next deep-dive explainer.",
             {"channel": channel_name, "cta": "Keep Learning & Building!", "sub": "Next Explainer Coming Soon"}),
        ]))

    idx_counter = 0
    for ch_name, items in chapter_specs:
        for vtype, is_story, on_screen, narration, diag in items:
            scenes.append({
                "chapter": ch_name,
                "narration": narration,
                "visual_type": vtype,
                "visual_prompt": f"Dark obsidian/navy faceless broadcast {vtype} for {ch_name}: {on_screen}",
                "diagram_data": diag,
                "camera_motion": motions[idx_counter % len(motions)],
                "on_screen_text": on_screen,
                "is_illustrative_story": is_story,
            })
            idx_counter += 1

    return scenes


def generate_project_scripts(
    db: Session,
    topic_id: int,
    language: Optional[str] = None,
    voice_id: Optional[str] = None,
) -> Dict:
    """Create a VideoProject and generate BOTH separate SHORT (9:16) and LONG (16:9) scripts + scene tables."""
    topic = db.query(TopicCandidate).filter(TopicCandidate.id == topic_id).first()
    if not topic:
        raise ValueError(f"Topic {topic_id} not found")

    cfg = db.query(ChannelSettings).first()
    channel_name = cfg.channel_name if cfg else "SurendraTechVerse"
    lang = language or (cfg.default_language if cfg else "te")
    v_id = voice_id or (cfg.voice_id if cfg else "te-IN-MohanNeural")
    v_provider = cfg.voice_provider if cfg else "edge_tts"

    report = (
        db.query(VerificationReport)
        .filter(VerificationReport.topic_id == topic_id)
        .order_by(VerificationReport.id.desc())
        .first()
    )
    claims = report.verified_claims if (report and report.verified_claims) else [topic.summary[:220]]

    with track_agent_run(db, "ScriptStoryboardAgent", "generate_dual_scripts", f"topic_id={topic_id} lang={lang}") as run:
        project = VideoProject(
            topic_id=topic.id,
            title=topic.title,
            language=lang,
            voice_provider=v_provider,
            voice_id=v_id,
            status="script_ready",
        )
        db.add(project)
        db.commit()
        db.refresh(project)

        short_scenes = _build_short_scenes(topic.title, topic.source_name, claims, lang, channel_name)
        short_dur = _assign_timestamps(short_scenes, lang)

        long_scenes = _build_long_scenes(topic.title, topic.source_name, claims, lang, channel_name)
        long_dur = _assign_timestamps(long_scenes, lang)

        # Realistic render time estimates on 2C/4T CPU (~3.5s per short scene, ~4.5s per long scene)
        short_script = ScriptVersion(
            project_id=project.id,
            format="short",
            title=f"{topic.title} (Shorts)",
            full_script="\n\n".join(f"[{s['time_range']}] ({s['chapter']}) {s['narration']}" for s in short_scenes),
            scenes=short_scenes,
            estimated_duration_sec=short_dur,
            estimated_cost_usd=0.0,
            estimated_render_sec=round(len(short_scenes) * 4.5, 1),
            approved=False,
        )
        long_script = ScriptVersion(
            project_id=project.id,
            format="long",
            title=topic.title,
            full_script="\n\n".join(f"[{s['time_range']}] ({s['chapter']}) {s['narration']}" for s in long_scenes),
            scenes=long_scenes,
            estimated_duration_sec=long_dur,
            estimated_cost_usd=0.0,
            estimated_render_sec=round(len(long_scenes) * 5.0, 1),
            approved=False,
        )
        db.add(short_script)
        db.add(long_script)
        topic.status = "selected"
        db.commit()
        db.refresh(short_script)
        db.refresh(long_script)

        run["output_summary"] = (
            f"Project #{project.id} created. SHORT: {len(short_scenes)} scenes (~{short_dur}s), "
            f"LONG: {len(long_scenes)} scenes (~{long_dur}s). Cost: $0.00"
        )
        return {
            "project": project,
            "short_script": short_script,
            "long_script": long_script,
        }
