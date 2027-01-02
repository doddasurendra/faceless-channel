import html
import os
from pathlib import Path
from typing import Dict, List, Optional
from playwright.async_api import async_playwright

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_system_browser() -> Optional[str]:
    for path in CHROME_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def _esc(val: str) -> str:
    return html.escape(str(val or ""))


def build_scene_html(scene: Dict, width: int, height: int, channel_name: str) -> str:
    """
    Build a 100% faceless dark broadcast HTML5/SVG frame.
    Bottom 24% is strictly reserved as a clean subtitle safe zone so burned-in subtitles NEVER overlap visuals.
    """
    is_vertical = height > width
    vtype = scene.get("visual_type", "stat_card")
    chapter = _esc(scene.get("chapter", "Explainer"))
    on_screen = _esc(scene.get("on_screen_text", ""))
    diag = scene.get("diagram_data") or {}
    is_story = bool(scene.get("is_illustrative_story", False))

    badge_text = _esc(diag.get("badge") or ("ILLUSTRATIVE STORY" if is_story else chapter.upper()))
    badge_color = "#FACC15" if is_story else "#38BDF8"

    # Build main visual body strictly inside the upper/middle safe canvas
    if vtype == "cinematic_title":
        title = _esc(diag.get("title") or on_screen)
        subtitle = _esc(diag.get("subtitle") or channel_name)
        body_html = f"""
        <div class="center-stack">
          <div class="pill" style="border-color:{badge_color};color:{badge_color};">{badge_text}</div>
          <h1 class="hero-title">{title}</h1>
          <div class="gold-bar"></div>
          <p class="hero-sub">{subtitle}</p>
        </div>
        """
    elif vtype == "diagram_reveal":
        steps: List[str] = diag.get("steps") or ["Step 1", "Step 2", "Step 3"]
        active_step = int(diag.get("step", 1))
        nodes_html = ""
        for idx, st in enumerate(steps, start=1):
            cls = "step-node active" if idx == active_step else ("step-node done" if idx < active_step else "step-node locked")
            status_tag = "ACTIVE" if idx == active_step else ("DONE" if idx < active_step else "NEXT")
            nodes_html += f"""
            <div class="{cls}">
              <div class="step-num">0{idx}</div>
              <div class="step-label">{_esc(st)}</div>
              <div class="step-status">{status_tag}</div>
            </div>
            """
            if idx < len(steps):
                arrow = "↓" if is_vertical else "→"
                nodes_html += f'<div class="flow-arrow">{arrow}</div>'
        body_html = f"""
        <div class="panel">
          <div class="panel-header">
            <span class="pill" style="border-color:#38BDF8;color:#38BDF8;">STEP-BY-STEP DIAGRAM ({active_step}/{len(steps)})</span>
            <h2 class="section-title">{on_screen}</h2>
          </div>
          <div class="diagram-row {'vertical' if is_vertical else 'horizontal'}">{nodes_html}</div>
        </div>
        """
    elif vtype == "comparison":
        lt = _esc(diag.get("left_title", "Legacy"))
        rt = _esc(diag.get("right_title", "Modern"))
        lp = "".join(f"<li>✕ {_esc(p)}</li>" for p in (diag.get("left_points") or []))
        rp = "".join(f"<li>✓ {_esc(p)}</li>" for p in (diag.get("right_points") or []))
        body_html = f"""
        <div class="panel">
          <div class="panel-header">
            <span class="pill" style="border-color:#F0C75E;color:#F0C75E;">COMPARISON</span>
            <h2 class="section-title">{on_screen}</h2>
          </div>
          <div class="compare-grid {'vertical' if is_vertical else 'horizontal'}">
            <div class="compare-card left">
              <h3>{lt}</h3>
              <ul>{lp}</ul>
            </div>
            <div class="compare-card right">
              <h3>{rt}</h3>
              <ul>{rp}</ul>
            </div>
          </div>
        </div>
        """
    elif vtype in ("flowchart", "story_scene"):
        nodes = diag.get("nodes") or ["Input", "Process", "Result"]
        cards = ""
        for i, n in enumerate(nodes, start=1):
            cards += f'<div class="flow-box"><span class="flow-idx">0{i}</span><span>{_esc(n)}</span></div>'
            if i < len(nodes):
                cards += f'<div class="flow-arrow">{"↓" if is_vertical else "→"}</div>'
        metric = _esc(diag.get("metric", ""))
        metric_html = f'<div class="metric-chip">{metric}</div>' if metric else ""
        body_html = f"""
        <div class="panel">
          <div class="panel-header">
            <span class="pill" style="border-color:{badge_color};color:{badge_color};">{badge_text}</span>
            {metric_html}
            <h2 class="section-title">{on_screen}</h2>
          </div>
          <div class="diagram-row {'vertical' if is_vertical else 'horizontal'}">{cards}</div>
        </div>
        """
    elif vtype == "timeline":
        events = diag.get("events") or [("Phase 1", "Foundation"), ("Phase 2", "Scale"), ("Phase 3", "Future")]
        ev_html = ""
        for label, desc in events:
            ev_html += f"""
            <div class="tl-item">
              <div class="tl-dot"></div>
              <div class="tl-phase">{_esc(label)}</div>
              <div class="tl-desc">{_esc(desc)}</div>
            </div>
            """
        body_html = f"""
        <div class="panel">
          <div class="panel-header">
            <span class="pill" style="border-color:#38BDF8;color:#38BDF8;">TIMELINE</span>
            <h2 class="section-title">{on_screen}</h2>
          </div>
          <div class="timeline-row {'vertical' if is_vertical else 'horizontal'}">{ev_html}</div>
        </div>
        """
    elif vtype == "closing_branding":
        ch = _esc(diag.get("channel") or channel_name)
        disp = _esc(diag.get("display_text") or on_screen)
        body_html = f"""
        <div class="center-stack">
          <div class="pill" style="border-color:#FACC15;color:#FACC15;">{ch} OFFICIAL</div>
          <h1 class="hero-title" style="font-size:{'44px' if is_vertical else '50px'};color:#FFFFFF;">{disp}</h1>
          <div class="gold-bar"></div>
          <div style="display:flex;gap:22px;flex-wrap:wrap;justify-content:center;margin-top:12px;">
            <div style="padding:16px 32px;border-radius:16px;background:rgba(56,189,248,0.16);border:2px solid #38BDF8;font-size:28px;font-weight:800;color:#FFFFFF;">👍 LIKE</div>
            <div style="padding:16px 32px;border-radius:16px;background:rgba(240,199,94,0.16);border:2px solid #F0C75E;font-size:28px;font-weight:800;color:#FFFFFF;">↗ SHARE</div>
            <div style="padding:16px 36px;border-radius:16px;background:linear-gradient(135deg,#DC2626,#EF4444);border:2px solid #FCA5A5;font-size:28px;font-weight:900;color:#FFFFFF;box-shadow:0 0 36px rgba(239,68,68,0.55);">🔔 SUBSCRIBE</div>
          </div>
          <p class="hero-sub" style="color:#38BDF8;font-size:26px;margin-top:8px;">{ch} YouTube Channel</p>
        </div>
        """
    elif vtype == "cta_card":
        ch = _esc(diag.get("channel") or channel_name)
        cta = _esc(diag.get("cta") or "Watch the full video on YouTube")
        sub = _esc(diag.get("sub") or "Subscribe • Like • Share")
        body_html = f"""
        <div class="center-stack">
          <div class="pill" style="border-color:#FACC15;color:#FACC15;">{ch}</div>
          <h1 class="hero-title" style="color:#FACC15;">{cta}</h1>
          <div class="gold-bar"></div>
          <p class="hero-sub">{sub}</p>
        </div>
        """
    else:
        # stat_card default
        src = _esc(diag.get("source") or "Verified Official Source")
        hl = _esc(diag.get("highlight") or on_screen)
        body_html = f"""
        <div class="panel stat-panel">
          <div class="panel-header">
            <span class="pill" style="border-color:#F0C75E;color:#F0C75E;">{badge_text}</span>
            <h2 class="section-title">{on_screen}</h2>
          </div>
          <div class="stat-quote">“{hl}”</div>
          <div class="stat-source">Verified Source: <strong>{src}</strong></div>
        </div>
        """

    title_size = "58px" if is_vertical else "68px"
    section_size = "40px" if is_vertical else "46px"
    pad_top = "100px" if is_vertical else "56px"
    pad_bottom = "470px" if is_vertical else "275px"  # Strict broadcast-safe subtitle zone!
    pad_x = "64px" if is_vertical else "100px"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    font-family: 'Nirmala UI', 'Noto Sans Telugu', 'Noto Sans Devanagari', 'Segoe UI', sans-serif;
    color: #F8FAFC;
    background: radial-gradient(circle at 20% 18%, #0E294B 0%, #08182C 45%, #07090D 100%);
    position: relative;
  }}
  .grid-bg {{
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(56, 189, 248, 0.06) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56, 189, 248, 0.06) 1px, transparent 1px);
    background-size: 64px 64px;
    pointer-events: none;
  }}
  .top-bar {{
    position: absolute; top: 28px; left: {pad_x}; right: {pad_x};
    display: flex; justify-content: space-between; align-items: center;
    font-size: 22px; letter-spacing: 1.5px; color: #94A3B8;
    border-bottom: 1px solid rgba(56,189,248,0.22);
    padding-bottom: 14px;
  }}
  .brand {{ color: #F0C75E; font-weight: 800; }}
  .chapter-tag {{ color: #38BDF8; font-weight: 700; }}
  .safe-stage {{
    position: absolute;
    inset: 0;
    padding: {pad_top} {pad_x} {pad_bottom} {pad_x};
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .subtitle-guard-zone {{
    position: absolute;
    left: 0; right: 0; bottom: 0;
    height: {pad_bottom};
    background: linear-gradient(to top, rgba(7,9,13,0.92) 0%, rgba(7,9,13,0.45) 65%, rgba(7,9,13,0) 100%);
    pointer-events: none;
  }}
  .center-stack {{
    width: 100%;
    text-align: center;
    display: flex; flex-direction: column; align-items: center; gap: 28px;
  }}
  .pill {{
    display: inline-block;
    padding: 10px 26px;
    border-radius: 999px;
    border: 2px solid #F0C75E;
    background: rgba(7, 9, 13, 0.72);
    font-size: 22px; font-weight: 800; letter-spacing: 2px;
  }}
  .hero-title {{
    font-size: {title_size};
    line-height: 1.24;
    font-weight: 800;
    color: #FFFFFF;
    text-shadow: 0 8px 30px rgba(0,0,0,0.65);
  }}
  .gold-bar {{
    width: 180px; height: 6px; border-radius: 4px;
    background: linear-gradient(90deg, #38BDF8, #F0C75E, #FACC15);
  }}
  .hero-sub {{
    font-size: 30px; color: #CBD5E1; font-weight: 600;
  }}
  .panel {{
    width: 100%;
    background: rgba(8, 24, 44, 0.78);
    border: 2px solid rgba(56, 189, 248, 0.32);
    border-radius: 28px;
    padding: 40px;
    box-shadow: 0 24px 60px rgba(0,0,0,0.55);
  }}
  .panel-header {{
    display: flex; flex-direction: column; align-items: flex-start; gap: 16px;
    margin-bottom: 32px;
  }}
  .section-title {{
    font-size: {section_size};
    font-weight: 800;
    color: #F0C75E;
    line-height: 1.25;
  }}
  .metric-chip {{
    font-size: 20px; font-weight: 800; color: #07090D;
    background: #FACC15; padding: 6px 18px; border-radius: 8px;
  }}
  .diagram-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 18px;
  }}
  .diagram-row.vertical {{ flex-direction: column; align-items: stretch; }}
  .step-node, .flow-box {{
    flex: 1;
    padding: 26px 24px;
    border-radius: 20px;
    background: rgba(7, 9, 13, 0.85);
    border: 2px solid rgba(148, 163, 184, 0.3);
    display: flex; flex-direction: column; gap: 10px;
    font-size: 28px; font-weight: 700;
  }}
  .step-node.active {{
    border-color: #FACC15;
    background: linear-gradient(135deg, rgba(250,204,21,0.18), rgba(56,189,248,0.12));
    box-shadow: 0 0 32px rgba(250,204,21,0.28);
  }}
  .step-node.done {{ border-color: #38BDF8; }}
  .step-node.locked {{ opacity: 0.45; }}
  .step-num, .flow-idx {{ font-size: 22px; color: #38BDF8; font-weight: 800; }}
  .step-status {{ font-size: 16px; letter-spacing: 2px; color: #F0C75E; font-weight: 800; }}
  .flow-arrow {{ font-size: 38px; color: #F0C75E; font-weight: 900; text-align: center; }}
  .compare-grid {{ display: flex; gap: 26px; }}
  .compare-grid.vertical {{ flex-direction: column; }}
  .compare-card {{
    flex: 1; padding: 28px; border-radius: 20px; background: rgba(7,9,13,0.82);
  }}
  .compare-card.left {{ border: 2px solid rgba(248, 113, 113, 0.45); }}
  .compare-card.right {{ border: 2px solid rgba(56, 189, 248, 0.7); }}
  .compare-card h3 {{ font-size: 32px; margin-bottom: 18px; color: #F8FAFC; }}
  .compare-card.right h3 {{ color: #38BDF8; }}
  .compare-card ul {{ list-style: none; display: flex; flex-direction: column; gap: 14px; font-size: 26px; color: #E2E8F0; }}
  .stat-quote {{
    font-size: 34px; line-height: 1.45; color: #FFFFFF; font-weight: 600;
    padding: 28px; border-left: 6px solid #F0C75E;
    background: rgba(7, 9, 13, 0.65); border-radius: 14px; margin-bottom: 24px;
  }}
  .stat-source {{ font-size: 24px; color: #38BDF8; }}
  .timeline-row {{ display: flex; gap: 24px; justify-content: space-between; }}
  .timeline-row.vertical {{ flex-direction: column; }}
  .tl-item {{
    flex: 1; padding: 24px; border-radius: 18px;
    background: rgba(7, 9, 13, 0.8); border: 2px solid rgba(56,189,248,0.35);
  }}
  .tl-dot {{ width: 16px; height: 16px; border-radius: 50%; background: #FACC15; margin-bottom: 12px; }}
  .tl-phase {{ font-size: 22px; color: #38BDF8; font-weight: 800; margin-bottom: 8px; }}
  .tl-desc {{ font-size: 28px; color: #FFFFFF; font-weight: 700; }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="top-bar">
    <span class="brand">{_esc(channel_name)}</span>
    <span class="chapter-tag">{chapter}</span>
  </div>
  <div class="safe-stage">
    {body_html}
  </div>
  <div class="subtitle-guard-zone"></div>
</body>
</html>"""


async def render_html_frames(jobs: List[Dict], width: int, height: int) -> None:
    """Render a batch of HTML strings to PNG files using one headless Chrome/Edge session."""
    if not jobs:
        return
    browser_exe = find_system_browser()
    async with async_playwright() as p:
        launch_kwargs = {"headless": True, "args": ["--no-sandbox", "--disable-gpu-sandbox"]}
        if browser_exe:
            launch_kwargs["executable_path"] = browser_exe
        browser = await p.chromium.launch(**launch_kwargs)
        try:
            page = await browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            for job in jobs:
                out_path = Path(job["output_path"])
                out_path.parent.mkdir(parents=True, exist_ok=True)
                await page.set_content(job["html"], wait_until="load")
                await page.screenshot(path=str(out_path), type="png")
        finally:
            await browser.close()
