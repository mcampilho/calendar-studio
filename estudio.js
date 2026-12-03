"use strict";

const byId = id => document.getElementById(id);
const colorLabels = {
  background: "Fundo da página", ink: "Texto dos dias", title: "Título do calendário",
  month_title: "Títulos dos meses", outline: "Contorno", holiday: "Feriados"
};
let config;
let draft;
const focus = {};
let focusObjectUrl;
let page = 0;
let requestNumber = 0;
let timer;
let appearance;
const systemAppearance = matchMedia("(prefers-color-scheme: dark)");
const preferredAppearance = () => systemAppearance.matches ? "dark" : "light";

function paintAppearance() {
  const mode = appearance || preferredAppearance();
  document.documentElement.dataset.appearance = mode;
  const button = byId("mode");
  const action = mode === "dark" ? "Modo claro" : "Modo escuro";
  const label = config ? t(action) : action;
  button.textContent = mode === "dark" ? "☀" : "☾";
  button.title = label;
  button.setAttribute("aria-label", label);
}

byId("mode").addEventListener("click", () => {
  appearance = document.documentElement.dataset.appearance === "dark" ? "light" : "dark";
  paintAppearance();
});
systemAppearance.addEventListener("change", () => {
  if (!appearance) paintAppearance();
});
paintAppearance();

const t = name => config.strings[name] || name;
function options(id, values, selected) {
  const select = byId(id);
  const old = selected ?? select.value;
  select.replaceChildren(...values.map(([value, name]) => new Option(name, value)));
  if (values.some(([value]) => value === old)) select.value = old;
}

function regions(reset = false) {
  const country = byId("country").value;
  const labels = config.regionLabels[country] || {};
  options("region", [["", "—"], ...(config.regions[country] || []).map(code => [code, labels[code] || code])],
    reset ? "" : undefined);
}

async function setup(language, ready) {
  const response = await browserRequest("/config", {ui: language || navigator.language});
  if (!response.ok) throw new Error(await response.text());
  const first = !config;
  config = await response.json();
  document.documentElement.lang = config.ui;
  if (first && !appearance && config.appearance !== "system") appearance = config.appearance;
  paintAppearance();
  for (const node of document.querySelectorAll("[data-t]")) node.textContent = t(node.dataset.t);
  byId("image").alt = t("Pré-visualização");
  byId("prev").setAttribute("aria-label", "‹ " + t("Pré-visualização"));
  byId("next").setAttribute("aria-label", t("Pré-visualização") + " ›");
  byId("kind").setAttribute("aria-label", t("Tipo de ficheiro"));
  options("ui", Object.entries(config.uiLanguages), config.ui);
  options("lang", config.languages.map(x => [x, x]), first ? config.uiLanguages[config.ui] : undefined);
  options("presets", [["", t("Escolher composição…")], ...Object.keys(config.presets).map(n => [n, t(n)])]);
  options("country", Object.entries(config.countries).map(([name, code]) => [code, name]), first ? "PT" : undefined);
  options("layout", Object.keys(config.layouts).map(n => [n, t(n)]));
  options("theme", Object.entries(config.themeLabels));
  options("paper", config.papers.map(n => [n, n]));
  options("first", [["0", t("Segunda")], ["6", t("Domingo")]]);
  options("orientation", [["0", t("Vertical")], ["1", t("Horizontal")]]);
  regions();
  for (const [month, label] of Object.entries(config.months)) {
    if (first) {
      const row = document.createElement("label");
      const caption = document.createElement("span");
      caption.id = "monthLabel" + month;
      const file = document.createElement("input");
      file.id = "photo" + month;
      file.type = "file";
      file.accept = "image/*";
      row.append(caption, file);
      byId("monthFiles").append(row);
    }
    byId("monthLabel" + month).textContent = label;
  }
  if (first) byId("year").value = config.year;
  ready?.();
  await preview();
}

const fileCache = new WeakMap();
function encodeFile(input) {
  const file = input.files[0];
  if (!file) return Promise.resolve("");
  if (file.size > 12 * 1024 * 1024) return Promise.reject(new Error("12 MB maximum per file."));
  if (!fileCache.has(file)) {
    fileCache.set(file, new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(",", 2)[1]);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    }));
  }
  return fileCache.get(file);
}

