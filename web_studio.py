import argparse
import base64
import binascii
import json
import webbrowser
from dataclasses import replace
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from io import BytesIO, StringIO
from threading import Timer
from urllib.parse import parse_qs, urlsplit

from appearance import APPEARANCES
from exporters import EXPORTERS
from localization import LANGUAGE_CODES, TABLE, translate, ui_code
from calendar_model import ART_COLLECTIONS, ART_FOCUS, THEMES, Design, LANG, LAYOUT, PAPER, collection_artwork, countries, image_stream, read_holidays, region_labels, render, supported
from calendar_model import theme_labels, theme_names, theme_settings
from PIL import Image

from theme_store import FONTS, SHAPES, artwork_path, delete_theme, normalize_theme, read_themes, save_theme, store_artwork

ROOT = Path(__file__).resolve().parent
LIMIT = 36 * 1024 * 1024
MIMES = {"PDF": "application/pdf", "Word": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         "Excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def theme_changes():
    return {name: "restore" if name in THEMES else "delete" for name in read_themes()}


def upload(encoded):
    return base64.b64decode(encoded, validate=True) if encoded else b""


def edit_artwork(original, changes, collection, import_image):
    if not isinstance(changes, dict) or set(changes) - {str(month) for month in range(1, 13)}:
        raise ValueError("Invalid artwork months")
    artwork = original.copy()
    for month, change in changes.items():
        if change is None:
            artwork.pop(month, None)
            continue
        if not isinstance(change, dict):
            raise ValueError("Invalid artwork")
        point = change.get("focus")
        if point is not None and (not isinstance(point, list) or len(point) != 2 or
                                  any(type(value) not in (int, float) or not 0 <= value <= 1 for value in point)):
            raise ValueError("Invalid focal point")
        image = artwork.get(month, {}).get("image")
        if change.get("upload"):
            image = import_image(upload(change["upload"]))
        elif change.get("inherit"):
            source = collection_artwork(collection, int(month))
            if source:
                image = import_image(source)
        if not image:
            raise ValueError("Missing theme image")
        artwork[month] = {"image": image, "focus": point}
    return artwork


def preview_theme(design, draft):
    artwork = edit_artwork(design.style.get("artwork", {}), draft.get("artwork", {}),
                           design.style["collection"], lambda image: image)
    images = {}
    for month, item in artwork.items():
        image = item["image"]
        if isinstance(image, str):
            image = artwork_path(image)
            if not image or not image.is_file():
                continue
        images[month] = (image, item.get("focus"))
    style = {**design.style, "collection": design.style["collection"] if draft.get("inheritArtwork") else ""}
    return replace(design, override=style, artwork_draft=images)


def create_design(payload, language):
    year = int(payload["year"])
    if not 1 <= year <= 9999:
        raise ValueError(translate(language, "Introduza um ano entre 1 e 9999."))
    country = payload["country"]
    catalog = {code: name for name, code in countries(language).items()}
    region = payload.get("region", "")
    if country not in catalog or (region and region not in supported().get(country, [])):
        raise ValueError("Invalid country or region")
    name = payload["theme"]
    selection = theme_settings(name)
    if payload.get("style"):
        selection = normalize_theme({**selection, **payload["style"], "collection": selection["collection"],
                                     "artwork": selection.get("artwork", {})})
    lang, layout, paper = (payload[key] for key in ("lang", "layout", "paper"))
    if lang not in LANG or layout not in LAYOUT or paper not in PAPER:
        raise ValueError("Invalid language, layout or paper")
    show_holidays = bool(payload.get("showHolidays", True))
    dates, notice = {}, ""
    if show_holidays:
        csv_data = upload(payload.get("csv"))
        csv_path = StringIO(csv_data.decode("utf-8-sig")) if csv_data else ""
        dates, notice = read_holidays(year, country, region, lang, bool(payload.get("observed")), csv_path)
    photos = {month: upload(data)
              for month in range(1, 13) if (data := payload.get("photos", {}).get(str(month)))}
    cover = upload(payload.get("cover"))
    focus = {}
    for key, point in payload.get("focus", {}).items():
        slot = int(key)
        if (not 0 <= slot <= 12 or not isinstance(point, list) or len(point) != 2 or
                any(type(value) not in (int, float) or not 0 <= value <= 1 for value in point)):
            raise ValueError("Invalid focal point")
        focus[slot] = tuple(point)
    region_name = region_labels(country, language).get(region, "")
    label = catalog[country] + (f" · {region_name}" if region_name else "")
    return Design(year, label, lang, 6 if payload.get("first") == "6" else 0,
                  layout, name, paper, bool(payload.get("landscape")), str(payload.get("title", ""))[:100],
                  cover, photos, dates, translate(language, notice), selection, focus,
                  show_holidays=show_holidays, show_moon=bool(payload.get("showMoon")),
                  show_seasons=bool(payload.get("showSeasons")), show_details=bool(payload.get("showDetails", True)),
                  group_details=payload.get("detailsFormat") == "category")


class CalendarServer(HTTPServer):
    def __init__(self, address, language, appearance="system"):
        super().__init__(address, Handler)
        self.language = language
        self.appearance = appearance


class Handler(BaseHTTPRequestHandler):
    def send(self, body, content_type, status=HTTPStatus.OK, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' blob: data:; style-src 'self'; object-src 'none'; frame-ancestors 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def json(self, data, status=HTTPStatus.OK):
        self.send(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def trusted(self, mutation=False):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        return self.headers.get("Host") in hosts and (
            not mutation or self.headers.get("Origin") in {f"http://{h}" for h in hosts}
        )

    def do_GET(self):
        if not self.trusted():
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        url = urlsplit(self.path)
        if url.path == "/art":
            params = parse_qs(url.query)
            image_id = params.get("image", [""])[0]
            if image_id:
                path = artwork_path(image_id)
                if path and path.is_file():
                    self.send(path.read_bytes(), "image/jpeg")
                else:
                    self.send_error(HTTPStatus.NOT_FOUND)
                return
            folder = params.get("collection", [""])[0]
            month = params.get("month", [""])[0]
            if folder in ART_COLLECTIONS.values() and month in {f"{i:02}" for i in range(1, 13)}:
                path = ROOT / "art" / folder / f"{month}.jpg"
                if path.is_file():
                    self.send(path.read_bytes(), "image/jpeg")
                    return
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if url.path == "/config":
            from babel.dates import get_month_names
            from calendar_studio import PRESETS
            code = ui_code(parse_qs(url.query).get("ui", [self.server.language])[0])
            self.json(dict(ui=code, appearance=self.server.appearance, themeArtwork=True, strings={key: translate(code, key) for key in TABLE},
                           uiLanguages=LANGUAGE_CODES, languages=list(LANG), countries=countries(code),
                           regions=supported(), regionLabels={"PT": region_labels("PT", code)},
                           layouts=dict(LAYOUT), papers=list(PAPER), presets=PRESETS,
                           fonts=FONTS, shapes=SHAPES, art=ART_COLLECTIONS, artFocus=ART_FOCUS, months=dict(get_month_names(locale=code)),
                           themeChanges=theme_changes(), themeLabels=theme_labels(code), themes={key: theme_settings(key) for key in theme_names()},
                           year=min(date.today().year + 1, 9999)))
            return
        routes = {"/": ("index.html", "text/html"), "/estudio.js": ("estudio.js", "text/javascript"),
                  "/estudio.css": ("estudio.css", "text/css")}
        if url.path not in routes:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        name, content_type = routes[url.path]
        self.send((ROOT / "web" / name).read_bytes(), content_type + "; charset=utf-8")

    def do_POST(self):
        if not self.trusted(mutation=True):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= LIMIT:
                self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            payload = json.loads(self.rfile.read(length))
            if self.path == "/theme":
                existing = theme_settings(payload["source"])
                collection = existing["collection"] if payload.get("inheritArtwork") is not False else ""
                artwork = edit_artwork(existing.get("artwork", {}), payload.get("artwork", {}),
                                       existing["collection"], store_artwork)
                style = {**payload["style"], "collection": collection, "artwork": artwork}
                name = save_theme(payload["name"], style, replace=payload.get("replace") is True
                                  and payload["name"] == payload["source"])
                self.json(dict(name=name, style=theme_settings(name), themeChanges=theme_changes(),
                               themeLabels=theme_labels(ui_code(payload.get("ui")))))
                return
            if self.path == "/theme/delete":
                name = payload["name"]
                delete_theme(name)
                style = theme_settings(name) if name in THEMES else None
                self.json(dict(name=name, style=style, themeChanges=theme_changes(),
                               themeLabels=theme_labels(ui_code(payload.get("ui")))))
                return
            if self.path not in {"/preview", "/export"}:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            design = create_design(payload, ui_code(payload.get("ui")))
            if self.path == "/preview":
                draft = payload.get("themeDraft")
                if draft is not None:
                    design = preview_theme(design, draft)
                page = min(design.page_count - 1, max(0, int(payload.get("page", 0))))
                width = 480 if draft is not None else 950
                self.json(dict(image=base64.b64encode(image_stream(render(design, page, width)).read()).decode(),
                               count=design.page_count, dates=design.marked_date_count, notice=design.display_notice, page=page))
            else:
                kind = payload["kind"]
                suffix, writer = EXPORTERS[kind]
                filename = f"calendar-{design.year}{suffix}"
                target = BytesIO()
                writer(design, target)
                self.send(target.getvalue(), MIMES[kind], filename=filename)
        except (ValueError, KeyError, TypeError, OSError, AttributeError, Image.DecompressionBombError, binascii.Error) as exc:
            self.json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)


def main():
    parser = argparse.ArgumentParser(description="calendar-studio · browser")
    parser.add_argument("--ui-language", "--idioma-interface")
    parser.add_argument("--appearance", "--modo-interface", choices=APPEARANCES, default="system")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with CalendarServer(("127.0.0.1", args.port), ui_code(args.ui_language), args.appearance) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        if not args.no_browser:
            Timer(.2, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

