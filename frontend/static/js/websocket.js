/**
 * WebSocket client for real-time guidance-only updates.
 */
window.BlipWebSocket = (() => {
  let socket = null;
  let pingTimer = null;

  function connect(sessionId, token, onMessage, onStatus) {
    if (!sessionId || !token) return;
    if (socket) {
      socket.close();
      socket = null;
    }

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${window.location.host}/ws/session/${encodeURIComponent(sessionId)}?token=${encodeURIComponent(token)}`;
    socket = new WebSocket(url);

    socket.onopen = () => {
      if (onStatus) onStatus("connected");
      pingTimer = window.setInterval(() => {
        if (socket && socket.readyState === WebSocket.OPEN) {
          socket.send("ping");
        }
      }, 20000);
    };

    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (onMessage) onMessage(msg);
      } catch (_) {
        // Ignore malformed non-JSON messages
      }
    };

    socket.onclose = () => {
      if (pingTimer) clearInterval(pingTimer);
      if (onStatus) onStatus("disconnected");
    };
  }

  function disconnect() {
    if (pingTimer) clearInterval(pingTimer);
    if (socket) {
      socket.close();
      socket = null;
    }
  }

  return { connect, disconnect };
})();