async function data() {
  const request = Object.fromEntries(["year","lang","country","region","layout","theme","paper","first","title","kind"]
    .map(key => [key, byId(key).value]));
  const months = Object.keys(config.months);
  const [cover, csv, ...photos] = await Promise.all(["cover","csv", ...months.map(m => "photo" + m)]
    .map(id => encodeFile(byId(id))));
  return {...request, cover, csv, photos: Object.fromEntries(months.map((m, i) => [m, photos[i]])),
    page, ui: config.ui, observed: byId("observed").checked, landscape: byId("orientation").value === "1", style: draft, focus};
}

async function post(path, payload) {
  const response = await browserRequest(path, payload);
  if (!response.ok) {
    const message = response.headers.get("Content-Type").includes("json") ?
      (await response.json()).error : response.statusText;
    throw new Error(message);
  }
  return response;
}

async function preview() {
  if (!byId("year").checkValidity()) return;
  const revision = ++requestNumber;
  try {
    const result = await (await post("/preview", await data())).json();
    if (revision !== requestNumber) return;
    page = result.page;
    byId("image").src = "data:image/jpeg;base64," + result.image;
    byId("image").hidden = false;
    byId("counter").textContent = (page + 1) + " / " + result.count;
    byId("prev").disabled = page === 0;
    byId("next").disabled = page + 1 >= result.count;
    byId("status").textContent = result.notice || t("Datas assinaladas no ano") + " · " + result.dates;
  } catch (error) {
    if (revision === requestNumber) byId("status").textContent = error.message;
  }
}

function schedule() {
  requestNumber++;
  clearTimeout(timer);
  timer = setTimeout(preview, 220);
}

function focusFile(slot) {
  return byId(slot === "0" ? "cover" : "photo" + slot).files[0];
}

function activeFocus(slot) {
  if (focus[slot]) return focus[slot];
  const folder = config.art[config.themes[byId("theme").value].collection];
  const month = slot === "0" ? 5 : Number(slot);
  return (!focusFile(slot) && config.artFocus[folder]?.[month-1]) || [.5, .5];
}

function showMarker(point) {
  const [x, y] = point;
  byId("focusMarker").style.left = (x * 100) + "%";
  byId("focusMarker").style.top = (y * 100) + "%";
  byId("focusX").value = Math.round(x * 1000);
  byId("focusY").value = Math.round(y * 1000);
}

function showFocusImage() {
  const slot = byId("focusSlot").value;
  const file = focusFile(slot);
  const folder = config.art[config.themes[byId("theme").value].collection];
  const month = slot === "0" ? "05" : slot.padStart(2, "0");
  if (focusObjectUrl) URL.revokeObjectURL(focusObjectUrl);
  focusObjectUrl = file ? URL.createObjectURL(file) : undefined;
  const src = focusObjectUrl || (folder && "./art/" + encodeURIComponent(folder) + "/" + month + ".jpg");
  byId("focusStage").hidden = !src;
  byId("focusAxes").hidden = !src;
  byId("focusEmpty").hidden = Boolean(src);
  byId("resetFocus").disabled = !src;
  if (src) {
    byId("focusImage").src = src;
    showMarker(activeFocus(slot));
  } else {
    byId("focusImage").removeAttribute("src");
  }
}

function setFocus(x, y) {
  focus[byId("focusSlot").value] = [x, y];
  showMarker([x, y]);
  schedule();
}

