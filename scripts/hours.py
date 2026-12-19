"""Draws this week's coding time (total hours, then one bar per language) and puts it in README.md.

Needs WAKATIME_TOKEN: an OAuth token from https://wakatime.com/oauth
(plugin API keys can't read stats). Run: python3 scripts/hours.py

The drawing goes between the <!-- hours --> markers in README.md. If you didn't code this
week, the markers are left empty, so nothing shows.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

URL = "https://wakatime.com/api/v1/users/current/stats/last_7_days"
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
OUT = ROOT / "assets"
MARKERS = re.compile(r"<!-- hours -->.*?<!-- /hours -->", re.S)
FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"
ROWS = 5  # languages shown; the rest still count toward the hours
THEMES = {
    "light": {"track": "#eaeef2", "text": "#1f2328", "muted": "#59636e", "accent": "#c24e0a", "bar": "#8c959f"},
    "dark": {"track": "#262c36", "text": "#e6edf3", "muted": "#9198a1", "accent": "#f0722b", "bar": "#9198a1"},
}
# name: room for the language name, time: room for the hours on the right
LAYOUTS = {
    "desktop": {"width": 846, "size": 14, "row": 32, "name": 130, "time": 80},
    "phone": {"width": 360, "size": 13, "row": 30, "name": 100, "time": 64},
}


def fetch(token):
    """Returns the stats, waiting for WakaTime to finish calculating them."""
    request = urllib.request.Request(URL, headers={"Authorization": f"Bearer {token}", "User-Agent": "readme-hours"})
    data = {}
    for attempt in range(5):
        if attempt:
            time.sleep(20)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.load(response).get("data") or {}
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                sys.exit(f"WakaTime refused the token ({error.code}). Get a new one at https://wakatime.com/oauth")
            print(f"WakaTime returned {error.code}, retrying")
            continue
        except urllib.error.URLError as error:
            print(f"Couldn't reach WakaTime ({error.reason}), retrying")
            continue
        if data.get("is_up_to_date"):
            return data
    if "languages" in data:
        return data  # slightly old numbers are better than none
    sys.exit("WakaTime sent no stats. Leaving the README as it is.")


def text(x, y, value, size, color, weight=400, anchor="start"):
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(value)}</text>'


def duration(seconds):
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def fit(name, room, size):
    """Shortens a language name that wouldn't fit in its column."""
    most = int(room / (size * 0.6))
    return name if len(name) <= most else name[: most - 1] + "…"


def draw(languages, theme, layout):
    """One row per language: name, bar, hours. Returns the drawing and a description of it."""
    width, size, row = layout["width"], layout["size"], layout["row"]
    total = sum(seconds for _, seconds in languages)
    top = [language for language in languages if language[0] != "Other"][:ROWS]  # "Other" is files WakaTime can't identify
    hours = f"{duration(total)} coded this week"
    out = text(0, size + 2, hours, size + 1, theme["text"], 600)
    y = size + 2 + row
    left, right = layout["name"], width - layout["time"]
    most = max([seconds for _, seconds in top] or [1])
    for i, (name, seconds) in enumerate(top):
        filled = max(8, (right - left) * seconds / most)
        out += text(0, y, fit(name, left - 10, size), size, theme["text"])
        out += f'<rect x="{left}" y="{y - 9}" width="{right - left}" height="8" rx="4" fill="{theme["track"]}"/>'
        out += f'<rect x="{left}" y="{y - 9}" width="{filled:.1f}" height="8" rx="4" fill="{theme["accent"] if i == 0 else theme["bar"]}"/>'
        out += text(width, y, duration(seconds), size, theme["muted"], anchor="end")
        y += row
    summary = f"{hours}: " + ", ".join(f"{name} {duration(seconds)}" for name, seconds in top)
    height = y - row + 6
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{escape(summary, quote=True)}" font-family="{FONT}">{out}</svg>\n'
    )
    return svg, summary


def main():
    token = os.environ.get("WAKATIME_TOKEN")
    if not token:
        print("No WAKATIME_TOKEN, so the README stays as it is.")
        return
    stats = fetch(token)
    languages = [(l["name"], l["total_seconds"]) for l in stats.get("languages", []) if l["total_seconds"] > 0]
    languages.sort(key=lambda l: -l[1])

    block = ""
    if round(sum(seconds for _, seconds in languages) / 60):
        OUT.mkdir(exist_ok=True)
        for theme_name, theme in THEMES.items():
            for layout_name, layout in LAYOUTS.items():
                svg, summary = draw(languages, theme, layout)
                (OUT / f"hours-{layout_name}-{theme_name}.svg").write_text(svg)
        block = (
            "\n<picture>\n"
            '  <source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="assets/hours-phone-dark.svg">\n'
            '  <source media="(max-width: 600px)" srcset="assets/hours-phone-light.svg">\n'
            '  <source media="(prefers-color-scheme: dark)" srcset="assets/hours-desktop-dark.svg">\n'
            f'  <img width="100%" alt="{escape(summary, quote=True)}" src="assets/hours-desktop-light.svg">\n'
            "</picture>\n\n"
        )
    text = README.read_text()
    if not MARKERS.search(text):
        sys.exit("README.md has no <!-- hours --> markers.")
    README.write_text(MARKERS.sub(lambda _: f"<!-- hours -->\n{block}<!-- /hours -->", text, count=1))


if __name__ == "__main__":
    main()
