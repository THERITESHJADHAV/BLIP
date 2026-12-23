# BLIP — AI-Powered, Privacy-First Android Screen Guidance Assistant

**BLIP: Understand the screen. Guide the user. Never control the phone.**

BLIP observes an authorized Android screen, runs a local fail-closed privacy check before any external AI call, and guides the user step-by-step through an animated floating mascot, normalized visual highlights, directional arrows, and optional voice interaction.

---

## Core Principles

1. **Guidance Only**: BLIP never taps, clicks, types, scrolls, swipes, submits forms, or uses `AccessibilityService`, `ADB`, or `UIAutomator` for execution.
2. **Privacy First (Fail-Closed)**: Every frame passes local OCR + sensitive keyword/pattern/confidence screening before any external AI request. If OCR fails, times out, or detects sensitive/uncertain content, external AI processing is blocked.
3. **User Control**: Users can start, pause, resume, stop, minimize the mascot, toggle TTS, and initiate voice input manually.
4. **Modular Monolithic Backend**: FastAPI + Pydantic + 8 logical agent modules in Python.

---

## Project Structure

```text
blip/
├── android/                  # Minimal Kotlin Android shell (MediaProjection + dual-layer WebView overlay)
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI app + static/template serving + cleanup lifespan
│   │   ├── config.py         # Centralized Pydantic settings
│   │   ├── api/              # REST routes + WebSocket /ws/session/{session_id}
│   │   ├── agents/           # 8 logical agent modules (26 responsibilities)
│   │   ├── services/         # Session, frame, OCR, privacy, AI, guidance, cleanup
│   │   ├── models/           # Strict Pydantic contracts (GuidanceResponse, SessionRecord, messages)
│   │   └── utils/            # In-memory image validation & normalized coordinate utilities
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── templates/overlay.html
│   └── static/               # CSS, Vanilla JS (mascot, overlay, websocket, voice, app), SVG mascot
├── tests/                    # Unit, privacy, safety, agent, and API tests
├── PROJECT_REQUIREMENTS.md
├── render.yaml
└── .env.example
```

---

## Quick Start (Backend + Web Overlay)

### 1. Prerequisites
- Python 3.11+ (tested on Python 3.14)
- **Tesseract OCR** installed on the host (`tesseract` on `PATH` or `TESSERACT_CMD` in `.env`) — required for live local privacy OCR. Without Tesseract, BLIP's fail-closed privacy gate safely blocks frames from reaching external AI.
- **Gemini API Key** (`GEMINI_API_KEY` in `.env`) for live multimodal screen understanding.

### 2. Setup & Run
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
copy .env.example .env
# Edit .env to set GEMINI_API_KEY and SESSION_SECRET_KEY
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open `http://localhost:8000/overlay` to preview the interactive floating mascot and overlay, or `http://localhost:8000/health` for health status.

---

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

---

## Android Native Shell Setup

1. Open `android/` in **Android Studio** (JDK 17+ and Android SDK 34).
2. Update `BLIP_BACKEND_URL` in `android/app/build.gradle` to your deployed `https://` backend URL (default `http://10.0.2.2:8000` is for Android Emulator local testing).
3. Build and run on a device or emulator.
4. Grant **Display over other apps** and **MediaProjection** screen-capture permission when prompted.

### Platform Limitations & Honest Notes
- Android `FLAG_SECURE` windows (banking apps, incognito tabs, password managers) are blanked by the Android OS during `MediaProjection` capture; BLIP respects this and never attempts to bypass it.
- Web Speech API (`SpeechRecognition`) availability inside Android WebView depends on the device's WebView/Google app speech services; text input is always available as a fallback.

---

## API Overview

- `POST /api/session/start` — Create short-lived authenticated session
- `POST /api/session/pause` — Pause guidance
- `POST /api/session/resume` — Resume guidance
- `POST /api/session/stop` — Stop session & clear temporary context
- `GET /api/session/status` — Session state, step count, privacy counters
- `POST /api/frame` — Upload authorized screen frame (multipart or base64 JSON)
- `POST /api/voice` — Submit user-initiated voice transcript or text command
- `GET /overlay` — Serve WebView guidance overlay
- `GET /health` — Service health & configuration status
- `WS /ws/session/{session_id}?token=...` — Real-time guidance-only WebSocket stream

---

## Deployment (Render / Persistent Python VM)

Use the included `render.yaml` or deploy with:
```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
```
Ensure `HTTPS`/`WSS`, a strong `SESSION_SECRET_KEY`, `PRIVACY_FAIL_CLOSED=true`, and `GEMINI_API_KEY` are configured in environment variables, and install `tesseract-ocr` on the host image/VM.
