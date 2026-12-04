import argparse
import os
import queue
import threading
import tkinter as tk
from dataclasses import replace
from datetime import date
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from appearance import APPEARANCES, system_appearance
from desktop_cli import add_options, export_command
from exporters import EXPORTERS, export
from calendar_model import Design, LANG, LAYOUT, PAPER, THEMES, countries, read_holidays, region_labels, render, theme_labels, theme_settings, default_focus, FocusedPhoto, collection_artwork, photo
from localization import LANGUAGE_CODES, translate, ui_code
from theme_store import SHAPES, FONTS, artwork_path, delete_theme, read_themes, save_theme, store_artwork

IMAGES = [("Imagens", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff")]
UI_PALETTES = {
    "light": dict(surface="#F5F3EE", ink="#263E34", field="#FFFFFF", button="#E9EEE6",
                  active="#D8E4DA", stage="#DFE3DC", border="#A7B8AC", line="#D9DFD6", muted="#64736B"),
    "dark": dict(surface="#1B2521", ink="#E4EFE8", field="#25332D", button="#34463B",
                 active="#415B4C", stage="#101914", border="#5B7667", line="#34463D", muted="#A5B9AC"),
}
PRESETS = {
    "Página de banda desenhada": ("Banda desenhada", "Tiras ilustradas"),
    "Cartaz de cinema": ("Cinema de aventura", "Cartaz com capa"),
    "Etiquetas de plasticina": ("Animação em plasticina", "Etiquetas ilustradas"),
    "Anuário de desenhos animados": ("Desenhos animados retro", "Anual · 4 colunas"),
    "Moldura de conto de fadas": ("Contos fantásticos", "Moldura fotográfica"),
    "Herbário mensal": ("Herbário", "Mensal"),
    "Calendário do bosque": ("Bosque", "Anual · 3 colunas"),
}


class ArtworkCrops(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=(10, 0, 0, 0))
        self.horizontal = ttk.Label(self)
        self.vertical = ttk.Label(self)
        self.horizontal.pack()
        self.vertical.pack(pady=(6, 0))

    def show(self, source, point):
        focused = FocusedPhoto(source, point)
        for label, size in ((self.horizontal, (152, 49)), (self.vertical, (53, 142))):
            label.picture = ImageTk.PhotoImage(photo(focused, *size))
            label.configure(image=label.picture)

    def clear(self):
        for label in (self.horizontal, self.vertical):
            label.configure(image="")
            label.picture = None


class Studio:
    def __init__(self, window, language=None, appearance="system"):
        self.language = ui_code(language)
        self.t = lambda text: translate(self.language, text)
        self.override = None
        self.layout_labels = {self.t(key): key for key in LAYOUT}
        self.window = window
        self.appearance = system_appearance() if appearance == "system" else appearance
        self.catalog = countries(self.language)
        self.page = 0
        self.photos = {}
        self.focus = {}
        self.cover = ""
        self.csv = ""
        self.pending = None
        self.result = queue.Queue()
        self.window.title("calendar-studio")
        self.window.geometry("1130x820")
        self.window.minsize(890, 690)
        self.ui_style = ttk.Style(window)
        self.ui_style.theme_use("clam")
        self.ui_style.configure("TButton", padding=(8, 5))
        self.ui_style.configure("Primary.TButton", background="#315643", foreground="white",
                                font=("Segoe UI", 10, "bold"), padding=(8, 9))
        self.window.columnconfigure(1, weight=1)
        self.window.rowconfigure(0, weight=1)

        controls = ttk.Frame(window, padding=(22, 16))
        controls.grid(row=0, column=0, sticky="ns")
        controls.columnconfigure(0, weight=2, minsize=192)
        controls.columnconfigure(1, weight=1)
        ttk.Label(controls, text=self.t("Estúdio de Calendários"), font=("Georgia", 17)).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self.year = self.field(controls, "Ano", 1, 0, default=str(min(date.today().year + 1, 9999)))
        self.lang = self.field(controls, "Idioma", 1, 1, LANG, LANGUAGE_CODES[self.language])
        portugal = next(label for label, code in self.catalog.items() if code == "PT")
        self.country = self.field(controls, "País ou território", 3, 0, self.catalog, portugal, span=2)
        self.region = self.field(controls, "Região", 5, 0, [""], "", span=2)
        self.region_box = self.last_box
        self.layout = self.field(controls, "Modelo", 7, 0, self.layout_labels, next(iter(self.layout_labels)), span=2)
        labels = theme_labels(self.language)
        self.theme_keys = {label: key for key, label in labels.items()}
        self.theme = self.field(controls, "Tema", 9, 0, self.theme_keys, labels["Bosque"])
        self.theme_box = self.last_box
        self.theme.trace_add("write", self.reset_override)
        self.paper = self.field(controls, "Papel", 9, 1, PAPER, "A4")
        ttk.Button(controls, text=self.t("Editar tema…"), command=self.edit_theme).grid(
            row=11, column=0, sticky="ew", padx=(0, 3), pady=(6, 2))
        ttk.Button(controls, text=self.t("Ponto de foco"), command=self.edit_focus).grid(
            row=11, column=1, sticky="ew", padx=(3, 0), pady=(6, 2))
        self.first = self.field(controls, "Primeiro dia", 12, 0, [self.t("Segunda"), self.t("Domingo")], self.t("Segunda"))
        self.orientation = self.field(controls, "Orientação", 12, 1, [self.t("Vertical"), self.t("Horizontal")], self.t("Vertical"))
        self.title = self.field(controls, "Título personalizado", 14, 0, default="", span=2)
        self.observed = tk.BooleanVar(value=True)
        self.show_holidays = tk.BooleanVar(value=True)
        self.show_moon = tk.BooleanVar(value=False)
        self.show_seasons = tk.BooleanVar(value=False)
        self.show_details = tk.BooleanVar(value=True)
        for index, (text, value) in enumerate((
            ("Mostrar feriados", self.show_holidays), ("Fases da Lua", self.show_moon),
            ("Início das estações", self.show_seasons), ("Página de detalhes", self.show_details)
        )):
            row, column = divmod(index, 2)
            ttk.Checkbutton(controls, text=self.t(text), variable=value, command=self.schedule).grid(
                row=16+row, column=column, sticky="w", pady=2)
        details_bar = ttk.Frame(controls)
        details_bar.grid(row=18, columnspan=2, sticky="ew", pady=(3, 0))
        ttk.Label(details_bar, text=self.t("Formato da lista de eventos")).pack(side="left", padx=(0, 6))
        detail_formats = [self.t("Lista cronológica"), self.t("Listas por categoria")]
        self.details_format = ttk.Combobox(details_bar, state="readonly", values=detail_formats, width=20)
        self.details_format.current(0)
        self.details_format.pack(side="left", fill="x", expand=True)
        self.details_format.bind("<<ComboboxSelected>>", self.schedule)
        self.show_details.trace_add("write", lambda *_: self.details_format.configure(
            state="readonly" if self.show_details.get() else "disabled"))
        ttk.Checkbutton(controls, text=self.t("Incluir dias de substituição"), variable=self.observed,
                        command=self.schedule).grid(row=19, columnspan=2, sticky="w", pady=(3, 7))
        ttk.Button(controls, text=self.t("Imagem de capa…"), command=self.choose_cover).grid(row=20, column=0, sticky="ew")
        ttk.Button(controls, text=self.t("Imagens dos meses…"), command=self.choose_months).grid(row=20, column=1, sticky="ew")
        ttk.Button(controls, text=self.t("Feriados CSV…"), command=self.choose_csv).grid(row=21, column=0, sticky="ew", pady=(5, 0))
        ttk.Button(controls, text=self.t("Limpar importações"), command=self.clear).grid(row=21, column=1, sticky="ew", pady=(5, 0))
        self.imports = ttk.Label(controls, text="", wraplength=286, font=("Segoe UI", 9))
        self.imports.grid(row=22, columnspan=2, sticky="w", pady=(4, 3))

        export_bar = ttk.Frame(controls)
        export_bar.grid(row=23, columnspan=2, sticky="ew", pady=(3, 0))
        export_bar.columnconfigure(1, weight=1)
        ttk.Label(export_bar, text=self.t("Tipo de ficheiro")).grid(row=0, column=0, sticky="w", pady=(0, 3))
        self.kind = tk.StringVar(value="PDF")
        ttk.Combobox(export_bar, textvariable=self.kind, values=tuple(EXPORTERS), state="readonly",
                     width=7).grid(row=1, column=0, sticky="nsw", padx=(0, 8))
        self.export_button = ttk.Button(export_bar, text=self.t("Exportar calendário…"),
                                        style="Primary.TButton", command=self.save)
        self.export_button.grid(row=1, column=1, sticky="ew")

        preview = ttk.Frame(window, padding=(4, 16, 18, 12))
        preview.grid(row=0, column=1, sticky="nsew")
        preview.rowconfigure(1, weight=1)
        preview.columnconfigure(0, weight=1)
        toolbar = ttk.Frame(preview)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 9))
        self.mode_button = ttk.Button(toolbar, width=3, command=self.toggle_appearance)
        self.mode_button.pack(side="right", padx=(8, 0))
        ttk.Label(toolbar, text=self.t("Pré-visualização"), font=("Georgia", 15)).pack(side="left")
        self.next = ttk.Button(toolbar, text="›", width=3, command=lambda: self.move(1))
        self.next.pack(side="right")
        self.counter = ttk.Label(toolbar, text="")
        self.counter.pack(side="right", padx=12)
        self.previous = ttk.Button(toolbar, text="‹", width=3, command=lambda: self.move(-1))
        self.previous.pack(side="right")
        presets = ttk.Frame(preview)
        presets.grid(row=1, column=0, sticky="ew", pady=(0, 9))
        ttk.Label(presets, text=self.t("Composições prontas")).pack(side="left", padx=(0, 10))
        self.presets = {self.t(key): value for key, value in PRESETS.items()}
        self.preset = ttk.Combobox(presets, values=list(self.presets), state="readonly", width=31)
        self.preset.pack(side="left", fill="x", expand=True)
        self.preset.set(self.t("Escolher composição…"))
        self.preset.bind("<<ComboboxSelected>>", self.apply_preset)
        preview.rowconfigure(1, weight=0)
        preview.rowconfigure(2, weight=1)
        self.canvas = tk.Canvas(preview, highlightthickness=0)
        self.canvas.grid(row=2, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", self.schedule)
        self.status = ttk.Label(preview, wraplength=540, text="")
        self.status.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.country.trace_add("write", self.rebuild_regions)
        self.rebuild_regions()
        self.clear()
        self.apply_appearance()
        self.poll = self.window.after(100, self.check_result)
        self.window.protocol("WM_DELETE_WINDOW", self.close)

    def toggle_appearance(self):
        self.appearance = "dark" if self.appearance == "light" else "light"
        self.apply_appearance()

    def apply_appearance(self):
        palette = UI_PALETTES[self.appearance]
        surface, ink, field = (palette[key] for key in ("surface", "ink", "field"))
        style = self.ui_style
        self.window.configure(bg=surface)
        self.window.option_add("*TCombobox*Listbox.background", field)
        self.window.option_add("*TCombobox*Listbox.foreground", ink)
        self.window.option_add("*TCombobox*Listbox.selectBackground", palette["active"])
        self.window.option_add("*TCombobox*Listbox.selectForeground", ink)
        style.configure("TFrame", background=surface)
        style.configure("TLabelframe", background=surface, bordercolor=palette["line"],
                        lightcolor=palette["line"], darkcolor=palette["line"])
        style.configure("TLabelframe.Label", background=surface, foreground=ink)
        style.configure("TNotebook", background=surface, bordercolor=palette["line"],
                        lightcolor=palette["line"], darkcolor=palette["line"])
        style.configure("TNotebook.Tab", background=palette["button"], foreground=ink,
                        bordercolor=palette["line"], lightcolor=palette["line"],
                        darkcolor=palette["line"], padding=(10, 5))
        style.map("TNotebook.Tab", background=[("selected", surface), ("active", palette["active"])],
                  foreground=[("disabled", palette["muted"]), ("!disabled", ink)])
        style.layout("Month.TRadiobutton", style.layout("TButton"))
        style.configure("Month.TRadiobutton", background=palette["button"], foreground=ink,
                        bordercolor=palette["line"], lightcolor=palette["button"],
                        darkcolor=palette["button"], padding=(6, 4), anchor="center")
        style.map("Month.TRadiobutton",
                  background=[("selected", palette["active"]), ("active", field)],
                  bordercolor=[("selected", palette["border"])],
                  foreground=[("!disabled", ink)])
        for name in ("TLabel", "TCheckbutton"):
            style.configure(name, background=surface, foreground=ink)
        style.map("TCheckbutton", background=[("active", surface)],
                  indicatorbackground=[("selected", "#5C9375"), ("!selected", field)])
        style.configure("TButton", background=palette["button"], foreground=ink,
                        bordercolor=palette["border"], lightcolor=palette["button"],
                        darkcolor=palette["button"])
        style.map("TButton", background=[("active", palette["active"])],
                  foreground=[("disabled", palette["muted"])])
        style.map("Primary.TButton", background=[("active", "#427158"), ("disabled", palette["muted"])])
        for name in ("TEntry", "TCombobox"):
            style.configure(name, fieldbackground=field, background=palette["button"],
                            foreground=ink, insertcolor=ink, arrowcolor=ink, bordercolor=palette["border"],
                            lightcolor=field, darkcolor=field)
            style.map(name, fieldbackground=[("readonly", field)], foreground=[("readonly", ink)],
                      selectbackground=[("readonly", field)], selectforeground=[("readonly", ink)])
        self.canvas.configure(bg=palette["stage"])
        dark = self.appearance == "dark"
        label = self.t("Modo claro" if dark else "Modo escuro")
        self.mode_button.configure(text="☀" if dark else "☾")
        self.mode_button.bind("<Enter>", lambda _: self.status.configure(text=label))
        self.mode_button.bind("<Leave>", self.schedule)

    def field(self, parent, label, row, col, choices=None, default="", span=1):
        ttk.Label(parent, text=self.t(label)).grid(row=row, column=col, columnspan=span,
                                         sticky="w", padx=3, pady=(3, 1))
        variable = tk.StringVar(value=default)
        if choices is None:
            box = ttk.Entry(parent, textvariable=variable, width=16)
        else:
            box = ttk.Combobox(parent, textvariable=variable, values=list(choices),
                               state="readonly", width=15)
        box.grid(row=row + 1, column=col, columnspan=span, sticky="ew", padx=3, ipady=1)
        variable.trace_add("write", self.schedule)
        self.last_box = box
        return variable

    def rebuild_regions(self, *_):
        country = self.catalog[self.country.get()]
        self.region_codes = {label: code for code, label in region_labels(country, self.language).items()}
        self.region_box.configure(values=["", *self.region_codes])
        self.region.set("")

    def design(self):
        try:
            year = int(self.year.get())
            if not 1 <= year <= 9999:
                raise ValueError()
        except ValueError as exc:
            raise ValueError(self.t("Introduza um ano entre 1 e 9999.")) from exc
        country = self.country.get()
        region = self.region.get()
        show_holidays = self.show_holidays.get()
        dates, notice = read_holidays(year, self.catalog[country], self.region_codes.get(region, ""), self.lang.get(),
                                      self.observed.get(), self.csv) if show_holidays else ({}, "")
        return Design(year, country + (f" · {region}" if region else ""), self.lang.get(),
                      6 if self.first.get() == self.t("Domingo") else 0, self.layout_labels[self.layout.get()], self.theme_keys[self.theme.get()],
                      self.paper.get(), self.orientation.get() == self.t("Horizontal"), self.title.get().strip(),
                      self.cover, self.photos.copy(), dates, self.t(notice), self.override, self.focus.copy(),
                      show_holidays=show_holidays, show_moon=self.show_moon.get(),
                      show_seasons=self.show_seasons.get(), show_details=self.show_details.get(),
                      group_details=self.details_format.current() == 1)

    def schedule(self, *_):
        if self.pending is not None:
            self.window.after_cancel(self.pending)
        self.pending = self.window.after(140, self.refresh)

    def refresh(self):
        self.pending = None
        self.canvas.delete("all")
        try:
            design = self.design()
            self.page = min(self.page, design.page_count - 1)
            cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
            w, h = design.dimensions
            width = max(120, min(cw - 30, round((ch - 26) * w / h)))
            preview = render(design, self.page, width)
            self.preview_image = ImageTk.PhotoImage(preview)
            self.canvas.create_image(cw / 2, ch / 2, image=self.preview_image)
            self.counter.configure(text=f"{self.page + 1} / {design.page_count}")
            self.previous.configure(state="normal" if self.page else "disabled")
            self.next.configure(state="normal" if self.page + 1 < design.page_count else "disabled")
            self.status.configure(text=design.display_notice or f"{self.t('Datas assinaladas no ano')} · {design.marked_date_count}")
        except Exception as exc:
            self.status.configure(text=str(exc))

    def reset_override(self, *_):
        self.override = None
        self.focus = {slot: point for slot, point in self.focus.items()
                      if (self.cover if slot == 0 else self.photos.get(slot))}

    def edit_theme(self):
        title = self.t("Editar tema…")
        dialog = tk.Toplevel(self.window)
        dialog.title(title)
        dialog.transient(self.window)
        workspace = ttk.Frame(dialog, padding=12)
        workspace.pack(fill="both", expand=True)
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(0, weight=1)
        notebook = ttk.Notebook(workspace)
        notebook.grid(row=0, column=0, sticky="nsew")
        body = ttk.Frame(notebook, padding=12)
        artwork_tab = ttk.Frame(notebook, padding=12)
        notebook.add(body, text=self.t("Estilo"))
        notebook.add(artwork_tab, text=self.t("Imagens dos meses"))
        dialog.grab_set()
        theme_label = self.theme.get()
        theme_key = self.theme_keys[theme_label]
        data = self.override or theme_settings(theme_key)
        family = tk.StringVar(value=data["font"])
        shape = tk.StringVar(value=self.t(data["shape"]))
        shapes = {self.t(item): item for item in SHAPES}
        selectors = ttk.Frame(body)
        selectors.pack(fill="x")
        for column, (label, variable, values) in enumerate((
            ("Fonte", family, FONTS), ("Forma dos meses", shape, tuple(shapes))
        )):
            selectors.columnconfigure(column, weight=1)
            ttk.Label(selectors, text=self.t(label)).grid(row=0, column=column, sticky="w", padx=3)
            ttk.Combobox(selectors, textvariable=variable, values=values, state="readonly").grid(
                row=1, column=column, sticky="ew", padx=3, pady=(2, 8))
        colors = {}

        def add_color(key, value, label, parent, index):
            variable = tk.StringVar(value=value)
            colors[key] = variable
            row, column = divmod(index, 3)
            parent.columnconfigure(column, weight=1, uniform="colors")
            item = ttk.Frame(parent)
            item.grid(row=row, column=column, sticky="ew", padx=4, pady=3)
            ttk.Label(item, text=label, wraplength=132).pack(anchor="w")
            button = tk.Button(item, width=9, relief="flat", borderwidth=0, padx=4)

            def paint():
                color = variable.get()
                rgb = tuple(int(color[i:i+2], 16) for i in (0, 2, 4))
                foreground = "#101510" if sum(x*y for x,y in zip(rgb, (.299,.587,.114))) > 135 else "white"
                button.configure(text="#" + color, bg="#" + color, fg=foreground)

            def choose():
                _, picked = colorchooser.askcolor("#" + variable.get(), parent=dialog)
                if picked:
                    variable.set(picked[1:].upper())
                    paint()
            button.configure(command=choose)
            paint()
            button.pack(fill="x", pady=(2, 0))

        calendar_colors = ttk.LabelFrame(body, text=self.t("Cores do calendário"), padding=4)
        calendar_colors.pack(fill="x", pady=(3, 5))
        for index, (key, label) in enumerate((
            ("background", "Fundo da página"), ("ink", "Texto dos dias"), ("title", "Título do calendário"),
            ("month_title", "Títulos dos meses"), ("outline", "Contorno"), ("holiday", "Feriados")
        )):
            add_color(key, data[key], self.t(label), calendar_colors, index)
        months = ttk.LabelFrame(body, text=self.t("Cores dos meses"), padding=4)
        months.pack(fill="x", pady=(3, 0))
        from babel.dates import get_month_names
        names = get_month_names(locale=self.language)
        for index, value in enumerate(data["months"]):
            add_color(index, value, names[index + 1].capitalize(), months, index)

        saved_art = {int(month): (artwork_path(item["image"]), item.get("focus"), item["image"])
                     for month, item in data.get("artwork", {}).items()}
        keep_collection = tk.BooleanVar(value=bool(data["collection"]))

        def settings():
            result = {key: value.get() for key, value in colors.items() if isinstance(key, str)}
            result.update(font=family.get(), shape=shapes[shape.get()], collection=data["collection"],
                          months=[colors[i].get() for i in range(12)], artwork=data.get("artwork", {}))
            return result

        preview_panel = ttk.LabelFrame(workspace, text=self.t("Pré-visualização"), padding=8)
        preview_panel.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        ttk.Label(preview_panel, text=theme_label, anchor="center", wraplength=320,
                  font=("Segoe UI", 11, "bold")).pack(fill="x", pady=(0, 5))
        preview = ttk.Label(preview_panel, anchor="center")
        preview.pack(fill="both", expand=True)
        navigation = ttk.Frame(preview_panel)
        navigation.pack(pady=(5, 0))
        preview_count = ttk.Label(navigation)
        current_page = self.page
        pending_preview = None

        def update_preview():
            nonlocal pending_preview, current_page
            pending_preview = None
            try:
                current = self.design()
                values = settings()
                values["collection"] = data["collection"] if keep_collection.get() else ""
                images = {str(m): (source, point) for m, (source, point, _) in saved_art.items()}
                imported_focus = {slot: point for slot, point in current.focus.items()
                                  if (current.cover if slot == 0 else current.photos.get(slot))}
                design = replace(current, override=values, artwork_draft=images, focus=imported_focus)
                count = design.page_count
                current_page = min(max(0, current_page), count - 1)
                image = render(design, current_page, 365)
                image.thumbnail((365, 430))
                preview.picture = ImageTk.PhotoImage(image)
                preview.configure(image=preview.picture, text="")
                preview_count.configure(text=f"{current_page + 1} / {count}")
                previous.configure(state="normal" if current_page else "disabled")
                following.configure(state="normal" if current_page + 1 < count else "disabled")
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                preview.configure(image="", text=str(exc), wraplength=310)

        def schedule_preview(*_args):
            nonlocal pending_preview
            if pending_preview is not None:
                dialog.after_cancel(pending_preview)
            pending_preview = dialog.after(160, update_preview)

        def navigate(delta):
            nonlocal current_page
            current_page += delta
            schedule_preview()

        def preview_month(month):
            nonlocal current_page
            current_page = (month - 1) // LAYOUT[self.layout_labels[self.layout.get()]][0]
            schedule_preview()

        previous = ttk.Button(navigation, text="‹", width=4, command=lambda: navigate(-1))
        previous.pack(side="left")
        preview_count.pack(side="left", padx=10)
        following = ttk.Button(navigation, text="›", width=4, command=lambda: navigate(1))
        following.pack(side="left")
        months_per_page = LAYOUT[self.layout_labels[self.layout.get()]][0]
        selected_month = min(self.page * months_per_page + 1, 12)
        self.theme_art_editor(artwork_tab, dialog, names, saved_art, keep_collection, data["collection"],
                              selected_month, preview_month)
        for variable in (family, shape, keep_collection, *colors.values()):
            variable.trace_add("write", schedule_preview)
        dialog.bind("<Destroy>", lambda event: dialog.after_cancel(pending_preview)
                    if event.widget is dialog and pending_preview is not None else None)
        schedule_preview()

        def apply():
            self.override = settings()
            self.schedule()

        new_name = tk.StringVar(value=theme_label)

        def select_theme(key):
            labels = theme_labels(self.language)
            self.theme_keys = {label: item for item, label in labels.items()}
            self.theme_box.configure(values=list(self.theme_keys))
            self.theme.set(labels[key])
            dialog.destroy()
            self.schedule()

        def delete():
            original = theme_key in THEMES
            action = self.t("Repor tema original…" if original else "Apagar tema…")
            question = ("Repor o tema original «{name}»? As alterações guardadas serão removidas."
                        if original else "Apagar o tema personalizado «{name}»?")
            if messagebox.askyesno(action, self.t(question).format(name=theme_label), parent=dialog):
                try:
                    delete_theme(theme_key)
                    select_theme(theme_key if original else "Bosque")
                except (OSError, ValueError) as exc:
                    messagebox.showerror(action, str(exc), parent=dialog)

        def save(as_new):
            name = new_name.get() if as_new else theme_key
            try:
                values = settings()
                values["collection"] = data["collection"] if keep_collection.get() else ""
                values["artwork"] = {
                    str(month): {"image": image_id or store_artwork(source), "focus": point}
                    for month, (source, point, image_id) in saved_art.items()
                }
                name = save_theme(name, values, replace=not as_new)
                select_theme(name)
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                messagebox.showerror(title, str(exc), parent=dialog)

        actions = ttk.Frame(dialog, padding=(14, 0, 14, 12))
        actions.pack(fill="x")
        ttk.Label(actions, text=self.t("Nome do tema")).grid(row=0, column=3, padx=(10, 4))
        ttk.Entry(actions, textvariable=new_name).grid(row=0, column=4, sticky="ew", padx=4)
        actions.columnconfigure(4, weight=1)
        for col, (label, action) in enumerate((
            ("Aplicar", apply), ("Guardar no tema", lambda: save(False)),
            ("Guardar como novo…", lambda: save(True))
        )):
            ttk.Button(actions, text=self.t(label), command=action).grid(
                row=0, column=col if col < 2 else 5, padx=4, pady=5)

        if theme_key in read_themes():
            action = self.t("Repor tema original…" if theme_key in THEMES else "Apagar tema…")
            ttk.Button(actions, text=action, command=delete).grid(
                row=1, column=0, columnspan=6, sticky="w", padx=4, pady=(0, 3))

    def theme_art_editor(self, body, dialog, names, artwork, keep_collection, collection,
                         initial_month, preview_month):
        month = tk.IntVar(value=initial_month)
        built_in = {number: collection_artwork(collection, number) for number in range(1, 13)}
        if collection:
            ttk.Checkbutton(body, text=self.t("Usar imagens da coleção nos meses sem imagem própria"),
                            variable=keep_collection).pack(anchor="w")
        months = ttk.Frame(body)
        months.pack(fill="x", pady=6)
        buttons = {}
        for number in range(1, 13):
            button = ttk.Radiobutton(months, variable=month, value=number, style="Month.TRadiobutton",
                                     command=lambda: draw())
            row, column = divmod(number - 1, 4)
            months.columnconfigure(column, weight=1, uniform="month")
            button.grid(row=row, column=column, sticky="ew", padx=2, pady=2)
            buttons[number] = button
        ttk.Label(body, text=self.t("Clique na parte da imagem que quer manter visível.")).pack(anchor="w")
        preview = ttk.Frame(body)
        preview.pack(fill="x", pady=6)
        canvas = tk.Canvas(preview, width=320, height=235, highlightthickness=0,
                           bg=UI_PALETTES[self.appearance]["surface"])
        canvas.pack(side="left")
        crops = ArtworkCrops(preview)
        crops.pack(side="left", anchor="n")
        bounds = None
        ttk.Label(body, text=self.t("As imagens e o foco são guardados com o tema.")).pack(anchor="w")
        status = ttk.Label(body)
        status.pack(anchor="w")

        def selected_artwork():
            number = month.get()
            if number in artwork:
                return artwork[number]
            inherited = built_in[number] if keep_collection.get() else None
            if inherited:
                return inherited, default_focus(inherited), None
            return None

        def draw():
            nonlocal bounds
            preview_month(month.get())
            bounds = None
            canvas.delete("all")
            crops.clear()
            for number, button in buttons.items():
                has_image = number in artwork or (keep_collection.get() and built_in[number])
                button.configure(text=names[number].capitalize() + (" ✓" if has_image else ""))
            item = selected_artwork()
            remove_button.configure(state="normal" if month.get() in artwork else "disabled")
            reset_button.configure(state="normal" if month.get() in artwork else "disabled")
            if not item:
                canvas.create_text(160, 117, text=self.t("Sem imagem para ajustar."),
                                   fill=UI_PALETTES[self.appearance]["ink"])
                return
            source, point, _ = item
            try:
                with Image.open(source) as raw:
                    picture = ImageOps.exif_transpose(raw)
                    picture.thumbnail((320, 235))
                    canvas.picture = ImageTk.PhotoImage(picture)
                w, h = picture.size
                x, y = (320-w)/2, (235-h)/2
                bounds = (x, y, w, h)
                canvas.create_image(x, y, image=canvas.picture, anchor="nw")
                fx, fy = point or (.5, .5)
                cx, cy = x+w*fx, y+h*fy
                canvas.create_oval(cx-6, cy-6, cx+6, cy+6, outline="black", width=4)
                canvas.create_oval(cx-6, cy-6, cx+6, cy+6, outline="white", width=2)
                crops.show(source, (fx, fy))
            except (ValueError, OSError, Image.DecompressionBombError) as exc:
                status.configure(text=str(exc))

        def pick(event):
            if bounds:
                x, y, w, h = bounds
                point = ((event.x-x)/w, (event.y-y)/h)
                if all(0 <= value <= 1 for value in point):
                    source, _, image_id = selected_artwork()
                    artwork[month.get()] = source, point, image_id
                    draw()

        def choose():
            path = filedialog.askopenfilename(parent=dialog, filetypes=IMAGES)
            if path:
                artwork[month.get()] = Path(path), None, None
                status.configure(text="")
                draw()

        def choose_all():
            paths = filedialog.askopenfilenames(parent=dialog, filetypes=IMAGES)
            if not paths:
                return
            if len(paths) != 12:
                status.configure(text=self.t("Selecione exatamente 12 imagens."))
                return
            ordered = sorted(map(Path, paths), key=lambda path: path.name.casefold())
            artwork.update({index: (path, None, None) for index, path in enumerate(ordered, 1)})
            status.configure(text="")
            draw()

        def remove():
            artwork.pop(month.get(), None)
            status.configure(text="")
            draw()

        def reset():
            item = artwork.get(month.get())
            if item:
                if item[2] is None and item[0] == built_in[month.get()]:
                    artwork.pop(month.get())
                else:
                    artwork[month.get()] = item[0], None, item[2]
                draw()

        canvas.bind("<Button-1>", pick)
        buttons_row = ttk.Frame(body)
        buttons_row.pack(fill="x")
        ttk.Button(buttons_row, text=self.t("Escolher imagem…"), command=choose).grid(
            row=0, column=0, sticky="w", padx=(0, 6))
        remove_button = ttk.Button(buttons_row, text=self.t("Remover imagem"), command=remove)
        remove_button.grid(row=0, column=1, padx=(0, 6))
        reset_button = ttk.Button(buttons_row, text=self.t("Repor foco"), command=reset)
        reset_button.grid(row=0, column=2)
        ttk.Button(buttons_row, text=self.t("Importar 12 imagens por ordem do nome…"), command=choose_all).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        keep_collection.trace_add("write", lambda *_: draw())
        draw()

    def apply_preset(self, _event=None):
        theme, layout = self.presets[self.preset.get()]
        self.page = 0
        self.theme.set(theme_labels(self.language)[theme])
        self.layout.set(self.t(layout))
        self.schedule()

    def move(self, delta):
        self.page = max(0, self.page + delta)
        self.schedule()

    def update_imports(self):
        labels = []
        if self.cover:
            labels.append(f"Capa: {Path(self.cover).name}")
        if self.photos:
            labels.append(f"{len(self.photos)} imagens mensais")
        if self.csv:
            labels.append(f"CSV: {Path(self.csv).name}")
        self.imports.configure(text=" · ".join(labels))
        self.schedule()

    def clear(self):
        self.cover = self.csv = ""
        self.photos.clear()
        self.focus.clear()
        self.update_imports()

    def edit_focus(self):
        try:
            design = replace(self.design(), focus={})
        except (ValueError, OSError) as exc:
            messagebox.showerror(self.t("Dados do calendário"), str(exc), parent=self.window)
            return
        slots = {self.t("Imagem de capa…"): 0}
        slots.update({name: month for month, name in design.months.items()})
        dialog = tk.Toplevel(self.window)
        dialog.title(self.t("Ponto de foco"))
        dialog.transient(self.window)
        body = ttk.Frame(dialog, padding=14)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=self.theme.get(), wraplength=500,
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))
        selection = ttk.Combobox(body, state="readonly", values=list(slots))
        selection.pack(fill="x")
        selection.current(0 if design.image_for_focus(0) else 1)
        ttk.Label(body, text=self.t("Clique na parte da imagem que quer manter visível.")).pack(pady=8)
        preview = ttk.Frame(body)
        preview.pack(fill="x")
        canvas = tk.Canvas(preview, width=500, height=430, highlightthickness=0,
                           bg=UI_PALETTES[self.appearance]["stage"])
        canvas.pack(side="left")
        crops = ArtworkCrops(preview)
        crops.pack(side="left", anchor="n")
        bounds = None

        def draw(_event=None):
            nonlocal bounds
            bounds = None
            canvas.delete("all")
            crops.clear()
            slot = slots[selection.get()]
            source = design.image_for_focus(slot)
            try:
                if not source:
                    raise ValueError(self.t("Sem imagem para ajustar."))
                with Image.open(source) as raw:
                    picture = ImageOps.exif_transpose(raw)
                    picture.thumbnail((500, 430))
                    canvas.picture = ImageTk.PhotoImage(picture)
                point = self.focus.get(slot)
                if point is None:
                    point = default_focus(design.focused(source, slot))
                fx, fy = point or (.5, .5)
                crops.show(source, (fx, fy))
            except (ValueError, OSError, Image.DecompressionBombError) as exc:
                crops.clear()
                canvas.create_text(250, 215, text=str(exc), fill=UI_PALETTES[self.appearance]["ink"])
                return
            w, h = picture.size
            x, y = (500 - w) / 2, (430 - h) / 2
            bounds = (x, y, w, h)
            canvas.create_image(x, y, image=canvas.picture, anchor="nw")
            cx, cy = x + w * fx, y + h * fy
            canvas.create_oval(cx-8, cy-8, cx+8, cy+8, outline="#111111", width=4)
            canvas.create_oval(cx-8, cy-8, cx+8, cy+8, outline="#FFFFFF", width=2)

        def pick(event):
            if bounds:
                x, y, w, h = bounds
                fx, fy = (event.x - x) / w, (event.y - y) / h
                if 0 <= fx <= 1 and 0 <= fy <= 1:
                    self.focus[slots[selection.get()]] = (fx, fy)
                    draw()
                    self.schedule()

        def reset():
            self.focus.pop(slots[selection.get()], None)
            draw()
            self.schedule()

        canvas.bind("<Button-1>", pick)
        selection.bind("<<ComboboxSelected>>", draw)
        ttk.Button(body, text=self.t("Repor foco"), command=reset).pack(side="left", pady=(8, 0))
        ttk.Button(body, text=self.t("Fechar"), command=dialog.destroy).pack(side="right", pady=(8, 0))
        draw()

    def choose_cover(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=IMAGES)
        if path:
            self.cover = path
            self.focus.pop(0, None)
            self.update_imports()

    def choose_months(self):
        try:
            design = self.design()
        except Exception as exc:
            messagebox.showerror(self.t("Dados do calendário"), str(exc), parent=self.window)
            return
        dialog = tk.Toplevel(self.window)
        dialog.title(self.t("Imagens dos meses"))
        dialog.transient(self.window)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        for month, name in design.months.items():
            value = tk.StringVar(value=Path(self.photos[month]).name if month in self.photos else "—")
            ttk.Label(body, text=name, width=13).grid(row=month, column=0, sticky="w")
            ttk.Label(body, textvariable=value, width=31).grid(row=month, column=1, sticky="w")
            def select(m=month, display=value):
                path = filedialog.askopenfilename(parent=dialog, filetypes=IMAGES)
                if path:
                    self.photos[m] = path
                    self.focus.pop(m, None)
                    display.set(Path(path).name)
                    self.update_imports()
            def remove(m=month, display=value):
                self.photos.pop(m, None)
                self.focus.pop(m, None)
                display.set("—")
                self.update_imports()
            ttk.Button(body, text=self.t("Escolher…"), command=select).grid(row=month, column=2)
            ttk.Button(body, text=self.t("Retirar"), command=remove).grid(row=month, column=3)
        ttk.Button(body, text=self.t("Fechar"), command=dialog.destroy).grid(row=13, column=3, pady=(10, 0))

    def choose_csv(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[("CSV", "*.csv")])
        if path:
            self.csv = path
            self.update_imports()

    def save(self):
        try:
            design = self.design()
        except Exception as exc:
            messagebox.showerror(self.t("Dados do calendário"), str(exc), parent=self.window)
            return
        kind = self.kind.get()
        suffix = EXPORTERS[kind][0]
        path = filedialog.asksaveasfilename(parent=self.window, defaultextension=suffix,
                                            filetypes=[(kind, "*" + suffix)],
                                            initialfile=f"calendar-{design.year}{suffix}")
        if not path:
            return
        if Path(path).suffix.lower() != suffix:
            messagebox.showerror(self.t("Exportação"), f"O ficheiro deve terminar em {suffix}.", parent=self.window)
            return
        self.export_button.state(["disabled"])
        self.export_button.configure(text=self.t("A exportar…"))
        def worker():
            try:
                export(design, path, kind)
                self.result.put((path, None))
            except Exception as exc:
                self.result.put((path, str(exc)))
        threading.Thread(target=worker, daemon=False).start()

    def close(self):
        self.window.after_cancel(self.poll)
        if self.pending is not None:
            self.window.after_cancel(self.pending)
        self.window.destroy()

    def check_result(self):
        try:
            path, error = self.result.get_nowait()
        except queue.Empty:
            self.poll = self.window.after(120, self.check_result)
            return
        self.export_button.configure(text=self.t("Exportar calendário…"))
        self.export_button.state(["!disabled"])
        if error:
            messagebox.showerror(self.t("Exportação"), error, parent=self.window)
        elif messagebox.askyesno(self.t("Exportação concluída"), f"{path}\n\n{self.t('Abrir o ficheiro?')}", parent=self.window):
            try:
                os.startfile(path)
            except (OSError, AttributeError) as exc:
                messagebox.showerror(self.t("Abrir ficheiro"), str(exc), parent=self.window)
        self.poll = self.window.after(120, self.check_result)


