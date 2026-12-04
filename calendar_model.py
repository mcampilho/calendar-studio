import calendar
import csv
import os
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import date
from functools import cached_property, lru_cache
from io import BytesIO
from pathlib import Path

import holidays
from babel import Locale
from babel.dates import get_day_names, get_month_names
from PIL import Image, ImageDraw, ImageFont, ImageOps

from astronomy_events import FIRST_YEAR, LAST_YEAR, astronomical_events
from art_themes import SEASONAL_ART, SEASONAL_SWATCH
from localization import translate
from theme_store import artwork_path, read_themes

ROOT = Path(__file__).resolve().parent
LANG = {
    "Português": ("pt_PT", "Calendário", "Feriados"),
    "English": ("en_US", "Calendar", "Holidays"),
    "Español": ("es", "Calendario", "Festivos"),
    "Français": ("fr", "Calendrier", "Jours fériés"),
    "Deutsch": ("de", "Kalender", "Feiertage"),
    "Italiano": ("it", "Calendario", "Festività"),
}
PAPER = {"A4": (210, 297), "A3": (297, 420), "Letter": (215.9, 279.4)}
LAYOUT = {"Anual · 3 colunas": (12, 3), "Anual · 4 colunas": (12, 4),
          "Trimestral": (3, 3), "Mensal": (1, 1), "Cartões para recortar": (12, 4),
          "Cartaz com capa": (12, 4), "Tiras ilustradas": (6, 2),
          "Etiquetas ilustradas": (12, 4), "Moldura fotográfica": (12, 3)}
THEMES = {
    "Bosque": ("F7F1E5", "284737", ("DAE5D2", "F1DEC8", "E4EBDA", "F1E1BD")),
    "Pastel": ("FFF5F4", "57354D", ("F4D6E4", "E4DDF6", "DBEAF5", "F9E4BA")),
    "Costa": ("F2F9F8", "17465B", ("CBE9E8", "D6E9F7", "F5E9CE", "CDE6DB")),
    "Minimalista": ("FFFFFF", "24272D", ("EBEEF1",)),
}
ART_COLLECTIONS = {
    "Bosque": "woodland",
    "Banda desenhada": "comics",
    "Animação em plasticina": "clay-animation",
    "Cinema de aventura": "adventure-cinema",
    "Herbário": "botanical",
    "Contos fantásticos": "fantasy",
    "Desenhos animados retro": "retro-cartoons",
}
# Subject coordinates in source-image fractions, ordered January–December.
ART_FOCUS = {
    "classical-art": (
        (.30, .32), (.34, .41), (.49, .41), (.39, .32), (.31, .51), (.69, .50),
        (.31, .41), (.38, .32), (.48, .24), (.46, .35), (.62, .39), (.45, .41),
    ),
    "baroque-art": (
        (.33, .24), (.43, .32), (.27, .30), (.32, .26), (.25, .38), (.44, .27),
        (.28, .40), (.43, .26), (.47, .24), (.45, .39), (.33, .29), (.41, .32),
    ),
    "rococo": (
        (.32, .41), (.29, .33), (.35, .37), (.27, .41), (.34, .47), (.67, .51),
        (.29, .43), (.44, .35), (.37, .36), (.40, .43), (.43, .36), (.40, .36),
    ),
    "comics": (
        (.39,.32), (.49,.40), (.36,.43), (.44,.38), (.52,.40), (.35,.25),
        (.40,.46), (.74,.28), (.34,.28), (.26,.27), (.42,.37), (.36,.34),
    ),
    "adventure-cinema": (
        (.41,.29), (.55,.41), (.47,.40), (.56,.49), (.42,.40), (.48,.40),
        (.47,.53), (.65,.29), (.48,.37), (.51,.34), (.50,.45), (.55,.32),
    ),
    "fantasy": (
        (.44,.29), (.55,.25), (.53,.29), (.62,.30), (.49,.26), (.34,.22),
        (.46,.30), (.52,.25), (.52,.25), (.51,.24), (.49,.23), (.52,.24),
    ),
}
THEMES.update({
    "Banda desenhada": ("FFF5DC", "221C2F", ("FFC65A", "86D0E2", "F5A0B1", "C9DB77")),
    "Animação em plasticina": ("F4EAF4", "473A56", ("F9CABA", "BFDEEA", "D6DABC", "E4C9EE")),
    "Cinema de aventura": ("142536", "1A3244", ("EAC785", "ADCFDB", "E6B6A3", "D1DBB5")),
    "Herbário": ("F6F2E6", "414938", ("D5DDC5", "E7C8C0", "E1DBB8", "DCD5E5")),
    "Contos fantásticos": ("251E39", "38284B", ("EAD296", "C9C4EB", "D2E4DF", "ECC8D7")),
    "Desenhos animados retro": ("FFF2DF", "2C3535", ("FAC1BD", "B4DFDE", "F4D783", "CFDDB7")),
})
POSTER_LAYOUTS = {"Cartaz com capa", "Moldura fotográfica"}
CUT_LAYOUTS = {"Cartões para recortar", "Etiquetas ilustradas"}
DARK_THEMES = {"Cinema de aventura", "Contos fantásticos"}
for name, folder, background, ink, swatches in SEASONAL_ART:
    ART_COLLECTIONS[name] = folder
    THEMES[name] = (background, ink, tuple(swatches[season] for season in SEASONAL_SWATCH))
    if int(background[:2], 16) < 70:
        DARK_THEMES.add(name)

