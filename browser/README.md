# GitHub Pages edition

The static edition reuses the desktop calendar engine and the existing web
editor. A Web Worker runs the Python code in Pyodide and loads artwork as
needed. The existing Python web server can still be started as documented
in the main README.

Run `python browser/build.py ../calendar-studio-pages` from the repository root
to assemble the site in a new directory. Serve that directory with a static
HTTP server, or publish its contents from the root of the `gh-pages` branch.
The build includes the bundled DejaVu fonts and their license.

The root URL follows the browser language. The generated language directories
open the editor in Portuguese, English, Spanish, French, German or Italian.
All entries share the same static assets.
