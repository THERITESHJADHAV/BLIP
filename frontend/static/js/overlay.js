/**
 * Visual overlay renderer for normalized [0, 1] highlights and directional arrows.
 * Handles orientation and viewport resizing cleanly.
 */
window.BlipOverlay = (() => {
  let lastGuidance = null;

  function renderGuidance(guidance) {
    if (!guidance) return;

    // Transitional processing states (OBSERVING / THINKING): animate mascot without clearing current highlight/instruction
    if (guidance.state === "OBSERVING" || guidance.state === "THINKING") {
      if (window.BlipMascot) {
        window.BlipMascot.setState(guidance.state);
      }
      return;
    }

    lastGuidance = guidance;
    const box = document.getElementById("highlight-box");
    const label = document.getElementById("target-label");
    const arrow = document.getElementById("guidance-arrow");
    const instructionEl = document.getElementById("instruction-text");
    const privacyBadge = document.getElementById("privacy-badge");
    const progressPill = document.getElementById("progress-pill");

    if (instructionEl && guidance.instruction) {
      const changed = instructionEl.textContent !== guidance.instruction;
      instructionEl.textContent = guidance.instruction;
      if (changed) {
        const bubble = document.getElementById("instruction-bubble");
        if (bubble) {
          bubble.classList.remove("bubble-refresh");
          void bubble.offsetWidth;
          bubble.classList.add("bubble-refresh");
        }
      }
    }

    if (privacyBadge) {
      const isApproved = guidance.privacy_status === "APPROVED";
      privacyBadge.textContent = isApproved ? "Privacy OK" : "Privacy Protected";
      privacyBadge.className = `privacy-badge ${isApproved ? "approved" : "blocked"}`;
    }

    if (progressPill) {
      const step = guidance.step_index ?? 0;
      const total = guidance.total_steps_estimate;
      progressPill.textContent = total && step <= total ? `Step ${step}/${total}` : `Step ${step}`;
    }

    if (window.BlipMascot && guidance.state) {
      window.BlipMascot.setState(guidance.state);
    }

    const coords = guidance.target_coordinates;
    if (!coords || guidance.privacy_status !== "APPROVED") {
      if (box) box.classList.add("hidden");
      if (label) label.classList.add("hidden");
      if (arrow) arrow.classList.add("hidden");
      return;
    }

    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const left = Math.max(0, Math.min(1, coords.x)) * vw;
    const top = Math.max(0, Math.min(1, coords.y)) * vh;
    const width = Math.max(0.01, Math.min(1 - coords.x, coords.width)) * vw;
    const height = Math.max(0.01, Math.min(1 - coords.y, coords.height)) * vh;

    if (box) {
      box.style.left = `${left}px`;
      box.style.top = `${top}px`;
      box.style.width = `${width}px`;
      box.style.height = `${height}px`;
      box.classList.remove("hidden");
    }

    if (label) {
      if (guidance.target_label) {
        label.textContent = guidance.target_label;
        label.classList.remove("hidden");
      } else {
        label.classList.add("hidden");
      }
    }

    const arrowLayer = document.getElementById("arrow-layer");
    if (arrow && arrowLayer) {
      arrowLayer.setAttribute("viewBox", `0 0 ${vw} ${vh}`);
      const cx = left + width / 2;
      const cy = top + height / 2;
      const dir = guidance.arrow_direction || "NONE";
      if (dir === "NONE") {
        arrow.classList.add("hidden");
      } else {
        const len = Math.max(48, Math.min(vw, vh) * 0.12);
        let sx = cx;
        let sy = cy;
        let ex = cx;
        let ey = cy;
        if (dir === "DOWN") {
          ex = cx;
          ey = Math.max(12, top - 6);
          sx = cx;
          sy = Math.max(8, ey - len);
        } else if (dir === "UP") {
          ex = cx;
          ey = Math.min(vh - 12, top + height + 6);
          sx = cx;
          sy = Math.min(vh - 8, ey + len);
        } else if (dir === "RIGHT") {
          ex = Math.max(12, left - 6);
          ey = cy;
          sx = Math.max(8, ex - len);
          sy = cy;
        } else if (dir === "LEFT") {
          ex = Math.min(vw - 12, left + width + 6);
          ey = cy;
          sx = Math.min(vw - 8, ex + len);
          sy = cy;
        }
        arrow.setAttribute("d", `M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${ex.toFixed(1)} ${ey.toFixed(1)}`);
        arrow.classList.remove("hidden");
      }
    }
  }

  window.addEventListener("resize", () => {
    if (lastGuidance) renderGuidance(lastGuidance);
  });

  return { renderGuidance };
})();
