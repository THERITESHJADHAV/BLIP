"""Module 2: Intent Understanding Agent.

Consolidates:
- User Intent Understanding Agent
- Speech Recognition Agent (transcript normalization)
- Voice Command Understanding Agent
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class VoiceCommand(str, Enum):
    NONE = "NONE"
    PAUSE = "PAUSE"
    RESUME = "RESUME"
    REPEAT = "REPEAT"
    STOP = "STOP"
    CLARIFY_FEEDBACK = "CLARIFY_FEEDBACK"


@dataclass(frozen=True)
class IntentResult:
    command: VoiceCommand
    cleaned_text: str
    is_task_goal: bool
    needs_clarification: bool = False
    clarification_prompt: Optional[str] = None


_PAUSE_PATTERNS = re.compile(r"^\s*(?:blip\s+)?(?:pause|wait|hold on|freeze)\s*[.!?]*\s*$", re.I)
_RESUME_PATTERNS = re.compile(r"^\s*(?:blip\s+)?(?:resume|continue|start again|unpause)\s*[.!?]*\s*$", re.I)
_REPEAT_PATTERNS = re.compile(r"^\s*(?:blip\s+)?(?:repeat|say that again|what|pardon|again)\s*[.!?]*\s*$", re.I)
_STOP_PATTERNS = re.compile(r"^\s*(?:blip\s+)?(?:stop|exit|quit|end session|cancel)\s*[.!?]*\s*$", re.I)
_CONFUSED_PATTERNS = re.compile(
    r"(?:^\s*(?:help|help me)\s*[.!?]*\s*$|\b(?:i don'?t understand|that didn'?t work|not working|i'?m confused|wrong screen)\b)",
    re.I,
)


class IntentUnderstandingAgent:
    """Interprets user speech/text into control commands or task goals."""

    def parse_input(self, raw_text: str) -> IntentResult:
        cleaned = " ".join((raw_text or "").strip().split())
        if not cleaned:
            return IntentResult(
                command=VoiceCommand.NONE,
                cleaned_text="",
                is_task_goal=False,
                needs_clarification=True,
                clarification_prompt="I didn't catch that. What would you like help finding or doing?",
            )

        if _PAUSE_PATTERNS.match(cleaned):
            return IntentResult(command=VoiceCommand.PAUSE, cleaned_text=cleaned, is_task_goal=False)
        if _RESUME_PATTERNS.match(cleaned):
            return IntentResult(command=VoiceCommand.RESUME, cleaned_text=cleaned, is_task_goal=False)
        if _REPEAT_PATTERNS.match(cleaned):
            return IntentResult(command=VoiceCommand.REPEAT, cleaned_text=cleaned, is_task_goal=False)
        if _STOP_PATTERNS.match(cleaned):
            return IntentResult(command=VoiceCommand.STOP, cleaned_text=cleaned, is_task_goal=False)
        if _CONFUSED_PATTERNS.search(cleaned):
            return IntentResult(command=VoiceCommand.CLARIFY_FEEDBACK, cleaned_text=cleaned, is_task_goal=False)

        if len(cleaned) < 4:
            return IntentResult(
                command=VoiceCommand.NONE,
                cleaned_text=cleaned,
                is_task_goal=False,
                needs_clarification=True,
                clarification_prompt="Could you describe your goal in a few more words?",
            )

        return IntentResult(command=VoiceCommand.NONE, cleaned_text=cleaned, is_task_goal=True)


intent_understanding_agent = IntentUnderstandingAgent()
