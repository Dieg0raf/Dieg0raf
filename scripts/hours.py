"""Writes this week's coding time (total hours, then one text bar per language) into README.md.

Needs WAKATIME_TOKEN: an OAuth token from https://wakatime.com/oauth
(plugin API keys can't read stats). Run: python3 scripts/hours.py

The section goes between the <!-- hours --> markers in README.md. If you didn't code this
week, the markers are left empty, so nothing shows.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://wakatime.com/api/v1/users/current/stats/last_7_days"
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
MARKERS = re.compile(r"<!-- hours -->.*?<!-- /hours -->", re.S)
ROWS = 5  # languages shown; the rest still count toward the hours
BAR = 25  # characters in each bar
NAME = 16  # longest language name before it gets shortened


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


def duration(seconds):
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def fit(name, most):
    """Shortens a language name that wouldn't fit in its column."""
    return name if len(name) <= most else name[: most - 1] + "…"


def draw(languages):
    """One line per language: name, hours, bar, share of the week. Returns a Markdown section."""
    total = sum(seconds for _, seconds in languages)
    top = [language for language in languages if language[0] != "Other"][:ROWS]  # "Other" is files WakaTime can't identify
    names = [fit(name, NAME) for name, _ in top]
    room = max([len(name) for name in names] or [0]) + 4
    lines = [f"{duration(total)} coded"] + ([""] if top else [])
    for name, (_, seconds) in zip(names, top):
        share = seconds / total
        filled = round(share * BAR)
        bar = "█" * filled + "░" * (BAR - filled)
        lines.append(f"{name:<{room}}{duration(seconds):>7}   {bar}  {round(share * 100):>3}%")
    return "### This week\n\n```text\n" + "\n".join(lines) + "\n```\n"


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
        block = "\n" + draw(languages) + "\n"
    text = README.read_text()
    if not MARKERS.search(text):
        sys.exit("README.md has no <!-- hours --> markers.")
    README.write_text(MARKERS.sub(lambda _: f"<!-- hours -->\n{block}<!-- /hours -->", text, count=1))


if __name__ == "__main__":
    main()