RED = "993749"


def theme_settings(name):
    saved = read_themes()
    if name in saved:
        return saved[name]
    background, ink, colors = THEMES[name]
    comic = name in {"Banda desenhada", "Desenhos animados retro"}
    dark = name in DARK_THEMES
    return dict(background=background, ink=ink, title="FFF4DD" if dark else ink,
                month_title=ink, outline=ink if comic else "BE9A59" if dark else colors[0],
                holiday=RED, months=[colors[i % len(colors)] for i in range(12)],
                font="Arial" if comic else "Georgia",
                shape="Retângulo" if comic else "Arredondado", collection=name if name in ART_COLLECTIONS else "")


def theme_names():
    return list(dict.fromkeys([*THEMES, *read_themes()]))


def theme_labels(language):
    """Map persistent theme keys to unique labels for the interface."""
    keys = theme_names()
    used = set(keys) - THEMES.keys()
    labels = {}
    for key in keys:
        label = translate(language, key) if key in THEMES else key
        if key in THEMES:
            while label in used:
                label += " · " + key
            used.add(label)
        labels[key] = label
    return labels


@lru_cache
def supported():
    return holidays.list_supported_countries()


# Portugal subdivision codes used by the holidays library.
PORTUGUESE_REGIONS = {
    "01": "Aveiro", "02": "Beja", "03": "Braga", "04": "Bragança",
    "05": "Castelo Branco", "06": "Coimbra", "07": "Évora", "08": "Faro",
    "09": "Guarda", "10": "Leiria", "11": "Lisboa", "12": "Portalegre",
    "13": "Porto", "14": "Santarém", "15": "Setúbal", "16": "Viana do Castelo",
    "17": "Vila Real", "18": "Viseu", "20": "Açores", "30": "Madeira",
}


def region_labels(country, language):
    codes = supported().get(country, [])
    names = PORTUGUESE_REGIONS if country == "PT" else {}
    return {code: translate(language, names.get(code, code)) for code in codes}


def countries(language="pt"):
    names = Locale.parse("pt_PT" if language == "pt" else language).territories
    codes = {k for k in set(supported()) | set(names)
             if len(k) == 2 and k not in {"EU", "UN", "ZZ", "QO", "XA", "XB", "UK"}}
    return {f"{names.get(k, k)} ({k})": k
            for k in sorted(codes, key=lambda k: names.get(k, k).casefold())}


