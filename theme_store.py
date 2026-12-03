import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

CONFIG = Path(__file__).with_name("user-themes.json")
LEGACY_CONFIG = Path(__file__).with_name("temas-utilizador.json")
SHAPES = ("Arredondado", "Retângulo", "Linha dupla", "Linha grossa", "Círculo", "Hexágono")
FONTS = ("Georgia", "Arial", "Times New Roman", "Verdana", "Courier New", "Calibri",
         "Cambria", "Garamond", "Segoe UI", "Trebuchet MS", "Tahoma", "Comic Sans MS",
         "Palatino Linotype")
DEFAULT_KEYS = ("background", "ink", "title", "month_title", "outline", "holiday", "months", "font", "shape", "collection")


def normalize_theme(data):
    result = {k: data[k] for k in DEFAULT_KEYS}
    for key in ("background", "ink", "title", "month_title", "outline", "holiday"):
        if not isinstance(result[key], str) or not re.fullmatch(r"[0-9A-Fa-f]{6}", result[key]):
            raise ValueError(f"Invalid colour: {key}")
        result[key] = result[key].upper()
    colors = result["months"]
    if not isinstance(colors, (tuple, list)) or len(colors) != 12:
        raise ValueError("12 colours required")
    if any(not isinstance(c, str) or not re.fullmatch(r"[0-9A-Fa-f]{6}", c) for c in colors):
        raise ValueError("Invalid month colour")
    result["months"] = [c.upper() for c in colors]
    if result["font"] not in FONTS or result["shape"] not in SHAPES:
        raise ValueError("Invalid typeface or shape")
    if not isinstance(result["collection"], str):
        raise ValueError("Invalid collection")
    return result


def read_themes():
    try:
        path = LEGACY_CONFIG if CONFIG == Path(__file__).with_name("user-themes.json") and not CONFIG.exists() and LEGACY_CONFIG.exists() else CONFIG
        stored = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(stored, dict):
        raise ValueError("Invalid theme file")
    return {name: normalize_theme(values) for name, values in stored.items()}


def save_theme(name, data, replace=False):
    name = name.strip()
    if not name or len(name) > 60:
        raise ValueError("Theme name must contain 1–60 characters")
    from calendar_model import THEMES, ART_COLLECTIONS
    values = normalize_theme(data)
    if values["collection"] and values["collection"] not in ART_COLLECTIONS:
        raise ValueError("Invalid illustration collection")
    saved = read_themes()
    if not replace and (name in THEMES or name in saved):
        raise ValueError("Theme name already exists")
    saved[name] = values
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=CONFIG.parent, delete=False) as handle:
        temp = Path(handle.name)
        json.dump(saved, handle, ensure_ascii=False, indent=2)
    try:
        temp.replace(CONFIG)
    finally:
        temp.unlink(missing_ok=True)
    return name

