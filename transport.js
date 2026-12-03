"use strict";

const browserEngine = new Worker("./worker.js");
const browserPending = new Map();
const themeStorageKey = "calendar-studio:themes";
let browserRequestId = 0;
let browserFailure;

browserEngine.addEventListener("message", ({data: {id, result, error}}) => {
  const request = browserPending.get(id);
  if (!request) return;
  browserPending.delete(id);
  if (error || result.error) request.reject(new Error(error || result.error));
  else request.resolve(result);
});

browserEngine.addEventListener("error", event => {
  browserFailure = new Error(event.message || "Calendar Studio could not start.");
  for (const {reject} of browserPending.values()) reject(browserFailure);
  browserPending.clear();
});

async function browserRequest(path, payload) {
  if (browserFailure) throw browserFailure;
  if (path === "/config") {
    let saved = "{}";
    try {
      const stored = JSON.parse(localStorage.getItem(themeStorageKey));
      if (stored && typeof stored === "object" && !Array.isArray(stored)) saved = JSON.stringify(stored);
    } catch { /* Continue with built-in themes when storage is unavailable. */ }
    payload = {...payload, saved};
  }
  const id = ++browserRequestId;
  const result = await new Promise((resolve, reject) => {
    browserPending.set(id, {resolve, reject});
    browserEngine.postMessage({id, path, payload});
  });
  if (path === "/theme") {
    try {
      localStorage.setItem(themeStorageKey, result.saved);
    } catch {
      return Response.json({error: "Browser storage is unavailable. The theme could not be saved permanently."},
        {status: 400});
    }
  }
  if (path === "/export") return new Response(result.bytes, {headers: {"Content-Type": result.mime}});
  return Response.json(result);
}

async function startBrowserEditor(setup, showError) {
  const controls = Array.from(document.querySelectorAll("form button, form input, form select, #ui"));
  const enabled = controls.filter(control => !control.disabled);
  for (const control of enabled) control.disabled = true;
  document.getElementById("status").textContent = navigator.language.startsWith("pt")
    ? "A carregar o editor no navegador…" : "Loading the browser editor…";
  try {
    // Setup renders the first preview, which needs the configured controls enabled.
    await setup(undefined, () => {
      for (const control of enabled) control.disabled = false;
    });
  } catch (error) {
    showError(error);
  }
}
