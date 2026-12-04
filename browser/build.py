"""Build the static editor into a new output directory."""
import argparse
import ast
import json
from pathlib import Path
from runpy import run_path
from shutil import copy2, copytree

ROOT = Path(__file__).resolve().parents[1]


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r} in the shared interface")
    return text.replace(old, new)


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    (output / ".nojekyll").touch()
    copy2(ROOT / "LICENSE", output)
    for name in ("worker.js", "transport.js", "browser_api.py"):
        copy2(ROOT / "browser" / name, output)
    for name in ("appearance", "art_themes", "astronomy_events", "calendar_model", "exporters",
                 "localization", "theme_store", "web_studio"):
        copy2(ROOT / f"{name}.py", output)
    desktop = ast.parse((ROOT / "calendar_studio.py").read_text(encoding="utf-8"))
    presets = next(ast.literal_eval(node.value) for node in desktop.body
                   if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "PRESETS" for target in node.targets))
    (output / "presets.json").write_text(json.dumps(presets, ensure_ascii=False), encoding="utf-8")
    copytree(ROOT / "art", output / "art")
    copytree(ROOT / "browser" / "fonts", output / "fonts")
    copy2(ROOT / "web" / "estudio.css", output)
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    html = replace_once(html, 'href="/estudio.css"', 'href="./estudio.css"')
    html = replace_once(html, '<script defer src="/estudio.js">', '<script defer src="./transport.js"></script><script defer src="./estudio.js">')
    (output / "index.html").write_text(html, encoding="utf-8")
    languages = run_path(str(ROOT / "localization.py"))["LANGUAGE_CODES"]
    for language in languages:
        entry = replace_once(html, '<html lang="pt">', f'<html lang="{language}" data-ui-language="{language}">')
        entry = replace_once(entry, "<head>", '<head>\n<base href="../">')
        directory = output / language
        directory.mkdir()
        (directory / "index.html").write_text(entry, encoding="utf-8")
    script = (ROOT / "web" / "estudio.js").read_text(encoding="utf-8")
    script = replace_once(script, 'fetch(language ? "/config?ui=" + encodeURIComponent(language) : "/config")',
                          'browserRequest("/config", {ui: language || navigator.language})')
    script = replace_once(script, 'fetch(path, {method: "POST", headers: {"Content-Type": "application/json"},\n    body: JSON.stringify(payload)})',
                          'browserRequest(path, payload)')
    script = replace_once(script, '"/art?collection=" + encodeURIComponent(folder) + "&month=" + month',
                          '"./art/" + encodeURIComponent(folder) + "/" + month + ".jpg"')
    script = replace_once(script, 'async function setup(language) {', 'async function setup(language, ready) {')
    script = replace_once(script, 'if (first) byId("year").value = config.year;',
                          'if (first) byId("year").value = config.year;\n  ready?.();')
    script = replace_once(script, 'setup().catch(showError);', 'startBrowserEditor(setup, showError);')
    (output / "estudio.js").write_text(script, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
