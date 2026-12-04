"use strict";

const runtimeURL = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
const sourceFiles = ["appearance", "art_themes", "astronomy_events", "browser_api", "calendar_model",
  "exporters", "localization", "theme_store", "web_studio"].map(name => name + ".py");
const project = "/calendar-studio";
const loadedCollections = new Set();
let configuration;
let engine;

async function download(path) {
  const response = await fetch("./" + path);
  if (!response.ok) throw new Error("Could not load " + path + " (" + response.status + ")");
  return new Uint8Array(await response.arrayBuffer());
}

async function start() {
  importScripts(runtimeURL + "pyodide.js");
  const runtime = await loadPyodide({indexURL: runtimeURL});
  const dependencies = (async () => {
    await runtime.loadPackage(["micropip", "pillow", "lxml", "charset-normalizer"]);
    await runtime.runPythonAsync(`
import micropip
await micropip.install(["Babel==2.16.0", "holidays==0.86", "reportlab==4.2.5",
                       "python-docx==1.1.2", "openpyxl==3.1.5", "astronomy-engine==2.1.19"])
`);
  })();
  const fonts = ["Sans", "Serif", "SansMono"].flatMap(face =>
    ["", "-Bold"].map(weight => "fonts/DejaVu" + face + weight + ".ttf"));
  const files = [...sourceFiles, "presets.json", ...fonts];
  const [, sources] = await Promise.all([dependencies, Promise.all(files.map(download))]);
  runtime.FS.mkdirTree(project + "/fonts");
  files.forEach((file, i) => runtime.FS.writeFile(project + "/" + file, sources[i]));
  runtime.runPython(`import sys
sys.path.insert(0, "${project}")
from browser_api import dispatch`);
  return runtime;
}

async function prepareArt(runtime, payload) {
  const collection = configuration.art[configuration.themes[payload.theme]?.collection];
  if (!collection || loadedCollections.has(collection)) return;
  const folder = "art/" + collection;
  const files = Array.from({length: 12}, (_, i) => String(i + 1).padStart(2, "0") + ".jpg");
  const images = await Promise.all(files.map(file => download(folder + "/" + file)));
  runtime.FS.mkdirTree(project + "/" + folder);
  files.forEach((file, i) => runtime.FS.writeFile(project + "/" + folder + "/" + file, images[i]));
  loadedCollections.add(collection);
}

async function handle({id, path, payload}) {
  try {
    const runtime = await (engine ||= start());
    if (path === "/preview" || path === "/export") await prepareArt(runtime, payload);
    runtime.globals.set("request_path", path);
    runtime.globals.set("request_json", JSON.stringify(payload));
    const result = JSON.parse(runtime.runPython("dispatch(request_path, request_json)"));
    if (!result.error && path === "/config") configuration = result;
    if (!result.error && path === "/theme") configuration.themes[result.name] = result.style;
    if (result.content) {
      const binary = atob(result.content);
      const bytes = Uint8Array.from(binary, byte => byte.charCodeAt(0));
      self.postMessage({id, result: {mime: result.mime, bytes}}, [bytes.buffer]);
    } else {
      self.postMessage({id, result});
    }
  } catch (error) {
    console.error(error);
    self.postMessage({id, error: "Calendar Studio could not process the request. " + error.message});
  }
}

let queue = Promise.resolve();
self.onmessage = event => {
  queue = queue.then(() => handle(event.data));
};