def read_holidays(year, country, region, lang, observed, file):
    entries = {}
    notice = ""
    if country in supported():
        try:
            data = holidays.country_holidays(country, subdiv=region or None, years=year,
                                             language=LANG[lang][0], observed=observed,
                                             expand=False)
            entries = {d: n for d, n in data.items() if d.year == year}
        except (OverflowError, ValueError, NotImplementedError):
            notice = "A biblioteca não conseguiu calcular os feriados deste ano."
        if not entries and not notice:
            notice = "Sem feriados automáticos disponíveis para este ano."
    else:
        notice = "Sem cobertura automática. Pode importar os feriados por CSV."
    if file:
        with (nullcontext(file) if hasattr(file, "read") else open(file, encoding="utf-8-sig", newline="")) as stream:
            delimiter = ";" if ";" in stream.readline() else ","
            stream.seek(0)
            rows = csv.reader(stream, delimiter=delimiter)
            headers = tuple(x.strip().lower() for x in next(rows, []))
            if headers not in {("data", "nome"), ("date", "name")}:
                raise ValueError("CSV: date,name / data,nome")
            for row in rows:
                if not row:
                    continue
                try:
                    raw, name = (value.strip() for value in row)
                    day = date.fromisoformat(raw)
                    if len(raw) != 10 or not name:
                        raise ValueError()
                except ValueError as exc:
                    raise ValueError(f"Linha {rows.line_num} do CSV: use AAAA-MM-DD e um nome.") from exc
                if day.year == year:
                    entries[day] = name
    return dict(sorted(entries.items())), notice


@dataclass(frozen=True)
class FocusedPhoto:
    source: str | Path | bytes
    point: tuple[float, float]


def default_focus(path):
    if isinstance(path, FocusedPhoto):
        return path.point
    if isinstance(path, bytes):
        return None
    asset = Path(path)
    if asset.parent.parent == ROOT / "art" and asset.stem.isdecimal():
        points = ART_FOCUS.get(asset.parent.name)
        month = int(asset.stem)
        if points and 1 <= month <= len(points):
            return points[month - 1]
    return None


def collection_artwork(collection, month):
    folder = ART_COLLECTIONS.get(collection)
    if folder:
        path = ROOT / "art" / folder / f"{month:02}.jpg"
        if path.is_file():
            return path
    return None