byId("editFocus").addEventListener("click", () => {
  options("focusSlot", [["0", t("Imagem de capa…")], ...Object.entries(config.months)]);
  showFocusImage();
  byId("focusDialog").showModal();
});
byId("focusSlot").addEventListener("change", showFocusImage);
byId("focusDialog").addEventListener("close", () => {
  if (focusObjectUrl) URL.revokeObjectURL(focusObjectUrl);
  focusObjectUrl = undefined;
});
byId("focusImage").addEventListener("click", event => {
  const bounds = event.target.getBoundingClientRect();
  setFocus((event.clientX - bounds.left) / bounds.width, (event.clientY - bounds.top) / bounds.height);
});
for (const axis of ["focusX", "focusY"]) {
  byId(axis).addEventListener("input", () => setFocus(byId("focusX").value / 1000, byId("focusY").value / 1000));
}
byId("resetFocus").addEventListener("click", () => {
  delete focus[byId("focusSlot").value];
  showMarker(activeFocus(byId("focusSlot").value));
  schedule();
});

function editTheme() {
  const style = draft || config.themes[byId("theme").value];
  options("shape", config.shapes.map(n => [n, t(n)]), style.shape);
  options("font", config.fonts.map(n => [n, n]), style.font);
  const fields = [...Object.entries(colorLabels).map(([key, name]) => [key, t(name), style[key]]),
    ...style.months.map((value, i) => [String(i), config.months[i + 1], value])];
  byId("colors").replaceChildren(...fields.map(([key, name, value]) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "color";
    input.id = "color" + key;
    input.value = "#" + value;
    label.append(document.createTextNode(name), input);
    return label;
  }));
  byId("newName").value = "";
  byId("themeStatus").textContent = "";
  byId("editor").showModal();
}

function readStyle() {
  const color = key => byId("color" + key).value.slice(1);
  return {...Object.fromEntries(Object.keys(colorLabels).map(k => [k, color(k)])),
    months: Array.from({length: 12}, (_, i) => color(i)), font: byId("font").value, shape: byId("shape").value};
}

async function saveTheme(replace) {
  const source = byId("theme").value;
  const name = replace ? source : byId("newName").value.trim();
  try {
    const result = await (await post("/theme", {name, source, replace, ui: config.ui, style: readStyle()})).json();
    config.themes[result.name] = result.style;
    config.themeLabels = result.themeLabels;
    options("theme", Object.entries(config.themeLabels), result.name);
    draft = undefined;
    byId("editor").close();
    schedule();
  } catch (error) {
    byId("themeStatus").textContent = error.message;
  }
}

byId("settings").addEventListener("change", event => {
  const id = event.target.id;
  if (id === "theme" || id === "presets") {
    draft = undefined;
    for (const slot of Object.keys(focus)) if (!focusFile(slot)) delete focus[slot];
  }
  if (id === "cover") delete focus["0"];
  if (id.startsWith("photo")) delete focus[id.slice(5)];
  if (id === "country") regions(true);
  if (id === "presets" && event.target.value) {
    const [theme, layout] = config.presets[event.target.value];
    byId("theme").value = theme;
    byId("layout").value = layout;
  }
  if (id === "layout" || id === "presets") page = 0;
  if (id !== "kind") schedule();
});
byId("settings").addEventListener("input", event => {
  if (event.target.id === "year" || event.target.id === "title") schedule();
});
byId("settings").addEventListener("submit", async event => {
  event.preventDefault();
  const button = byId("export");
  button.disabled = true;
  try {
    const request = await data();
    const response = await post("/export", request);
    const href = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = href;
    link.download = "calendar-" + request.year + {PDF:".pdf", Word:".docx", Excel:".xlsx"}[request.kind];
    link.click();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  } catch (error) {
    byId("status").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
byId("clear").addEventListener("click", () => {
  for (const slot of Object.keys(focus)) delete focus[slot];
  for (const input of document.querySelectorAll('input[type="file"]')) input.value = "";
  schedule();
});
byId("prev").addEventListener("click", () => { page--; schedule(); });
byId("next").addEventListener("click", () => { page++; schedule(); });
byId("ui").addEventListener("change", () => setup(byId("ui").value).catch(showError));
byId("edit").addEventListener("click", editTheme);
byId("apply").addEventListener("click", () => { draft = readStyle(); byId("editor").close(); schedule(); });
byId("overwrite").addEventListener("click", () => saveTheme(true));
byId("saveNew").addEventListener("click", () => saveTheme(false));
function showError(error) { byId("status").textContent = error.message; }
startBrowserEditor(setup, showError);

