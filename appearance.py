"""System appearance used by the desktop and browser entry points."""

import os
import shutil
import subprocess
import sys

APPEARANCES = ("system", "light", "dark")


def system_appearance():
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if value else "dark"
        except OSError:
            return "light"

    gtk_theme = os.environ.get("GTK_THEME", "")
    if gtk_theme:
        return "dark" if "dark" in gtk_theme.casefold() else "light"

    for command in (
        ("gsettings", "get", "org.gnome.desktop.interface", "color-scheme"),
        ("kreadconfig6", "--file", "kdeglobals", "--group", "General", "--key", "ColorScheme"),
        ("kreadconfig5", "--file", "kdeglobals", "--group", "General", "--key", "ColorScheme"),
        ("gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"),
    ):
        executable = shutil.which(command[0])
        if executable is None:
            continue
        try:
            output = subprocess.run((executable, *command[1:]), capture_output=True, text=True,
                                    timeout=1, check=True).stdout.strip().lower()
        except (OSError, subprocess.SubprocessError):
            continue
        if "dark" in output:
            return "dark"
        if output and output not in {"'default'", "default"}:
            return "light"
    return "light"

