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
    page, ui: config.ui, showHolidays: byId("showHolidays").checked,
    showMoon: byId("showMoon").checked, showSeasons: byId("showSeasons").checked,
    showDetails: byId("showDetails").checked, detailsFormat: byId("detailsFormat").value, observed: byId("observed").checked, landscape: byId("orientation").value === "1", style: draft, focus};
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

const themeImageURL = image => "/art?image=" + encodeURIComponent(image);
const collectionImageURL = (folder, month) => "./art/" + encodeURIComponent(folder) + "/" + month + ".jpg";

function activeFocus(slot) {
  if (focus[slot]) return focus[slot];
  if (focusFile(slot)) return [.5, .5];
  const style = config.themes[byId("theme").value];
  const folder = config.art[style.collection];
  const month = slot === "0" ? 5 : Number(slot);
  const ownImage = style.artwork?.[month];
  return (ownImage ? ownImage.focus : config.artFocus[folder]?.[month-1]) || [.5, .5];
}

function showMarker(point) {
  const [x, y] = point;
  byId("focusMarker").style.left = (x * 100) + "%";
  byId("focusMarker").style.top = (y * 100) + "%";
  byId("focusX").value = Math.round(x * 1000);
  byId("focusY").value = Math.round(y * 1000);
  updateFocusCrops();
}

function updateFocusCrops() {
  const image = byId("focusImage");
  if (byId("focusStage").hidden || !image.complete || !image.naturalWidth) return;
  const point = activeFocus(byId("focusSlot").value);
  paintArtworkCrops(image, point, ["focusCropWide", "focusCropTall"]);
  byId("focusCrops").hidden = false;
}

byId("focusImage").addEventListener("load", updateFocusCrops);
byId("focusImage").addEventListener("error", () => { byId("focusCrops").hidden = true; });

