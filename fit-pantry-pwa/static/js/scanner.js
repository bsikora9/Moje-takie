window.FitScanner = (() => {
  let instance = null;
  let running = false;

  async function stop() {
    if (instance && running) {
      try {
        await instance.stop();
        await instance.clear();
      } catch {
        // ignore
      }
    }
    running = false;
    instance = null;
  }

  async function start(elementId, onCode, onError) {
    await stop();
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      onError(
        "Kamera wymaga połączenia HTTPS (np. przez Tailscale Serve). Wpisz kod kreskowy EAN ręcznie poniżej."
      );
      return false;
    }
    if (typeof Html5Qrcode === "undefined") {
      onError("Biblioteka skanera jest niedostępna. Wpisz kod EAN ręcznie poniżej.");
      return false;
    }

    try {
      instance = new Html5Qrcode(elementId);
      running = true;
      await instance.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 240, height: 110 } },
        async (decodedText) => {
          const digits = (decodedText || "").replace(/\D/g, "");
          if (digits.length >= 8) {
            await stop();
            onCode(digits);
          }
        },
        () => {}
      );
      return true;
    } catch (err) {
      await stop();
      onError(
        "Nie udało się uruchomić kamery (brak uprawnień lub brak HTTPS). Wpisz kod EAN ręcznie poniżej."
      );
      return false;
    }
  }

  return { start, stop };
})();