@dataclass
class Design:
    year: int
    country: str
    lang: str
    first: int
    layout: str
    theme: str
    paper: str
    landscape: bool
    title: str
    cover: str
    photos: dict
    dates: dict
    notice: str = ""
    override: dict | None = None
    focus: dict = field(default_factory=dict)
    artwork_draft: dict | None = None
    show_holidays: bool = True
    show_moon: bool = False
    show_seasons: bool = False
    show_details: bool = True
    group_details: bool = False

    def calendar_text(self, text):
        return translate(LANG[self.lang][0].split("_")[0], text)

    @property
    def display_notice(self):
        warnings = [self.notice] if self.show_holidays and self.notice else []
        if (self.show_moon or self.show_seasons) and not FIRST_YEAR <= self.year <= LAST_YEAR:
            warnings.append(self.calendar_text("Dados astronómicos disponíveis de 1700 a 2200."))
        return " · ".join(warnings)

    @cached_property
    def sky_by_day(self):
        grouped = {}
        for moment, symbol, title in astronomical_events(self.year, self.show_moon, self.show_seasons):
            grouped.setdefault(moment.date(), []).append(
                (symbol, self.calendar_text(title), moment.strftime("%H:%M")))
        return grouped

    def sky(self, month, day):
        return self.sky_by_day.get(date(self.year, month, day), ()) if day else ()

    @property
    def marked_date_count(self):
        dates = set(self.dates) if self.show_holidays else set()
        return len(dates | self.sky_by_day.keys())

    @property
    def legend(self):
        labels = []
        if self.show_holidays:
            labels.append('■ ' + self.holiday_title)
        if self.show_moon:
            labels.append("● ◐ ○ ◑ " + self.calendar_text("Fases da Lua"))
        if self.show_seasons:
            labels.append("◆ " + self.calendar_text("Início das estações"))
        return "  ·  ".join(labels)

    @property
    def detail_title(self):
        return self.calendar_text("Datas e eventos")

    @property
    def detail_columns(self):
        return tuple(self.calendar_text(label) for label in ("Data", "Hora (UTC)", "Evento"))

    @cached_property
    def detail_sections(self):
        if not self.show_details:
            return ()
        holidays = [(day, "", title) for day, title in self.dates.items()] if self.show_holidays else []
        moon, seasons = [], []
        for day, events in self.sky_by_day.items():
            for symbol, title, time in events:
                (seasons if symbol == "◆" else moon).append((day, time, title))
        groups = (
            (self.holiday_title, holidays),
            (self.calendar_text("Fases da Lua"), moon),
            (self.calendar_text("Início das estações"), seasons),
        ) if self.group_details else ((self.detail_title, holidays + moon + seasons),)
        return tuple((title, tuple(sorted(rows))) for title, rows in groups if rows)

    @cached_property
    def detail_pages(self):
        limit = 18 if self.landscape else 27
        return tuple((title, rows[i:i+limit]) for title, rows in self.detail_sections
                     for i in range(0, len(rows), limit))

    @property
    def page_count(self):
        return len(self.groups) + len(self.detail_pages)


    @cached_property
    def style(self):
        return self.override if self.override is not None else theme_settings(self.theme)

    @property
    def months(self):
        names = get_month_names(locale=LANG[self.lang][0])
        return {i: names[i][0].upper() + names[i][1:] for i in range(1, 13)}

    @property
    def weekdays(self):
        names = get_day_names("abbreviated", locale=LANG[self.lang][0])
        return [names[(self.first + i) % 7].rstrip(".").title()[:3] for i in range(7)]

    @property
    def groups(self):
        count, _ = LAYOUT[self.layout]
        return [list(range(i, i + count)) for i in range(1, 13, count)]

    @property
    def dimensions(self):
        dims = PAPER[self.paper]
        return dims[::-1] if self.landscape else dims

    @property
    def holiday_title(self):
        return LANG[self.lang][2]

    def heading(self, index):
        if self.layout == "Mensal":
            name = self.months[index + 1]
            return f"{self.title} · {name} {self.year}" if self.title else f"{name} {self.year}"
        name = f"{self.title or LANG[self.lang][1]} {self.year}"
        if self.layout == "Trimestral":
            return name + f" · T{index + 1}"
        if self.layout == "Tiras ilustradas":
            return name + f" · {self.months[self.groups[index][0]]}–{self.months[self.groups[index][-1]]}"
        return name

    def weeks(self, month):
        grid = calendar.Calendar(self.first).monthdayscalendar(self.year, month)
        return grid + [[0] * 7 for _ in range(6 - len(grid))]

    def theme_artwork(self, month):
        if self.artwork_draft is not None:
            return self.artwork_draft.get(str(month), (None, None))
        item = self.style.get("artwork", {}).get(str(month))
        if item:
            path = artwork_path(item["image"])
            if path.is_file():
                return path, item.get("focus")
        return None, None

    def illustration(self, month):
        path, _ = self.theme_artwork(month)
        if path:
            return path
        return collection_artwork(self.style["collection"], month)

    def image_for_focus(self, month):
        if month == 0:
            return self.cover or self.illustration(5)
        return self.photos.get(month) or self.illustration(month)

    def focused(self, source, slot):
        point = self.focus.get(slot)
        if source and point is None:
            path, saved = self.theme_artwork(slot or 5)
            if path == source:
                point = saved
        return FocusedPhoto(source, point) if source and point is not None else source

    @property
    def banner(self):
        if self.cover or self.layout in POSTER_LAYOUTS:
            return self.focused(self.image_for_focus(0), 0)
        return None

    def art(self, month):
        if self.photos.get(month):
            return self.focused(self.photos[month], month)
        if self.layout == "Mensal" and self.cover:
            return self.banner
        if self.layout in POSTER_LAYOUTS:
            return None
        return self.focused(self.illustration(month), month)

    def holiday(self, month, day):
        return self.dates.get(date(self.year, month, day)) if day and self.show_holidays else None


