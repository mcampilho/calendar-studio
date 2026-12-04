"""In-browser adapter for the shared calendar and export code."""
import base64
import json
from datetime import date
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from babel.dates import get_month_names
from PIL import ImageFont

import calendar_model

from calendar_model import (
    ART_COLLECTIONS, ART_FOCUS, LANG, LAYOUT, PAPER, countries, image_stream,
    region_labels, render, supported, theme_labels, theme_names, theme_settings,
)
from exporters import EXPORTERS
from localization import LANGUAGE_CODES, TABLE, translate, ui_code
from theme_store import CONFIG, FONTS, SHAPES, save_theme
from web_studio import MIMES, create_design


SERIF_FONTS = {"Georgia", "Times New Roman", "Cambria", "Garamond", "Palatino Linotype"}


@lru_cache(maxsize=256)
def browser_font(size, serif=False, bold=False, family=None):
    if family == "Courier New":
        face = "SansMono"
    elif family in SERIF_FONTS or (family is None and serif):
        face = "Serif"
    else:
        face = "Sans"
    weight = "-Bold" if bold else ""
    return ImageFont.truetype(str(Path(__file__).with_name("fonts") / f"DejaVu{face}{weight}.ttf"), size)


calendar_model.font = browser_font


def request(path, data):
    payload = json.loads(data)
    code = ui_code(payload.get("ui"))
    if path == "/config":
        if not CONFIG.exists():
            CONFIG.write_text(payload["saved"], encoding="utf-8")
        presets = json.loads(Path(__file__).with_name("presets.json").read_text(encoding="utf-8"))
        return dict(ui=code, appearance="system", strings={key: translate(code, key) for key in TABLE},
                    uiLanguages=LANGUAGE_CODES, languages=list(LANG), countries=countries(code),
                    regions=supported(), regionLabels={"PT": region_labels("PT", code)},
                    layouts=dict(LAYOUT), papers=list(PAPER), presets=presets,
                    fonts=FONTS, shapes=SHAPES, art=ART_COLLECTIONS, artFocus=ART_FOCUS,
                    months=dict(get_month_names(locale=code)),
                    themeLabels=theme_labels(code), themes={key: theme_settings(key) for key in theme_names()},
                    year=min(date.today().year + 1, 9999))
    if path == "/theme":
        source = payload["source"]
        style = {**payload["style"], "collection": theme_settings(source)["collection"]}
        name = save_theme(payload["name"], style, replace=payload.get("replace") is True
                          and payload["name"] == source)
        return dict(name=name, style=theme_settings(name), themeLabels=theme_labels(code),
                    saved=CONFIG.read_text(encoding="utf-8"))
    design = create_design(payload, code)
    if path == "/preview":
        page = min(design.page_count - 1, max(0, int(payload.get("page", 0))))
        image = image_stream(render(design, page, 950))
        return dict(image=base64.b64encode(image.read()).decode("ascii"),
                    count=design.page_count, dates=design.marked_date_count, notice=design.display_notice, page=page)
    if path == "/export":
        kind = payload["kind"]
        target = BytesIO()
        EXPORTERS[kind][1](design, target)
        return dict(mime=MIMES[kind], content=base64.b64encode(target.getvalue()).decode("ascii"))
    raise ValueError("Unknown request")


def dispatch(path, data):
    try:
        return json.dumps(request(path, data))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return json.dumps({"error": str(exc) or type(exc).__name__})
