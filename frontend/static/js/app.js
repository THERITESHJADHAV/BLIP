/**
 * Main BLIP overlay application controller.
 */
(() => {
  const params = new URLSearchParams(window.location.search);
  let sessionId = params.get("session_id") || "";
  let sessionToken = params.get("token") || "";
  let isPaused = false;
  let lastSpokenInstruction = "";

  async function ensureSession() {
    if (sessionId && sessionToken) return true;
    const resp = await fetch("/api/session/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ voice_enabled: window.BlipVoice.isTtsEnabled() }),
    });
    if (!resp.ok) return false;
    const data = await resp.json();
    sessionId = data.session_id;
    sessionToken = data.session_token;
    return true;
  }

  function handleWsMessage(msg) {
    if (msg.type === "pong") return;
    if (msg.guidance) {
      window.BlipOverlay.renderGuidance(msg.guidance);
      if (
        msg.guidance.instruction &&
        msg.guidance.state !== "PAUSED" &&
        msg.guidance.instruction !== lastSpokenInstruction
      ) {
        lastSpokenInstruction = msg.guidance.instruction;
        window.BlipVoice.speak(msg.guidance.instruction);
      }
    }
  }

  async function sendVoiceOrText(transcript) {
    if (!transcript.trim()) return;
    const ok = await ensureSession();
    if (!ok) return;

    const resp = await fetch(`/api/voice?session_id=${encodeURIComponent(sessionId)}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${sessionToken}`,
      },
      body: JSON.stringify({ transcript, is_voice: false }),
    });
    if (resp.ok) {
      const guidance = await resp.json();
      window.BlipOverlay.renderGuidance(guidance);
      window.BlipVoice.speak(guidance.instruction);
    }
  }

  async function togglePauseResume() {
    if (!sessionId || !sessionToken) return;
    const endpoint = isPaused ? "/api/session/resume" : "/api/session/pause";
    const resp = await fetch(`${endpoint}?session_id=${encodeURIComponent(sessionId)}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${sessionToken}` },
    });
    if (resp.ok) {
      isPaused = !isPaused;
      const btn = document.getElementById("btn-pause-resume");
      if (btn) btn.textContent = isPaused ? "Resume" : "Pause";
      window.BlipMascot.setState(isPaused ? "PAUSED" : "OBSERVING");
    }
  }

  async function stopSession() {
    if (sessionId && sessionToken) {
      await fetch(`/api/session/stop?session_id=${encodeURIComponent(sessionId)}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${sessionToken}` },
      });
    }
    window.BlipWebSocket.disconnect();
    window.BlipMascot.setState("IDLE");
    window.BlipOverlay.renderGuidance({
      state: "IDLE",
      instruction: "Session stopped. Start again whenever you need help.",
      privacy_status: "APPROVED",
      target_coordinates: null,
      step_index: 0,
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    const ok = await ensureSession();
    if (ok) {
      window.BlipWebSocket.connect(sessionId, sessionToken, handleWsMessage);
    }

    const goalInput = document.getElementById("goal-input");
    const sendBtn = document.getElementById("btn-send-goal");
    const micBtn = document.getElementById("btn-mic");
    const ttsBtn = document.getElementById("btn-voice-toggle");
    const pauseBtn = document.getElementById("btn-pause-resume");
    const stopBtn = document.getElementById("btn-stop");
    const minBtn = document.getElementById("btn-minimize");
    const avatarBtn = document.getElementById("mascot-avatar");
    const bubble = document.getElementById("instruction-bubble");

    if (sendBtn && goalInput) {
      sendBtn.addEventListener("click", () => {
        const text = goalInput.value;
        goalInput.value = "";
        sendVoiceOrText(text);
      });
      goalInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          const text = goalInput.value;
          goalInput.value = "";
          sendVoiceOrText(text);
        }
      });
    }

    if (micBtn) {
      micBtn.addEventListener("click", () => {
        window.BlipVoice.startSingleRecognition(
          (transcript) => sendVoiceOrText(transcript),
          (err) => {
            const el = document.getElementById("instruction-text");
            if (el) el.textContent = `Voice note: ${err}`;
          }
        );
      });
    }

    if (ttsBtn) {
      ttsBtn.addEventListener("click", () => {
        window.BlipVoice.setTtsEnabled(!window.BlipVoice.isTtsEnabled());
      });
    }

    if (pauseBtn) pauseBtn.addEventListener("click", togglePauseResume);
    if (stopBtn) stopBtn.addEventListener("click", stopSession);

    if (minBtn && bubble) {
      minBtn.addEventListener("click", () => bubble.classList.add("minimized"));
    }
    if (avatarBtn && bubble) {
      avatarBtn.addEventListener("click", () => bubble.classList.toggle("minimized"));
    }
  });
})();