@lru_cache(maxsize=256)
def font(size, serif=False, bold=False, family=None):
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    win, other = ("georgia", "DejaVuSerif") if serif else ("arial", "DejaVuSans")
    if family:
        names = {
            "Georgia": ("georgiab" if bold else "georgia", "LiberationSerif"),
            "Arial": ("arialbd" if bold else "arial", "LiberationSans"),
            "Verdana": ("verdanab" if bold else "verdana", "DejaVuSans"),
            "Times New Roman": ("timesbd" if bold else "times", "LiberationSerif"),
            "Courier New": ("courbd" if bold else "cour", "LiberationMono"),
            "Calibri": ("calibrib" if bold else "calibri", "LiberationSans"),
            "Cambria": ("cambriab" if bold else "cambria", "LiberationSerif"),
            "Garamond": ("garabd" if bold else "gara", "LiberationSerif"),
            "Segoe UI": ("segoeuib" if bold else "segoeui", "LiberationSans"),
            "Trebuchet MS": ("trebucbd" if bold else "trebuc", "LiberationSans"),
            "Tahoma": ("tahomabd" if bold else "tahoma", "LiberationSans"),
            "Comic Sans MS": ("comicbd" if bold else "comic", "LiberationSans"),
            "Palatino Linotype": ("palab" if bold else "pala", "LiberationSerif"),
        }
        candidate, substitute = names[family]
        suffix = "-Bold" if bold else "" if substitute == "DejaVuSans" else "-Regular"
        linux = substitute + suffix + ".ttf"
        paths = (fonts / (candidate + ".ttf"), fonts / (candidate + ".ttc"), Path("/usr/share/fonts/truetype/liberation2") / linux,
                 Path("/usr/share/fonts/truetype/liberation") / linux,
                 Path("/usr/share/fonts/truetype/dejavu") / linux)
    else:
        paths = ()
    paths += (fonts / f"{win}{'b' if serif and bold else 'bd' if bold else ''}.ttf",
              f"{other}{'-Bold' if bold else ''}.ttf")
    for path in paths:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def photo(path, width, height, *, subject_height=.5):
    point = default_focus(path)
    if isinstance(path, FocusedPhoto):
        path = path.source
    source_data = BytesIO(path) if isinstance(path, bytes) else path
    with Image.open(source_data) as source:
        source.thumbnail((3500, 3500))
        foreground = ImageOps.exif_transpose(source).convert("RGBA")
        white = Image.new("RGBA", foreground.size, "white")
        image = Image.alpha_composite(white, foreground).convert("RGB")
        size = (max(1, width), max(1, height))
        asset = None if isinstance(path, bytes) else Path(path)
        if point is not None:
            subject_x, subject_y = point
            zoom = max(size[0] / image.width, size[1] / image.height)
            crop_w, crop_h = (length / zoom for length in size)
            left = min(max(image.width * subject_x - crop_w / 2, 0), max(0, image.width - crop_w))
            top = min(max(image.height * subject_y - crop_h * subject_height, 0), max(0, image.height - crop_h))
            return image.resize(size, Image.Resampling.LANCZOS,
                                box=(left, top, left + crop_w, top + crop_h))
        if asset is not None and asset.parent == ROOT / "art" / "woodland":
            return ImageOps.fit(image, size, Image.Resampling.LANCZOS, centering=(.5, .15))
        return ImageOps.fit(image, size, Image.Resampling.LANCZOS)


def image_stream(image):
    stream = BytesIO()
    image.save(stream, "JPEG", quality=94, subsampling=0)
    stream.seek(0)
    return stream


def paste_shaped_photo(image, path, shape, points, cap_bottom, stroke):
    """Paste a cropped photograph into the top of a month frame."""
    left = min(x for x, _ in points)
    top = min(y for _, y in points)
    right = max(x for x, _ in points)
    bottom = max(y for _, y in points)
    x0, y0 = round(left), round(top)
    width = max(1, round(right) - x0 + 1)
    height = max(1, round(cap_bottom) - y0)
    mask = Image.new("L", (width, height))
    draw = ImageDraw.Draw(mask)
    inset = max(1, stroke)
    if shape == "Círculo":
        draw.ellipse((inset, inset, right - x0 - inset, bottom - y0 - inset), fill=255)
    else:
        mid_x, mid_y = (left + right) / 2, (top + bottom) / 2
        scale_x = max(0, 1 - 2 * inset / (right - left))
        scale_y = max(0, 1 - 2 * inset / (bottom - top))
        draw.polygon([(mid_x + (x - mid_x) * scale_x - x0,
                       mid_y + (y - mid_y) * scale_y - y0) for x, y in points], fill=255)
    image.paste(photo(path, width, height, subject_height=.62), (x0, y0), mask)


