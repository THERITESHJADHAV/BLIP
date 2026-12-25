/**
 * Exact uploaded puppy mascot controller (layered head, body, tail + natural blinking).
 * Animates smoothly across all 11 BLIP states.
 */
window.BlipMascot = (() => {
  const VALID_STATES = new Set([
    "IDLE",
    "LISTENING",
    "OBSERVING",
    "THINKING",
    "GUIDING",
    "WAITING",
    "CLARIFYING",
    "PAUSED",
    "PRIVACY_PROTECTED",
    "COMPLETED",
    "ERROR",
  ]);

  const COLOR_MAP = {
    IDLE: "#38bdf8",
    LISTENING: "#22d3ee",
    OBSERVING: "#60a5fa",
    THINKING: "#a78bfa",
    GUIDING: "#4ade80",
    WAITING: "#93c5fd",
    CLARIFYING: "#facc15",
    PAUSED: "#94a3b8",
    PRIVACY_PROTECTED: "#f59e0b",
    COMPLETED: "#22c55e",
    ERROR: "#ef4444",
  };

  let currentState = "IDLE";
  let isBlinking = false;

  function updateEyelids() {
    const lidL = document.getElementById("puppy-lid-left");
    const lidR = document.getElementById("puppy-lid-right");
    if (!lidL || !lidR) return;

    const closed = currentState === "PAUSED" || isBlinking;
    lidL.classList.toggle("hidden", !closed);
    lidR.classList.toggle("hidden", !closed);
  }

  function scheduleNaturalBlink() {
    const delay = 2200 + Math.random() * 2200;
    window.setTimeout(() => {
      if (currentState !== "PAUSED") {
        isBlinking = true;
        updateEyelids();
        window.setTimeout(() => {
          isBlinking = false;
          updateEyelids();
        }, 150);
      }
      scheduleNaturalBlink();
    }, delay);
  }

  function setState(state) {
    const normalized = VALID_STATES.has(state) ? state : "IDLE";
    if (normalized === currentState) return;
    currentState = normalized;

    const avatar = document.getElementById("mascot-avatar");
    const badge = document.getElementById("state-badge");
    const stage = document.getElementById("puppy-stage");

    if (badge) badge.textContent = normalized;

    const color = COLOR_MAP[normalized] || "#38bdf8";
    if (avatar) {
      avatar.className = `mascot-avatar state-${normalized.toLowerCase()}`;
    }
    if (stage) {
      stage.style.filter = `drop-shadow(0 0 8px ${color}aa) drop-shadow(0 4px 10px rgba(2, 6, 23, 0.55))`;
    }
    const bubble = document.getElementById("instruction-bubble");
    if (bubble) {
      bubble.style.borderColor = `${color}66`;
    }

    updateEyelids();
  }

  document.addEventListener("DOMContentLoaded", () => {
    updateEyelids();
    scheduleNaturalBlink();
  });

  return { setState, getState: () => currentState };
})();
