/**
 * Mascot state machine & visual expression controller.
 * Supports all 11 required BLIP states.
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

  let currentState = "IDLE";

  function setState(state) {
    const normalized = VALID_STATES.has(state) ? state : "IDLE";
    currentState = normalized;

    const avatar = document.getElementById("mascot-avatar");
    const badge = document.getElementById("state-badge");

    if (badge) badge.textContent = normalized;

    const colorMap = {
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

    const color = colorMap[normalized] || "#38bdf8";
    if (avatar) {
      avatar.className = `mascot-avatar state-${normalized.toLowerCase()}`;
      avatar.style.borderColor = "transparent";
      avatar.style.boxShadow = "none";
      const img = document.getElementById("mascot-img");
      if (img) {
        img.style.filter = `drop-shadow(0 0 8px ${color}aa) drop-shadow(0 4px 10px rgba(2, 6, 23, 0.55))`;
      }
    }
  }

  function getState() {
    return currentState;
  }

  return { setState, getState };
})();
