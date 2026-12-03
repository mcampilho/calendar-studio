from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageDraw

from calendar_model import CUT_LAYOUTS, LAYOUT, RED, image_stream, photo, render


def banner_image(design, width, height):
    if design.layout != "Moldura fotográfica":
        return photo(design.banner, width, height)
    banner = Image.new("RGB", (width, height), "#" + design.style["background"])
    diameter = min(width, height)
    circle = Image.new("L", (diameter, diameter))
    ImageDraw.Draw(circle).ellipse((1, 1, diameter - 2, diameter - 2), fill=255)
    banner.paste(photo(design.banner, diameter, diameter), ((width - diameter) // 2, 0), circle)
    return banner



def pdf(design, path):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph
    from reportlab.lib.styles import ParagraphStyle
    from xml.sax.saxutils import escape
    from calendar_model import font

    w, h = (value * 72 / 25.4 for value in design.dimensions)
    document = Canvas(path if hasattr(path, "write") else str(path), pagesize=(w, h))
    document.setTitle(design.heading(0))
    for page in range(len(design.groups)):
        image = render(design, page, round(w * 300 / 72))
        document.drawImage(ImageReader(image_stream(image)), 0, 0, w, h)
        document.showPage()
    if design.dates:
        face = font(12)
        name = "Helvetica"
        if getattr(face, "path", None):
            pdfmetrics.registerFont(TTFont("CalendarText", face.path))
            name = "CalendarText"
        style = ParagraphStyle("holiday", fontName=name, fontSize=10, leading=13)
        margin = 35

        def header():
            document.setFont(name, 23)
            document.setFillColor(HexColor("#" + design.style["ink"]))
            document.drawString(margin, h - 49, f"{design.holiday_title} · {design.year}")
            document.setFont(name, 10)
            document.drawString(margin, h - 67, design.country)
            return h - 92

        y = header()
        for day, title in design.dates.items():
            entry = Paragraph(escape(title), style)
            _, row_height = entry.wrap(w - 2 * margin - 48, h - 130)
            if y - row_height < margin:
                document.showPage()
                y = header()
            document.setFillColor(HexColor("#" + RED))
            document.drawString(margin, y - 10, f"{day:%d/%m}")
            entry.drawOn(document, margin + 48, y - row_height)
            y -= row_height + 7
    document.save()


def word(design, path):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.section import WD_ORIENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt, RGBColor

    document = Document()
    section = document.sections[0]
    width, height = design.dimensions
    section.orientation = WD_ORIENT.LANDSCAPE if design.landscape else WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = Mm(width), Mm(height)
    section.left_margin = section.right_margin = Mm(12)
    section.top_margin = section.bottom_margin = Mm(10)
    normal = document.styles["Normal"]
    normal.font.name = design.style["font"]
    normal.font.size = Pt(9)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = 1
    settings = design.style
    ink, colors = settings["ink"], settings["months"]
    page_fill = OxmlElement("w:background")
    page_fill.set(qn("w:color"), settings["background"])
    document._element.insert(0, page_fill)

    def fill(cell, color):
        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), color)
        cell._tc.get_or_add_tcPr().append(shading)

    def label(paragraph, value, size, color=ink, bold=False):
        run = paragraph.add_run(str(value))
        run.font.name = settings["font"]
        run.font.size = Pt(size)
        run.font.color.rgb = RGBColor.from_string(color)
        run.bold = bold

    for page, months in enumerate(design.groups):
        if page:
            document.add_page_break()
        cols = LAYOUT[design.layout][1]
        rows = (len(months) + cols - 1) // cols
        monthly = len(months) == 1
        card_width = (width - 24) / cols
        day_size = 13 if monthly else (7 if rows == 4 and design.landscape else 8 if rows == 4 else 9)
        title = document.add_paragraph(style="Title")
        title.paragraph_format.space_after = Pt(4)
        label(title, design.heading(page), 26, settings["title"])
        meta = document.add_paragraph()
        meta.paragraph_format.space_after = Pt(5)
        label(meta, design.country, 10)
        if design.banner and not monthly:
            banner_height = 13 if design.landscape and rows == 4 else 22 if rows == 4 else 30
            if design.layout in {"Cartaz com capa", "Moldura fotográfica"}:
                banner_height = 30 if design.landscape else 57
            document.add_picture(image_stream(banner_image(design, round((width - 24)*4),
                                                           banner_height*4)), width=Mm(width - 24))
        outer = document.add_table(rows=rows, cols=cols)
        outer.autofit = False
        if design.layout in CUT_LAYOUTS or settings["shape"] in {"Linha dupla", "Linha grossa"}:
            borders = OxmlElement("w:tblBorders")
            for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
                border = OxmlElement("w:" + edge)
                border.set(qn("w:val"), {"Linha dupla": "double", "Linha grossa": "thick"}.get(
                    settings["shape"], "dashed"))
                border.set(qn("w:color"), settings["outline"])
                border.set(qn("w:sz"), "16" if settings["shape"] == "Linha grossa" else "6")
                borders.append(border)
            outer._tbl.tblPr.append(borders)
        for column in outer.columns:
            column.width = Mm(card_width)
        for index, month in enumerate(months):
            frame = outer.cell(index // cols, index % cols)
            frame.width = Mm(card_width)
            p = frame.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            art = design.art(month)
            grid_host = frame
            grid_width = card_width
            if design.layout == "Etiquetas ilustradas":
                label(p, "○", 11, bold=True)
                p = frame.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if art and design.layout == "Tiras ilustradas":
                side = frame.add_table(rows=1, cols=2)
                side.autofit = False
                widths = (card_width * .30, card_width * .65)
                for col, value in enumerate(widths):
                    side.columns[col].width = Mm(value)
                    side.cell(0, col).width = Mm(value)
                pic_width = widths[0] - 4
                side.cell(0, 0).paragraphs[0].add_run().add_picture(
                    image_stream(photo(art, round(pic_width*4), 108)), width=Mm(pic_width))
                grid_host = side.cell(0, 1)
                grid_host.paragraphs[0].paragraph_format.line_spacing = Pt(3)
                grid_host.paragraphs[0].add_run(" ").font.size = Pt(3)
                grid_width = widths[1]
                art = None
            if art:
                art_height = 35 if monthly else (9 if design.landscape and rows == 4 else 20)
                p.add_run().add_picture(image_stream(photo(art, round((card_width - 5)*4),
                                                           art_height*4)), width=Mm(card_width - 5))
            else:
                p.paragraph_format.line_spacing = Pt(2)
            table = grid_host.add_table(rows=8, cols=7)
            table.autofit = False
            for column in table.columns:
                column.width = Mm((grid_width - 5) / 7)
            if monthly:
                table.style = "Table Grid"
                for row in table.rows[2:]:
                    row.height = Mm(min(20, (height - 110) / 6))
            month_cell = table.cell(0, 0).merge(table.cell(0, 6))
            fill(month_cell, colors[(month - 1) % len(colors)])
            month_cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            label(month_cell.paragraphs[0], design.months[month], 16 if monthly else 10, settings["month_title"], True)
            data = [design.weekdays] + design.weeks(month)
            for row, week in enumerate(data, 1):
                for col, value in enumerate(week):
                    cell = table.cell(row, col)
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    is_holiday = row > 1 and design.holiday(month, value)
                    if is_holiday:
                        fill(cell, "F8E2E6")
                    label(p, value or "", day_size, settings["holiday"] if is_holiday else ink, row == 1 or bool(is_holiday))
                    if is_holiday and monthly:
                        label(cell.add_paragraph(), is_holiday, 8, RED)
            frame.paragraphs[-1].paragraph_format.line_spacing = Pt(3)
            frame.paragraphs[-1].add_run(" ").font.size = Pt(3)
        label(document.add_paragraph(), "●  " + design.holiday_title, 9, RED)
        if design.notice:
            label(document.add_paragraph(), design.notice, 8)
    if design.dates:
        document.add_page_break()
        document.add_heading(f"{design.holiday_title} {design.year}", level=1)
        for day, value in design.dates.items():
            p = document.add_paragraph()
            label(p, f"{day:%d/%m}  ", 10, RED, True)
            label(p, value, 10)
    document.save(path)


def excel(design, path):
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.drawing.image import Image as SheetImage
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    book = Workbook()
    book.remove(book.active)
    settings = design.style
    background, ink, colors = settings["background"], settings["ink"], settings["months"]
    cols = LAYOUT[design.layout][1]
    monthly = design.layout == "Mensal"
    strips = design.layout == "Tiras ilustradas"
    tags = design.layout == "Etiquetas ilustradas"
    left_cols = 3 if strips else 0
    stride = 8 + left_cols
    light_ink = settings["title"]

    def cell(sheet, row, col, value, *, size=10, color=ink, fill=background, bold=False):
        item = sheet.cell(row, col, value)
        if isinstance(value, str):
            item.data_type = "s"
        item.font = Font(name=settings["font"], size=size, color=color, bold=bold)
        item.fill = PatternFill("solid", fgColor=fill)
        item.alignment = Alignment(horizontal="center", vertical="center")
        return item

    for page, months in enumerate(design.groups):
        name = design.months[months[0]] if monthly else f"T{page + 1}" if len(months) == 3 else f"S{page + 1}" if strips else str(design.year)
        sheet = book.create_sheet(name)
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToWidth = sheet.page_setup.fitToHeight = 1
        sheet.page_setup.orientation = "landscape" if design.landscape else "portrait"
        sheet.page_setup.paperSize = getattr(sheet, "PAPERSIZE_" + design.paper.upper())
        last_col = cols * stride - 1
        for col in range(1, last_col + 1):
            sheet.column_dimensions[get_column_letter(col)].width = 2 if col % stride == 0 else (13 if monthly else 5.2)
        for row, value, size in [(1, design.heading(page), 24), (2, design.country, 11)]:
            sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=last_col)
            cell(sheet, row, 1, value, size=size, bold=row == 1, color=light_ink)
        sheet.row_dimensions[1].height = 35
        beginning = 4
        if design.banner and not monthly:
            banner_w = cols * (255 + left_cols * 41) + (cols - 1) * 19
            banner_h = 175 if design.layout in {"Cartaz com capa", "Moldura fotográfica"} else 120
            sheet.row_dimensions[4].height = banner_h * .76
            sheet.add_image(SheetImage(image_stream(banner_image(design, banner_w, banner_h))), "A4")
            beginning = 6
        for index, month in enumerate(months):
            start = beginning + (index // cols) * 11
            origin = (index % cols) * stride + 1
            col = origin + left_cols
            if tags:
                sheet.merge_cells(start_row=start, start_column=col, end_row=start, end_column=col+6)
                cell(sheet, start, col, "○", fill="FFFFFF", bold=True)
                sheet.row_dimensions[start].height = 16
                start += 1
            color = colors[(month-1) % len(colors)]
            art = design.art(month) or (design.cover if monthly else None)
            sheet.row_dimensions[start].height = 116 if monthly and art else 62 if art else (
                sheet.row_dimensions[start].height or 15)
            if art:
                art_w, art_h = (665, 152) if monthly else (117, 170) if strips else (255, 81)
                if strips:
                    sheet.row_dimensions[start].height = 3
                sheet.add_image(SheetImage(image_stream(photo(art, art_w, art_h))),
                                f"{get_column_letter(origin)}{start}")
            sheet.merge_cells(start_row=start + 1, start_column=col, end_row=start + 1, end_column=col + 6)
            cell(sheet, start + 1, col, design.months[month], size=15, fill=color, color=settings["month_title"], bold=True)
            sheet.row_dimensions[start + 1].height = 23
            for row, values in enumerate([design.weekdays] + design.weeks(month), start + 2):
                sheet.row_dimensions[row].height = 49 if monthly and row > start + 2 else 17
                for index_col, value in enumerate(values):
                    is_holiday = row > start + 2 and design.holiday(month, value)
                    item = cell(sheet, row, col + index_col, value or None,
                                color=settings["holiday"] if is_holiday else ink,
                                fill="F8E2E6" if is_holiday else color if row == start + 2 or tags else "FFFFFF",
                                bold=bool(is_holiday) or row == start + 2)
                    if is_holiday:
                        item.comment = Comment(is_holiday, design.holiday_title)
            border_style = {"Linha dupla": "double", "Linha grossa": "thick"}.get(settings["shape"])
            if border_style:
                edge = Side(style=border_style, color=settings["outline"])
                for row_index in range(start, start+9):
                    for col_index in range(origin, col+7):
                        sheet.cell(row_index, col_index).border = Border(
                            top=edge if row_index == start else None,
                            bottom=edge if row_index == start+8 else None,
                            left=edge if col_index == origin else None,
                            right=edge if col_index == col+6 else None)
        footer = beginning + ((len(months) + cols - 1) // cols) * 11
        sheet.merge_cells(start_row=footer, start_column=1, end_row=footer, end_column=last_col)
        cell(sheet, footer, 1, "● " + design.holiday_title + (" · " + design.notice if design.notice else ""),
             color=settings["title"])
        sheet.print_area = f"A1:{get_column_letter(last_col)}{footer}"
    sheet = book.create_sheet(design.holiday_title)
    sheet.column_dimensions["A"].width = 16
    sheet.column_dimensions["B"].width = 75
    cell(sheet, 1, 1, str(design.year), bold=True)
    cell(sheet, 1, 2, design.holiday_title, bold=True)
    for row, (day, value) in enumerate(design.dates.items(), 2):
        cell(sheet, row, 1, day.isoformat(), color=RED)
        cell(sheet, row, 2, value).alignment = Alignment(wrap_text=True, vertical="center")
        sheet.row_dimensions[row].height = max(20, 15 * ((len(value) + 60) // 61))
    if design.notice:
        cell(sheet, sheet.max_row + 1, 2, design.notice)
    sheet.freeze_panes = "B2"
    book.save(path)


EXPORTERS = {"PDF": (".pdf", pdf), "Word": (".docx", word), "Excel": (".xlsx", excel)}


def export(design, file, kind):
    suffix, writer = EXPORTERS[kind]
    destination = Path(file)
    with NamedTemporaryFile(dir=destination.parent, suffix=suffix, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        writer(design, temporary)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)

