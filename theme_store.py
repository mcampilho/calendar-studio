import hashlib
import json
import os
import sys
import re
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps

if getattr(sys, "frozen", False):
    data_home = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    DEFAULT_CONFIG = data_home / "Calendar Studio" / "user-themes.json"
else:
    DEFAULT_CONFIG = Path(__file__).with_name("user-themes.json")
CONFIG = DEFAULT_CONFIG
LEGACY_CONFIG = DEFAULT_CONFIG.with_name("temas-utilizador.json")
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
    artwork = data.get("artwork", {})
    if not isinstance(artwork, dict) or set(artwork) - {str(month) for month in range(1, 13)}:
        raise ValueError("Invalid artwork months")
    for item in artwork.values():
        if not isinstance(item, dict) or not valid_artwork_id(item.get("image")):
            raise ValueError("Invalid theme image")
        point = item.get("focus")
        if point is not None and (not isinstance(point, (list, tuple)) or len(point) != 2 or
                                  any(type(value) not in (int, float) or not 0 <= value <= 1 for value in point)):
            raise ValueError("Invalid focal point")
    if artwork:
        result["artwork"] = artwork
    return result


def valid_artwork_id(image_id):
    return isinstance(image_id, str) and re.fullmatch(r"[a-f0-9]{64}", image_id) is not None


def artwork_path(image_id):
    if valid_artwork_id(image_id):
        return CONFIG.with_name("user-theme-art") / f"{image_id}.jpg"
    return None


def store_artwork(source):
    """Save an upright, bounded JPEG and return its content identifier."""
    buffer = BytesIO()
    with Image.open(BytesIO(source) if isinstance(source, bytes) else source) as original:
        original.draft("RGB", (1800, 1800))
        image = ImageOps.exif_transpose(original).convert("RGBA")
        image.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
        background = Image.new("RGBA", image.size, "white")
        Image.alpha_composite(background, image).convert("RGB").save(buffer, "JPEG", quality=94, subsampling=0)
    content = buffer.getvalue()
    image_id = hashlib.sha256(content).hexdigest()
    target = artwork_path(image_id)
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(content)
        try:
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
    return image_id


def read_themes():
    try:
        path = LEGACY_CONFIG if CONFIG == DEFAULT_CONFIG and not CONFIG.exists() and LEGACY_CONFIG.exists() else CONFIG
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
    write_themes(saved)
    return name


def delete_theme(name):
    """Remove a saved theme or restore a built-in theme's defaults."""
    saved = read_themes()
    if name not in saved:
        raise ValueError("No saved theme changes for this name")
    del saved[name]
    write_themes(saved)


def write_themes(saved):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=CONFIG.parent, delete=False) as handle:
        temp = Path(handle.name)
        json.dump(saved, handle, ensure_ascii=False, indent=2)
    try:
        temp.replace(CONFIG)
    finally:
        temp.unlink(missing_ok=True)
