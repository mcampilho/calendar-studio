"""Command-line export for the desktop application."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

from PIL import Image

from calendar_model import ART_COLLECTIONS, LANG, LAYOUT, PAPER, Design, countries, read_holidays, region_labels, theme_names, theme_settings
from exporters import EXPORTERS, export
from localization import LANGUAGE_CODES, translate, ui_code
from theme_store import FONTS, SHAPES, normalize_theme

LAYOUT_IDS = dict(zip(("annual-3", "annual-4", "quarterly", "monthly", "cut-out-cards", "cover-poster",
                       "illustrated-strips", "illustrated-tags", "photo-frame"), LAYOUT, strict=True))
COLOR_KEYS = ("background", "ink", "title", "month_title", "outline", "holiday")


def add_options(parser):
    group = parser.add_argument_group("Headless export")
    group.add_argument("-o", "--output", type=Path, help="Output file (.pdf, .docx or .xlsx)")
    group.add_argument("--format", type=str.lower, choices=("pdf", "word", "excel", "docx", "xlsx"),
                       help="Output format (defaults to the file extension)")
    group.add_argument("--force", action="store_true", help="Replace an existing output file")
    group.add_argument("--list", choices=("themes", "layouts", "countries", "regions", "presets", "fonts", "shapes"),
                       help="List valid option values, then exit")
    group.add_argument("--year", type=int, default=min(date.today().year + 1, 9999))
    group.add_argument("--country", default="PT", help="Country code or name")
    group.add_argument("--region", default=None, help="Region code or name")
    group.add_argument("--calendar-language", "--language", metavar="LOCALE", help="pt, en, es, fr, de or it")
    group.add_argument("--preset", help="Preset name; explicit theme and layout options take priority")
    group.add_argument("--layout", help="Layout ID or name (see --list layouts)")
    group.add_argument("--theme", help="Theme name or artwork ID (see --list themes)")
    group.add_argument("--paper", help="A4, A3 or Letter")
    group.add_argument("--orientation", choices=("portrait", "landscape"), default="portrait")
    group.add_argument("--week-start", choices=("monday", "sunday"), default="monday")
    group.add_argument("--title", default="", help="Custom heading")
    for option, default, help_text in (
        ("holidays", True, "Show national, regional and imported holidays"),
        ("observed", True, "Include substitute holidays"),
        ("moon", False, "Mark the principal phases of the Moon"),
        ("seasons", False, "Mark equinoxes and solstices"),
        ("details", True, "Append details for the events shown"),
    ):
        group.add_argument(f"--{option}", action=argparse.BooleanOptionalAction, default=default, help=help_text)
    group.add_argument("--details-format", choices=("chronological", "category"), default="chronological")
    group.add_argument("--holidays-csv", type=Path, metavar="FILE", help="Import a date,name CSV")
    group.add_argument("--cover", type=Path, metavar="FILE")
    group.add_argument("--photo", action="append", default=[], metavar="MONTH=FILE", help="Month 1–12; repeat as needed")
    group.add_argument("--focus", action="append", default=[], metavar="SLOT=X,Y",
                       help="Cover (0 or cover) or month (1–12); fractions from 0 to 1")
    group.add_argument("--style", type=Path, metavar="JSON", help="JSON object of theme style overrides")
    group.add_argument("--font", help="Override the theme font")
    group.add_argument("--shape", help="Override the month frame shape")
    group.add_argument("--color", action="append", default=[], metavar="FIELD=HEX", help=", ".join(COLOR_KEYS))
    group.add_argument("--month-color", action="append", default=[], metavar="MONTH=HEX")

    return tuple(action.dest for action in group._group_actions)


def lookup(label, value, options, aliases=None):
    if value in options:
        return value
    key = value.strip().casefold()
    names = {name.casefold(): name for name in options}
    names.update({name.casefold(): target for name, target in (aliases or {}).items()})
    if key not in names:
        raise ValueError(f"Unknown {label}: {value}")
    return names[key]


def translations(keys, language):
    return {translate(code, name): name for code in ("en", language) for name in keys}


def country_code(value, language):
    catalog = countries(language)
    aliases = {**countries("en"), **catalog}
    aliases.update({name.rsplit(" (", 1)[0]: code for name, code in aliases.copy().items()})
    return lookup("country", value, catalog.values(), aliases)


def print_list(item, args, language, presets):
    names = theme_names()
    if item == "countries":
        values = [(code, name) for name, code in countries(language).items()]
    elif item == "regions":
        values = list(region_labels(country_code(args.country, language), language).items())
    elif item == "layouts":
        values = [(key, translate(language, name)) for key, name in LAYOUT_IDS.items()]
    elif item == "themes":
        values = [(ART_COLLECTIONS.get(name, name), translate(language, name)) for name in names]
    elif item == "presets":
        values = [(name, translate(language, name)) for name in presets]
    else:
        values = [(name, translate(language, name)) for name in (FONTS if item == "fonts" else SHAPES)]
    for key, label in values:
        print(key if key == label else f"{key}\t{label}")


def assignments(values):
    for item in values:
        key, separator, value = item.partition("=")
        if not separator or not key or not value:
            raise ValueError(f"Expected KEY=VALUE: {item}")
        yield key.strip(), value


def slot_number(value, minimum=1):
    slot = 0 if value.casefold() == "cover" else int(value)
    if not minimum <= slot <= 12:
        raise ValueError(f"Expected a slot from {minimum} to 12: {value}")
    return slot


def source_file(value):
    path = Path(value)
    if not path.is_file():
        raise ValueError(f"File not found: {path}")
    return path


def hex_color(value):
    return value.strip().removeprefix("#")


def make_design(args, language, presets):
    if not 1 <= args.year <= 9999:
        raise ValueError("Year must be between 1 and 9999")
    cal_language = args.calendar_language or language
    codes = {code: name for code, name in LANGUAGE_CODES.items()}
    for name, (locale, _, _) in LANG.items():
        codes.update({locale: name, locale.replace("_", "-"): name})
    lang = lookup("calendar language", cal_language, LANG, codes)
    country = country_code(args.country, language)
    regions = region_labels(country, language)
    region_aliases = {label: code for labels in (region_labels(country, "en"), regions)
                      for code, label in labels.items()}
    region = lookup("region", args.region, regions, region_aliases) if args.region else ""
    if args.preset:
        preset = lookup("preset", args.preset, presets, translations(presets, language))
        preset_theme, preset_layout = presets[preset]
    else:
        preset_theme, preset_layout = "Bosque", "Anual · 3 colunas"
    names = theme_names()
    aliases = {**translations(names, language), **{code: name for name, code in ART_COLLECTIONS.items()}}
    theme = lookup("theme", args.theme or preset_theme, names, aliases)
    layout = lookup("layout", args.layout or preset_layout, LAYOUT, {**translations(LAYOUT, language), **LAYOUT_IDS})
    paper = lookup("paper", args.paper or "A4", PAPER)
    style = theme_settings(theme)
    if args.style:
        values = json.loads(source_file(args.style).read_text(encoding="utf-8-sig"))
        if not isinstance(values, dict) or set(values) - {*COLOR_KEYS, "months", "font", "shape"}:
            raise ValueError("The style file accepts calendar colours, months, font and shape")
        style = {**style, **values}
    if args.font:
        style["font"] = lookup("font", args.font, FONTS)
    if args.shape:
        style["shape"] = lookup("shape", args.shape, SHAPES, translations(SHAPES, language))
    for key, value in assignments(args.color):
        style[lookup("colour field", key, COLOR_KEYS)] = hex_color(value)
    months = list(style["months"])
    for key, value in assignments(args.month_color):
        months[slot_number(key) - 1] = hex_color(value)
    style["months"] = months
    style = normalize_theme(style)

    dates, notice = ({}, "")
    if args.holidays:
        csv_file = source_file(args.holidays_csv) if args.holidays_csv else ""
        dates, notice = read_holidays(args.year, country, region, lang, args.observed, csv_file)
    catalog = {code: name for name, code in countries(language).items()}
    location = catalog[country] + (f" · {regions[region]}" if region else "")
    photos = {slot_number(key): source_file(value) for key, value in assignments(args.photo)}
    cover = source_file(args.cover) if args.cover else ""
    focus = {}
    for key, value in assignments(args.focus):
        point = tuple(map(float, value.split(",")))
        if len(point) != 2 or not all(0 <= coordinate <= 1 for coordinate in point):
            raise ValueError(f"Expected focal coordinates X,Y between 0 and 1: {value}")
        focus[slot_number(key, 0)] = point
    return Design(args.year, location, lang, 6 if args.week_start == "sunday" else 0,
                  layout, theme, paper, args.orientation == "landscape", args.title[:100],
                  cover, photos, dates, translate(language, notice), style, focus, show_holidays=args.holidays,
                  show_moon=args.moon, show_seasons=args.seasons, show_details=args.details,
                  group_details=args.details_format == "category")


def export_command(parser, args, presets):
    language = ui_code(args.ui_language)
    try:
        if args.list:
            print_list(args.list, args, language, presets)
            return
        output = args.output
        kinds = {"pdf": "PDF", "docx": "Word", "xlsx": "Excel", "word": "Word", "excel": "Excel"}
        identifier = args.format or output.suffix.lower().lstrip(".")
        if identifier not in kinds:
            raise ValueError("Use --format or an output file ending in .pdf, .docx or .xlsx")
        kind = kinds[identifier]
        suffix = EXPORTERS[kind][0]
        if not output.suffix:
            output = output.with_suffix(suffix)
        elif output.suffix.lower() != suffix:
            raise ValueError(f"The selected format requires the {suffix} extension")
        if output.exists() and not args.force:
            raise ValueError(f"Output already exists: {output}. Use --force to replace it.")
        design = make_design(args, language, presets)
        output.parent.mkdir(parents=True, exist_ok=True)
        export(design, output, kind)
        if design.display_notice:
            print(design.display_notice, file=sys.stderr)
        print(output.resolve())
    except (OSError, ValueError, TypeError, KeyError, Image.DecompressionBombError) as exc:
        parser.error(str(exc))
