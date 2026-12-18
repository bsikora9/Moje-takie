window.FitAPI = (() => {
  const TOKEN_KEY = "fitpantry_pin_token";
  let onUnauthorized = null;

  function getToken() {
    try {
      return localStorage.getItem(TOKEN_KEY) || "";
    } catch {
      return "";
    }
  }

  function setToken(token) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      // ignore storage errors
    }
  }

  function clearToken() {
    setToken("");
  }

  function setUnauthorizedHandler(fn) {
    onUnauthorized = fn;
  }

  async function request(path, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    const token = getToken();
    if (token) {
      headers["X-Pin-Token"] = token;
    }

    const res = await fetch(path, {
      ...options,
      headers,
      body: options.body !== undefined && typeof options.body !== "string"
        ? JSON.stringify(options.body)
        : options.body,
    });

    if (res.status === 401) {
      clearToken();
      if (onUnauthorized) onUnauthorized();
      throw new Error("Wymagany PIN");
    }

    if (!res.ok) {
      let msg = `Błąd HTTP ${res.status}`;
      try {
        const data = await res.json();
        if (data && data.detail) msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      } catch {
        // fallback msg
      }
      throw new Error(msg);
    }

    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      return res.json();
    }
    return res;
  }

  return {
    getToken,
    setToken,
    clearToken,
    setUnauthorizedHandler,
    get: (path) => request(path, { method: "GET" }),
    post: (path, body) => request(path, { method: "POST", body }),
    put: (path, body) => request(path, { method: "PUT", body }),
    patch: (path, body) => request(path, { method: "PATCH", body }),
    del: (path) => request(path, { method: "DELETE" }),
  };
})();