def draw_event_marker(draw, x, y, radius, symbol, color):
    bounds = (x - radius, y - radius, x + radius, y + radius)
    if symbol == "■":
        draw.rectangle(bounds, fill=color)
    elif symbol == "◆":
        draw.polygon(((x, y-radius), (x+radius, y), (x, y+radius), (x-radius, y)), fill=color)
    elif symbol == "●":
        draw.ellipse(bounds, fill=color)
    else:
        draw.ellipse(bounds, outline=color)
        if symbol in ("◐", "◑"):
            angle = 90 if symbol == "◐" else 270
            draw.pieslice(bounds, angle, angle + 180, fill=color)


def render(design, page=0, width=1200):
    mm_w, mm_h = design.dimensions
    height = round(width * mm_h / mm_w)
    scale = width / 1000
    style = design.style
    background, ink, colors = style["background"], style["ink"], style["months"]
    shape = style["shape"]
    holiday_color = style["holiday"]
    image = Image.new("RGB", (width, height), "#" + background)
    draw = ImageDraw.Draw(image)

    def label(x, y, value, size, color=ink, anchor="lm", serif=False, bold=False, limit=None):
        size = max(6, round(size * scale))
        face = font(size, serif, bold, style["font"])
        while limit and size > 6 and draw.textlength(value, font=face) > limit:
            size -= 1
            face = font(size, serif, bold, style["font"])
        draw.text((x, y), value, font=face, fill="#" + color, anchor=anchor)

    margin = round(width * .05)
    inner = width - 2 * margin
    top = margin
    if page >= len(design.groups):
        title, rows = design.detail_pages[page - len(design.groups)]
        label(margin, top + 18*scale, f"{title} · {design.year}", 34, bold=True, limit=inner)
        label(margin, top + 55*scale, design.country, 19, limit=inner)
        columns = (margin, margin + inner*.18, margin + inner*.35)
        header_y = top + 100*scale
        for x, heading in zip(columns, design.detail_columns):
            label(x, header_y, heading, 18, bold=True)
        row_height = min(36*scale, (height - margin - header_y) / max(1, len(rows)+1))
        for index, (day, time, title) in enumerate(rows, 1):
            y = header_y + index*row_height
            draw.line((margin, y-row_height*.48, width-margin, y-row_height*.48), fill="#" + style["outline"])
            label(columns[0], y, day.isoformat(), 17)
            label(columns[1], y, time, 17)
            label(columns[2], y, title.replace("\n", " "), 18, limit=width-margin-columns[2])
        return image
    months = design.groups[page]
    cols = LAYOUT[design.layout][1]
    rows = (len(months) + cols - 1) // cols
    gap = round(width * .014)
    poster = design.layout == "Cartaz com capa"
    frame = design.layout == "Moldura fotográfica"
    strips = design.layout == "Tiras ilustradas"
    tags = design.layout == "Etiquetas ilustradas"
    light_ink = style["title"]
    masthead = design.banner
    if frame:
        diameter = round(min(inner * .39, height * .27))
        cx, cy = width - margin - diameter, top
        badge = Image.new("L", (diameter, diameter))
        ImageDraw.Draw(badge).ellipse((0, 0, diameter - 1, diameter - 1), fill=255)
        draw.ellipse((cx-4, cy-4, cx+diameter+4, cy+diameter+4), fill="#DAB56F")
        if masthead:
            image.paste(photo(masthead, diameter, diameter), (cx, cy), badge)
        else:
            draw.ellipse((cx, cy, cx+diameter, cy+diameter), fill="#F4E8D0")
        label(margin, top + diameter * .39, design.heading(page), 57, light_ink,
              serif=True, limit=inner - diameter - gap * 2)
        label(margin, top + diameter * .65, design.country, 23, light_ink,
              limit=inner - diameter - gap * 2)
        top += diameter + gap * 2
    else:
        if masthead and len(months) > 1:
            banner = round(height * (.33 if poster else .15))
            image.paste(photo(masthead, inner, banner), (margin, top))
            top += banner + gap
        label(margin, top + 32 * scale, design.heading(page), 56, light_ink,
              serif=design.theme not in {"Banda desenhada", "Desenhos animados retro"},
              bold=design.theme in {"Banda desenhada", "Desenhos animados retro"}, limit=inner)
        label(margin, top + 74 * scale, design.country, 22, light_ink, limit=inner)
        top += round(98 * scale)
    footer = height - margin
    legend = []
    if design.show_holidays:
        legend.append(("■", design.holiday_title))
    if design.show_moon:
        legend.append(("●◐○◑", design.calendar_text("Fases da Lua")))
    if design.show_seasons:
        legend.append(("◆", design.calendar_text("Início das estações")))
    if legend:
        legend_size = max(6, round(18*scale))
        for size in range(legend_size, 5, -1):
            face = font(size, family=style["font"])
            widths = [draw.textlength(text, font=face) + (len(symbols)+2)*size for symbols, text in legend]
            if sum(widths) <= inner:
                break
        legend_x = margin
        for (symbols, text), length in zip(legend, widths):
            for i, symbol in enumerate(symbols):
                draw_event_marker(draw, legend_x + (i+.5)*size, footer, max(.65, size*.24),
                                  symbol, "#" + light_ink)
            draw.text((legend_x + (len(symbols)+.3)*size, footer), text, font=face,
                      fill="#" + light_ink, anchor="lm")
            legend_x += length
    if design.display_notice:
        label(width - margin, footer - 16*scale, design.display_notice, 14, light_ink, anchor="rm", limit=inner)
    bottom = footer - round(23 * scale)
    monthly = len(months) == 1
    card_w = (inner - (cols - 1) * gap) // cols
    card_h = (bottom - top - (rows - 1) * gap) // rows
    if len(months) == 3:
        card_h = min(card_h, round(card_w * 1.45))
    for index, month in enumerate(months):
        x = margin + index % cols * (card_w + gap)
        y = top + index // cols * (card_h + gap)
        color = "#" + colors[(month - 1) % len(colors)]
        pad = max(3, round((12 if monthly else 7) * scale))
        comic = design.theme in {"Banda desenhada", "Desenhos animados retro"}
        outline = "#" + style["outline"]
        radius = round((18 if tags else 14) * scale) if shape == "Arredondado" else 0
        stroke = max(1, round((5 if shape == "Linha grossa" else 2) * scale))
        box = (x, y, x + card_w, y + card_h)
        body = color if tags or shape in {"Círculo", "Hexágono"} else "white"
        if shape == "Círculo":
            radius_px = min(card_w, card_h) / 2
            mid_x, mid_y = x + card_w / 2, y + card_h / 2
            points = [(mid_x - radius_px, mid_y - radius_px), (mid_x + radius_px, mid_y + radius_px)]
            draw.ellipse((*points[0], *points[1]), fill=body, outline=outline, width=stroke)
        elif shape == "Hexágono":
            points = [(x+card_w*.25,y), (x+card_w*.75,y), (x+card_w,y+card_h/2),
                      (x+card_w*.75,y+card_h), (x+card_w*.25,y+card_h), (x,y+card_h/2)]
            draw.polygon(points, fill=body, outline=outline, width=stroke)
        else:
            draw.rounded_rectangle(box, radius=radius, fill=body, outline=outline, width=stroke)
            if shape == "Linha dupla":
                inset = max(2, round(4 * scale))
                draw.rectangle((x+inset, y+inset, x+card_w-inset, y+card_h-inset), outline=outline, width=stroke)
        path = design.art(month)
        grid_x = x + pad
        grid_w = card_w - 2 * pad
        start = y + pad
        content_bottom = y + card_h - pad
        geometric = shape in {"Círculo", "Hexágono"}
        if geometric:
            area = min(card_w, card_h) if shape == "Círculo" else card_w
            grid_w = round(area * (.69 if shape == "Círculo" else .70))
            grid_x = round(x + (card_w - grid_w) / 2)
            safe_height = min(card_w, card_h) * .69 if shape == "Círculo" else card_h * .60
            start = round(y + (card_h - safe_height) / 2)
            content_bottom = start + safe_height
        if tags and not geometric:
            hole = max(3, round(7 * scale))
            mid = x + card_w / 2
            draw.ellipse((mid-hole, y+pad, mid+hole, y+pad+2*hole),
                         fill="#" + background, outline=outline)
            start += 2 * hole + pad
        if path and geometric:
            photo_bottom = round(start + (content_bottom - start) * .17)
            paste_shaped_photo(image, path, shape, points, photo_bottom - 1, stroke)
            start = photo_bottom + max(1, pad // 3)
        elif strips and path:
            side = round(card_w * .30)
            image.paste(photo(path, side, card_h - 2 * pad), (x + pad, y + pad))
            grid_x += side + pad
            grid_w -= side + pad
        elif path:
            art_h = max(1, round((content_bottom - start) * (.27 if monthly else .30 if tags else .37)))
            image.paste(photo(path, grid_w, art_h), (grid_x, start))
            start += art_h
        strip = min(round(40 * scale), max(2, round((content_bottom - start) * .19)))
        draw.rounded_rectangle((grid_x, start, grid_x + grid_w, start + strip),
                               radius=round(4 * scale), fill="#FFFFFF" if tags else color,
                               outline=outline if comic else None)
        label(grid_x + grid_w / 2, start + strip / 2, design.months[month], min(26, strip / scale * .93), style["month_title"],
              anchor="mm", serif=not comic, bold=comic, limit=grid_w)
        grid = start + strip + pad / 2
        cell_w = grid_w / 7
        step = (content_bottom - grid) / 7
        weeks = design.weeks(month)
        for col, weekday in enumerate(design.weekdays):
            weekend = (design.first + col) % 7 >= 5
            cx = grid_x + cell_w * (col + .5)
            label(cx, grid + step / 2, weekday, min(18, step / scale * .73),
                  "62736A" if weekend else ink, anchor="mm", bold=True, limit=cell_w*.83)
            for week, days in enumerate(weeks):
                day = days[col]
                cy = grid + step * (week + 1.5)
                holiday = design.holiday(month, day)
                if monthly:
                    draw.rectangle((round(cx - cell_w / 2), round(cy - step / 2),
                                    round(cx + cell_w / 2), round(cy + step / 2)),
                                   outline=color, fill="#FBE8EB" if holiday else "#FFFFFF")
                    cy -= step * .22
                elif holiday:
                    r = min(step * .48, cell_w * .44)
                    draw.ellipse((cx-r, cy-r, cx+r, cy+r), fill="#F8E2E6")
                if day:
                    events = design.sky(month, day)
                    number_color = holiday_color if holiday else "62736A" if weekend else ink
                    label(cx, cy, str(day), min(25 if monthly else 21, step / scale * .82),
                          number_color, anchor="mm", bold=bool(holiday), limit=cell_w*.95)
                    if events:
                        radius = max(.65, min(cell_w * .075, step * (.09 if monthly else .078)))
                        marker_y = cy + step * (.03 if monthly else .36)
                        for symbol, _, _ in events:
                            marker_x = cx + cell_w * (.30 if symbol == "◆" else -.30)
                            draw_event_marker(draw, marker_x, marker_y, radius, symbol, "#" + number_color)
                if monthly and holiday:
                    display = holiday.split(" ")
                    first_line = " ".join(display[:3])
                    second_line = " ".join(display[3:])
                    label(cx, cy + step * .29, first_line, 13, holiday_color, anchor="mm", limit=cell_w*.9)
                    if second_line:
                        label(cx, cy + step * .49, second_line, 13, holiday_color, anchor="mm", limit=cell_w*.9)
        if design.layout in CUT_LAYOUTS:
            dash = max(5, round(8 * scale))
            for edge in (y, y + card_h):
                for left in range(x, x + card_w, dash):
                    draw.line((left, edge, min(left + dash // 2, x + card_w), edge), fill="#859084")
            for edge in (x, x + card_w):
                for upper in range(y, y + card_h, dash):
                    draw.line((edge, upper, edge, min(upper + dash // 2, y + card_h)), fill="#859084")
    return image