function showFocusImage() {
  const slot = byId("focusSlot").value;
  const file = focusFile(slot);
  const style = config.themes[byId("theme").value];
  const folder = config.art[style.collection];
  const month = slot === "0" ? "05" : slot.padStart(2, "0");
  const ownImage = style.artwork?.[Number(month)];
  if (focusObjectUrl) URL.revokeObjectURL(focusObjectUrl);
  focusObjectUrl = file ? URL.createObjectURL(file) : undefined;
  const src = focusObjectUrl || (ownImage && themeImageURL(ownImage.image)) ||
    (folder && collectionImageURL(folder, month));
  byId("focusStage").hidden = !src;
  byId("focusCrops").hidden = true;
  byId("focusAxes").hidden = !src;
  byId("focusEmpty").hidden = Boolean(src);
  byId("resetFocus").disabled = !src;
  if (src) {
    byId("focusImage").alt = byId("focusSlot").selectedOptions[0].textContent;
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
  byId("focusThemeName").textContent = byId("theme").selectedOptions[0].textContent;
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

let editorArtwork = {};
let originalArtwork = {};
let artworkMonth = "1";
let editorCollection;
let artworkURL;
let themeSavePending = false;
let themePage = 0;
let themePreviewRevision = 0;
let themePreviewTimer;
const encodedThemeImages = new WeakMap();

function themePageForMonth(month) {
  return Math.floor((Number(month) - 1) / config.layouts[byId("layout").value][0]);
}

function selectThemeTab(tab) {
  for (const id of ["themeStyleTab", "themeArtTab"]) {
    const button = byId(id);
    const active = id === tab;
    button.setAttribute("aria-selected", String(active));
    button.tabIndex = active ? 0 : -1;
    byId(button.getAttribute("aria-controls")).hidden = !active;
  }
}

for (const id of ["themeStyleTab", "themeArtTab"]) {
  byId(id).addEventListener("click", () => selectThemeTab(id));
  byId(id).addEventListener("keydown", event => {
    if (!config.themeArtwork || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    let next;
    if (event.key === "Home") next = "themeStyleTab";
    else if (event.key === "End") next = "themeArtTab";
    else next = id === "themeStyleTab" ? "themeArtTab" : "themeStyleTab";
    selectThemeTab(next);
    byId(next).focus();
  });
}

function queueThemePreview() {
  if (!byId("editor").open) return;
  const revision = ++themePreviewRevision;
  clearTimeout(themePreviewTimer);
  themePreviewTimer = setTimeout(() => refreshThemePreview(revision), 220);
}

async function refreshThemePreview(revision) {
  try {
    const request = await data();
    request.page = themePage;
    request.style = readStyle();
    if (config.themeArtwork) {
      request.themeDraft = {inheritArtwork: byId("themeInherit").checked, artwork: await editedArtwork()};
      request.focus = Object.fromEntries(Object.entries(request.focus).filter(([slot]) => focusFile(slot)));
    }
    if (revision !== themePreviewRevision || !byId("editor").open) return;
    const result = await (await post("/preview", request)).json();
    if (revision !== themePreviewRevision || !byId("editor").open) return;
    themePage = result.page;
    const image = byId("themePreviewImage");
    image.src = "data:image/jpeg;base64," + result.image;
    image.hidden = false;
    byId("themePreviewPage").textContent = (themePage + 1) + " / " + result.count;
    byId("themePreviewPrev").disabled = themePage === 0;
    byId("themePreviewNext").disabled = themePage + 1 >= result.count;
    byId("themePreviewStatus").textContent = "";
  } catch (error) {
    if (revision === themePreviewRevision && byId("editor").open) {
      byId("themePreviewStatus").textContent = error.message;
    }
  }
}

for (const [id, delta] of [["themePreviewPrev", -1], ["themePreviewNext", 1]]) {
  byId(id).addEventListener("click", () => {
    themePage += delta;
    queueThemePreview();
  });
}
byId("themeStyle").addEventListener("input", queueThemePreview);
byId("themeStyle").addEventListener("change", queueThemePreview);
byId("themeInherit").addEventListener("change", renderArtworkEditor);

function releaseArtworkURL() {
  if (artworkURL) URL.revokeObjectURL(artworkURL);
  artworkURL = undefined;
}

function visibleArtwork(month) {
  const item = editorArtwork[month];
  if (item) return item;
  if (editorCollection && byId("themeInherit").checked) return {inherit: true};
}

function renderArtworkEditor() {
  themePage = themePageForMonth(artworkMonth);
  queueThemePreview();
  const item = visibleArtwork(artworkMonth);
  for (const button of byId("themeMonths").children) {
    const month = button.value;
    button.textContent = config.months[month] + (visibleArtwork(month) ? " ✓" : "");
    button.setAttribute("aria-pressed", String(month === artworkMonth));
  }
  releaseArtworkURL();
  const image = byId("themeArtImage");
  artworkURL = item?.file ? URL.createObjectURL(item.file) : undefined;
  const src = artworkURL || (item?.image && themeImageURL(item.image)) ||
    (item?.inherit && collectionImageURL(editorCollection, artworkMonth.padStart(2, "0")));
  byId("themeArtStage").hidden = !src;
  byId("themeArtAxes").hidden = !src;
  byId("themeArtCrops").hidden = true;
  byId("themeArtEmpty").hidden = Boolean(src);
  byId("themeRemove").disabled = !editorArtwork[artworkMonth];
  byId("themeReset").disabled = !editorArtwork[artworkMonth];
  if (src) {
    image.alt = config.months[artworkMonth];
    image.src = src;
    if (image.complete) updateArtworkCrops();
  } else {
    image.removeAttribute("src");
  }
}

function updateArtworkCrops() {
  const image = byId("themeArtImage");
  const item = visibleArtwork(artworkMonth);
  if (!item || !image.naturalWidth) return;
  const saved = item.inherit ? config.artFocus[editorCollection]?.[Number(artworkMonth) - 1] : null;
  const [x, y] = item.focus || saved || [.5, .5];
  byId("themeArtMarker").style.left = (100 * x) + "%";
  byId("themeArtMarker").style.top = (100 * y) + "%";
  byId("themeArtX").value = Math.round(x * 1000);
  byId("themeArtY").value = Math.round(y * 1000);
  byId("themeArtCrops").hidden = false;
  paintArtworkCrops(image, [x, y], ["themeCropWide", "themeCropTall"]);
}

function paintArtworkCrops(image, [x, y], canvasIds) {
  for (const id of canvasIds) {
    const canvas = byId(id);
    const {width, height} = canvas;
    const iw = image.naturalWidth, ih = image.naturalHeight;
    const scale = Math.max(width / iw, height / ih);
    const w = width / scale, h = height / scale;
    const left = Math.min(Math.max(iw * x - w / 2, 0), Math.max(0, iw - w));
    const top = Math.min(Math.max(ih * y - h / 2, 0), Math.max(0, ih - h));
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(image, left, top, w, h, 0, 0, width, height);
  }
}

function setArtworkFocus(point) {
  const item = visibleArtwork(artworkMonth);
  if (!item) return;
  if (point === null && item.inherit) delete editorArtwork[artworkMonth];
  else editorArtwork[artworkMonth] = {...item, focus: point};
  byId("themeRemove").disabled = !editorArtwork[artworkMonth];
  byId("themeReset").disabled = !editorArtwork[artworkMonth];
  updateArtworkCrops();
  themePage = themePageForMonth(artworkMonth);
  queueThemePreview();
}

byId("themeArtImage").addEventListener("load", updateArtworkCrops);
byId("themeArtImage").addEventListener("click", event => {
  const rect = event.target.getBoundingClientRect();
  const clamp = value => Math.max(0, Math.min(1, value));
  setArtworkFocus([clamp((event.clientX - rect.left) / rect.width),
    clamp((event.clientY - rect.top) / rect.height)]);
});
for (const id of ["themeArtX", "themeArtY"]) {
  byId(id).addEventListener("input", () =>
    setArtworkFocus([byId("themeArtX").value / 1000, byId("themeArtY").value / 1000]));
}
byId("themeReset").addEventListener("click", () => setArtworkFocus(null));
byId("themeRemove").addEventListener("click", () => {
  delete editorArtwork[artworkMonth];
  renderArtworkEditor();
});
byId("themeImageFile").addEventListener("change", event => {
  const input = event.target;
  const file = input.files[0];
  if (file) {
    editorArtwork[artworkMonth] = {file, focus: null};
    renderArtworkEditor();
  }
  input.value = "";
});
byId("themeImageBatch").addEventListener("change", event => {
  const input = event.target;
  const files = Array.from(input.files);
  input.value = "";
  if (files.length !== 12) {
    byId("themeStatus").textContent = t("Selecione exatamente 12 imagens.");
    return;
  }
  files.sort((a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase(), "en", {numeric: false}));
  editorArtwork = Object.fromEntries(files.map((file, index) => [index + 1, {file, focus: null}]));
  byId("themeStatus").textContent = "";
  renderArtworkEditor();
});
byId("editor").addEventListener("close", () => {
  clearTimeout(themePreviewTimer);
  themePreviewRevision++;
  releaseArtworkURL();
});

async function encodeThemeImage(file) {
  const image = await createImageBitmap(file);
  try {
    const scale = Math.min(1, 1800 / Math.max(image.width, image.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.width * scale));
    canvas.height = Math.max(1, Math.round(image.height * scale));
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", .94).split(",", 2)[1];
  } finally {
    image.close();
  }
}

async function editedArtwork() {
  const changes = {};
  const artwork = editorArtwork;
  const original = originalArtwork;
  const edited = Object.entries({...original, ...artwork}).filter(([month]) => artwork[month] !== original[month]);
  for (const [month] of edited) {
    const item = artwork[month];
    if (!item) {
      changes[month] = null;
    } else {
      if (item.file && !encodedThemeImages.has(item.file)) {
        encodedThemeImages.set(item.file, encodeThemeImage(item.file));
      }
      changes[month] = {focus: item.focus, inherit: item.inherit === true,
        upload: item.file ? await encodedThemeImages.get(item.file) : ""};
    }
  }
  return changes;
}

function editTheme() {
  const style = draft || config.themes[byId("theme").value];
  options("shape", config.shapes.map(n => [n, t(n)]), style.shape);
  options("font", config.fonts.map(n => [n, n]), style.font);
  const colorField = ([key, name, value]) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "color";
    input.id = "color" + key;
    input.value = "#" + value;
    label.append(document.createTextNode(name), input);
    return label;
  };
  byId("colors").replaceChildren(...Object.entries(colorLabels)
    .map(([key, name]) => colorField([key, t(name), style[key]])));
  byId("monthColors").replaceChildren(...style.months
    .map((value, i) => colorField([String(i), config.months[i + 1], value])));
  const themeKey = byId("theme").value;
  const themeName = config.themeLabels[themeKey] || themeKey;
  byId("newName").value = themeName;
  byId("themePreviewName").textContent = themeName;
  const action = config.themeChanges?.[themeKey];
  const deleteButton = byId("deleteTheme");
  deleteButton.hidden = !action;
  if (action) deleteButton.textContent = t(action === "restore" ? "Repor tema original…" : "Apagar tema…");
  byId("themeStatus").textContent = "";
  byId("themePreviewStatus").textContent = "";
  byId("themePreviewImage").alt = t("Pré-visualização");
  byId("themePreviewImage").hidden = true;
  byId("themePreviewPage").textContent = "";
  byId("themePreviewPrev").disabled = true;
  byId("themePreviewNext").disabled = true;
  byId("themePreviewPrev").setAttribute("aria-label", "‹ " + t("Pré-visualização"));
  byId("themePreviewNext").setAttribute("aria-label", t("Pré-visualização") + " ›");
  byId("themeArtTab").hidden = !config.themeArtwork;
  selectThemeTab("themeStyleTab");
  if (config.themeArtwork) {
    const source = config.themes[themeKey];
    editorCollection = config.art[source.collection];
    originalArtwork = source.artwork || {};
    editorArtwork = {...originalArtwork};
    artworkMonth = String(Math.min(page * config.layouts[byId("layout").value][0] + 1, 12));
    byId("themeInherit").checked = Boolean(source.collection);
    byId("themeInheritRow").hidden = !source.collection;
    byId("themeMonths").replaceChildren(...Object.keys(config.months).map(month => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.value = month;
      button.addEventListener("click", () => { artworkMonth = month; renderArtworkEditor(); });
      return button;
    }));
    renderArtworkEditor();
  }
  themePage = page;
  byId("editor").showModal();
  queueThemePreview();
}

function readStyle() {
  const color = key => byId("color" + key).value.slice(1);
  return {...Object.fromEntries(Object.keys(colorLabels).map(k => [k, color(k)])),
    months: Array.from({length: 12}, (_, i) => color(i)), font: byId("font").value, shape: byId("shape").value};
}

async function saveTheme(replace) {
  if (themeSavePending) return;
  const source = byId("theme").value;
  const name = replace ? source : byId("newName").value.trim();
  const payload = {name, source, replace, ui: config.ui, style: readStyle()};
  themeSavePending = true;
  try {
    if (config.themeArtwork) {
      payload.inheritArtwork = byId("themeInherit").checked;
      payload.artwork = await editedArtwork();
    }
    const result = await (await post("/theme", payload)).json();
    config.themes[result.name] = result.style;
    config.themeLabels = result.themeLabels;
    config.themeChanges = result.themeChanges;
    options("theme", Object.entries(config.themeLabels), result.name);
    draft = undefined;
    for (const slot of Object.keys(focus)) if (!focusFile(slot)) delete focus[slot];
    byId("editor").close();
    schedule();
  } catch (error) {
    byId("themeStatus").textContent = error.message;
  } finally {
    themeSavePending = false;
  }
}

byId("deleteTheme").addEventListener("click", async () => {
  const name = byId("theme").value;
  const action = config.themeChanges?.[name];
  if (!action || themeSavePending) return;
  const question = action === "restore"
    ? "Repor o tema original «{name}»? As alterações guardadas serão removidas."
    : "Apagar o tema personalizado «{name}»?";
  if (!confirm(t(question).replace("{name}", () => config.themeLabels[name]))) return;
  themeSavePending = true;
  try {
    const result = await (await post("/theme/delete", {name, ui: config.ui})).json();
    if (result.style) config.themes[name] = result.style;
    else delete config.themes[name];
    config.themeLabels = result.themeLabels;
    config.themeChanges = result.themeChanges;
    options("theme", Object.entries(config.themeLabels), result.style ? name : "Bosque");
    draft = undefined;
    for (const slot of Object.keys(focus)) if (!focusFile(slot)) delete focus[slot];
    byId("editor").close();
    schedule();
  } catch (error) {
    byId("themeStatus").textContent = error.message;
  } finally {
    themeSavePending = false;
  }
});

byId("settings").addEventListener("change", event => {
  const id = event.target.id;
  if (id === "theme" || id === "presets") {
    draft = undefined;
    for (const slot of Object.keys(focus)) if (!focusFile(slot)) delete focus[slot];
  }
  if (id === "cover") delete focus["0"];
  if (id.startsWith("photo")) delete focus[id.slice(5)];
  if (id === "country") regions(true);
  if (id === "showDetails") byId("detailsFormat").disabled = !event.target.checked;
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

