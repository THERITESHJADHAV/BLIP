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
    const eyeLeft = document.getElementById("eye-left");
    const eyeRight = document.getElementById("eye-right");
    const antenna = document.getElementById("mascot-antenna");

    if (badge) badge.textContent = normalized;
    if (avatar) {
      avatar.className = `mascot-avatar state-${normalized.toLowerCase()}`;
    }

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
    if (eyeLeft) eyeLeft.setAttribute("fill", color);
    if (eyeRight) eyeRight.setAttribute("fill", color);
    if (antenna) antenna.setAttribute("fill", color);
  }

  function getState() {
    return currentState;
  }

  return { setState, getState };
})();
