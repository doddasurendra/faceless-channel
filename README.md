# 100% Faceless Agent-Driven AI YouTube Automation Platform

Built for **SurendraTechVerse** (configurable) with **Telugu** as the default language (plus English & Hindi), **100% faceless dark broadcast visuals**, and **`$0.00` Free-First local defaults** stored safely on **`D:\FacelessYT\`**.

## Quick Start
1. Double-click or run in PowerShell:
   ```powershell
   powershell -ExecutionPolicy Bypass -File D:\FacelessYT\start_platform.ps1
   ```
2. Open the React Control Center: `http://127.0.0.1:5173`
3. FastAPI Swagger Docs: `http://127.0.0.1:8000/docs`

## Architecture
- **Backend**: `D:\FacelessYT\backend\` (FastAPI, SQLite, APScheduler IST, Edge TTS, Playwright Headless Chrome/Edge, FFmpeg/ffprobe, YouTube Data API v3 + OAuth 2.0)
- **Frontend**: `D:\FacelessYT\frontend\` (React, TypeScript, Tailwind CSS — 12-tab Control Center)
- **Storage**: `D:\FacelessYT\storage\` (DB, per-scene caches, voiceovers, thumbnails, exports, temp)
- **Python Environment**: `D:\venvs\faceless-yt\`

## Safety & Guardrails
- **100% Faceless**: Zero presenter photos, talking-head boxes, or AI avatars anywhere.
- **Fresh Generation Only**: Every topic gets freshly generated scenes and timelines; per-scene caching only accelerates single-scene edits within the same project.
- **Mandatory Human Approval Gates**: Never uploads to YouTube, posts comments, or spends paid API credits without explicit human approval.
- **Disk Safety**: Automatically uses `D:\` (most free space) and redirects `TEMP`/`TMP` away from full `C:\`.
