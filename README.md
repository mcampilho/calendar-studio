# calendar-studio

Create illustrated Gregorian calendars with a desktop or local browser interface. Export to PDF, editable Word tables, or editable Excel workbooks.

Use the [GitHub Pages editor](https://mcampilho.github.io/calendar-studio/) to create a calendar directly in your browser. The first visit downloads the Python runtime and its packages. Theme changes are saved in your browser, and imported files are processed there. The hosted editor substitutes DejaVu fonts for the desktop typefaces.

Open the editor in [Português](https://mcampilho.github.io/calendar-studio/pt/) · [English](https://mcampilho.github.io/calendar-studio/en/) · [Español](https://mcampilho.github.io/calendar-studio/es/) · [Français](https://mcampilho.github.io/calendar-studio/fr/) · [Deutsch](https://mcampilho.github.io/calendar-studio/de/) · [Italiano](https://mcampilho.github.io/calendar-studio/it/). The main address uses your browser’s language.

![Three calendar layouts with Art Deco, Japanese art and Baroque illustrations](docs/images/calendar-layouts.jpg)

From left to right, an Art Deco annual calendar, a Japanese art monthly planner, and Baroque illustrated strips.

## Quick start

On Windows, double-click **Open Desktop.cmd** or **Open in Browser.cmd**. The first run creates a virtual environment and installs the dependencies. Python 3.11 or later is required. The browser edition opens on `http://127.0.0.1:8765/` and runs on your computer. Keep its launcher window open while you use it.

On Windows or Linux, install the dependencies in a virtual environment and run:

```sh
python -m pip install -r requirements.txt
python calendar_studio.py
python web_studio.py
```

The desktop edition also requires Tkinter. On Linux, your distribution may package it separately as `python3-tk`.

### Windows executable

Download `Calendar-Studio-Windows-x64.zip` from [Releases](https://github.com/mcampilho/calendar-studio/releases), extract the folder, and open `Calendar-Studio-Windows-x64.exe` on 64-bit Windows. Keep the executable beside its `_internal` folder. It includes Python, the desktop interface and the built-in artwork. The executable stores its custom themes in `%LOCALAPPDATA%/Calendar Studio`. To compile it from source on Windows, install the project requirements and `PyInstaller==6.22.3`, then run `python build_windows.py`. The output is written to `dist/`.

## Interface settings

```sh
python calendar_studio.py --ui-language en --appearance dark
python web_studio.py --ui-language pt-PT --appearance light
```

Both interfaces support Portuguese, English, Spanish, French, German and Italian. With no language argument, the app uses the system language and falls back to English. Choose the calendar language independently.

The default appearance is `system`. The desktop edition reads the Windows app setting or the Linux desktop preference when available. The browser edition follows the browser’s system preference. Use the moon or sun button to switch appearance during a session. The options are `system`, `light` and `dark`. The interface setting leaves the calendar’s theme colors as selected.

The browser launcher also accepts `--port 8766` and `--no-browser`.

## Command-line export

Pass `--output` to generate a calendar without opening the interface. The format is inferred from `.pdf`, `.docx`, or `.xlsx`. You can also pass `--format pdf`, `--format word`, or `--format excel`. Use `--force` to replace an existing file.

```powershell
python calendar_studio.py --year 2027 --country PT --region Lisboa --calendar-language en --layout annual-3 --theme woodland --moon --seasons --details-format category --output calendar.pdf
.\Calendar-Studio-Windows-x64.exe --year 2027 --layout monthly --no-holidays --output calendar.xlsx
```

Use `--help` for the full options and `--list layouts`, `--list themes`, `--list presets`, or `--country PT --list regions` to discover values. The calendar language is independent of `--ui-language`.

Set the paper, orientation, first weekday, title and preset. Toggle holidays, substitute holidays, Moon phases, seasonal events and details with their positive or negative switches, such as `--no-details`. Import files using `--cover "cover.jpg"`, `--photo "1=january.jpg"` and `--holidays-csv holidays.csv`. Set focal points with `--focus 1=0.25,0.40` for a month or `--focus cover=0.5,0.4` for the cover. Adjust the style using `--font`, `--shape`, `--color background=FFF5ED`, `--month-color 1=FFDFAA`, or `--style file.json`.

The same executable opens the desktop interface when started without export options. Run it from a terminal to see messages and the exit code.

## Themes and layouts

Combine one of the 33 themes with one of nine layouts, including annual posters, monthly planners, illustrated strips and cut-out tags. Thirty themes include original monthly illustrations. The [seasonal art catalogue](ART-COLLECTIONS.md) lists the 23 new collections and the scene for each month. You can import a cover and individual month images.

In **Edit theme**, choose a typeface, a month frame and colors for the page, headings, dates, borders, holidays and individual months. Apply your edits for the current session, save them over the selected theme, or save a new theme. Both editions share the local `user-themes.json` file.

In the desktop and local web editors, open **Edit theme → Month images** to assign an image and a focal point to each month. The previews show horizontal and vertical crops. The calendar preview updates as you edit the style, photos or focal points, before you save. Clear the collection checkbox to build a theme with your own art, then save it as a new theme or update the selected one. Keep the `user-theme-art/` directory together with `user-themes.json` when copying your themes.

To remove a custom theme, select it and choose **Edit theme → Delete theme…**. If you have saved changes over a built-in theme, **Restore original theme…** removes those changes. The theme JSON and the `user-theme-art/` folder are excluded by `.gitignore`.

Circle and hexagon frames crop illustrations to the upper outline in the preview and PDF. Word and Excel use rectangular grids so the dates remain editable.

Use **Focal point** to pick the cover or a month and click the subject you want to keep visible. This works with built-in and imported images. The chosen point is used in the preview and exports for that session. **Reset focus** restores the original crop.

## Holidays and CSV

Use the independent checkboxes to show holidays, the four principal Moon phases, the astronomical starts of seasons, and the details pages. Choose one chronological list or separate lists for holidays, Moon phases, and seasonal events. Excel adds a worksheet for each list. Astronomical dates and times use UTC and are available from 1700 through 2200. Equinoxes and solstices are named by month so the labels apply in both hemispheres. Times are approximate and shown to the minute.

Dates support the proleptic Gregorian calendar from year 1 to 9999. Automatic public holidays depend on the country, region and year covered by [python-holidays](https://holidays.readthedocs.io/). Import a UTF-8 CSV to add local holidays or override a date’s name.

```csv
date;name
2027-06-13;Saint Anthony’s Day — Lisbon
```

Use a comma or semicolon as the delimiter. Rows from other years are ignored. If a date appears more than once, the last row wins.

[Portuguese documentation](README.pt.md)

## License

Project files are available under the [MIT License](LICENSE). The bundled [DejaVu fonts](browser/fonts/LICENSE_DEJAVU) carry their own license.
