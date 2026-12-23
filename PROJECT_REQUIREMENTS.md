# BLIP — Project Requirements & Architecture Specification

## 1. Product Philosophy
BLIP is an AI-powered, privacy-first Android screen guidance assistant.
- **Understand the screen. Guide the user. Never control the phone.**
- Every operation on the phone is performed manually by the user.

## 2. Eight Logical Agent Modules (26 Responsibilities)
| Module | File | Consolidated Responsibilities |
|---|---|---|
| 1. Screen Understanding | `backend/app/agents/screen_understanding.py` | Screen Understanding, UI Element Detection |
| 2. Intent Understanding | `backend/app/agents/intent_understanding.py` | User Intent Understanding, Speech Recognition normalization, Voice Command Understanding |
| 3. Task Planning | `backend/app/agents/task_planning.py` | Task Planning, Context Memory, Clarification |
| 4. Privacy & Security | `backend/app/agents/privacy_security.py` | Privacy Detection, Sensitive Info Detection, Privacy Decision, Session Security |
| 5. Guidance Generation | `backend/app/agents/guidance_generation.py` | Guidance Generation, User Feedback, AI Response Validation |
| 6. Visual Guidance | `backend/app/agents/visual_guidance.py` | Visual Highlight, Mascot Behaviour, Overlay Management, Accessibility Guidance |
| 7. Progress & Recovery | `backend/app/agents/progress_recovery.py` | Task Progress Tracking, Error Recovery, Task Completion |
| 8. Voice & Conversation | `backend/app/agents/voice_conversation.py` | Text-to-Speech coordination, Conversation Management |

Shared infrastructure: `session_service.py`, `cleanup_service.py`, `config.py`.

## 3. Privacy & Security Pipeline
1. Validate frame size, base64/bytes, and image integrity in memory.
2. Preprocess grayscale image for local OCR (`ocr_service.py`).
3. Evaluate sensitive keywords (passwords, OTPs, PINs, banking, cards, recovery, government IDs, medical), regex patterns (Luhn card numbers, SSN, masked inputs, OTP codes), and OCR confidence (`privacy_service.py`).
4. **Fail-Closed**: If OCR fails, times out, or confidence is below `PRIVACY_MIN_CONFIDENCE`, block external AI processing and return `PRIVACY_PROTECTED`.
5. No permanent storage of screenshots, raw OCR text, or voice recordings.
6. Strict Pydantic `GuidanceResponse` (`extra="forbid"`) + forbidden key/phrase checks reject any executable/automation payloads.