def main():
    parser = argparse.ArgumentParser(description="calendar-studio · desktop")
    parser.add_argument("--demo", type=Path, help="Export a 2027 Portugal sample to this directory")
    parser.add_argument("--ui-language", "--idioma-interface", metavar="LOCALE",
                        help="pt, en, es, fr, de, it (default: system language)")
    parser.add_argument("--appearance", "--modo-interface", choices=APPEARANCES, default="system",
                        help="system, light or dark (default: system)")
    cli_options = add_options(parser)
    args = parser.parse_args()
    defaults = parser.parse_args([])
    if args.output or args.list:
        if args.demo or (args.output and args.list):
            parser.error("Choose only one of --output, --list or --demo")
        export_command(parser, args, PRESETS)
        return
    if any(getattr(args, option) != getattr(defaults, option) for option in cli_options):
        parser.error("Use --output FILE to export from the command line")
    if args.demo:
        args.demo.mkdir(parents=True, exist_ok=True)
        dates, notice = read_holidays(2027, "PT", "", "Português", True, "")
        design = Design(2027, "Portugal (PT)", "Português", 0, "Anual · 3 colunas", "Bosque",
                        "A4", False, "", "", {}, dates, notice)
        for kind, (suffix, _) in EXPORTERS.items():
            export(design, args.demo / ("Portugal-2027" + suffix), kind)
        return
    window = tk.Tk()
    Studio(window, args.ui_language, args.appearance)
    window.mainloop()


if __name__ == "__main__":
    main()

