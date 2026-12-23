/**
 * User-initiated Web Speech recognition & SpeechSynthesis TTS module.
 * Never records audio continuously without explicit user action.
 */
window.BlipVoice = (() => {
  let ttsEnabled = true;
  let recognition = null;
  let listening = false;

  function setTtsEnabled(enabled) {
    ttsEnabled = Boolean(enabled);
    if (!ttsEnabled && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    const btn = document.getElementById("btn-voice-toggle");
    if (btn) btn.textContent = ttsEnabled ? "TTS On" : "TTS Off";
  }

  function speak(text) {
    if (!ttsEnabled || !text || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.0;
    utter.pitch = 1.05;
    window.speechSynthesis.speak(utter);
  }

  function startSingleRecognition(onTranscript, onError) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      if (onError) onError("Speech recognition is not supported in this browser/WebView.");
      return;
    }
    if (listening && recognition) {
      recognition.stop();
      return;
    }

    recognition = new SpeechRec();
    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    listening = true;

    const micBtn = document.getElementById("btn-mic");
    if (micBtn) micBtn.classList.add("active");
    if (window.BlipMascot) window.BlipMascot.setState("LISTENING");

    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript && onTranscript) onTranscript(transcript);
    };
    recognition.onerror = (event) => {
      if (onError) onError(event.error || "Voice recognition error");
    };
    recognition.onend = () => {
      listening = false;
      if (micBtn) micBtn.classList.remove("active");
    };

    recognition.start();
  }

  return { setTtsEnabled, isTtsEnabled: () => ttsEnabled, speak, startSingleRecognition };
})();
