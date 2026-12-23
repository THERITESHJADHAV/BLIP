/**
 * Visual overlay renderer for normalized [0, 1] highlights and directional arrows.
 * Handles orientation and viewport resizing cleanly.
 */
window.BlipOverlay = (() => {
  let lastGuidance = null;

  function renderGuidance(guidance) {
    lastGuidance = guidance || null;
    const box = document.getElementById("highlight-box");
    const label = document.getElementById("target-label");
    const arrow = document.getElementById("guidance-arrow");
    const instructionEl = document.getElementById("instruction-text");
    const privacyBadge = document.getElementById("privacy-badge");
    const progressPill = document.getElementById("progress-pill");

    if (!guidance) return;

    if (instructionEl && guidance.instruction) {
      instructionEl.textContent = guidance.instruction;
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

    if (arrow) {
      const cx = (coords.x + coords.width / 2) * 100;
      const cy = (coords.y + coords.height / 2) * 100;
      const dir = guidance.arrow_direction || "NONE";
      if (dir === "NONE") {
        arrow.classList.add("hidden");
      } else {
        const offsets = {
          UP: [0, 18],
          DOWN: [0, -18],
          LEFT: [18, 0],
          RIGHT: [-18, 0],
        };
        const [ox, oy] = offsets[dir] || [0, 0];
        const sx = Math.max(2, Math.min(98, cx + ox));
        const sy = Math.max(2, Math.min(98, cy + oy));
        arrow.setAttribute("d", `M ${sx} ${sy} L ${cx} ${cy}`);
        arrow.classList.remove("hidden");
      }
    }
  }

  window.addEventListener("resize", () => {
    if (lastGuidance) renderGuidance(lastGuidance);
  });

  return { renderGuidance };
})();
