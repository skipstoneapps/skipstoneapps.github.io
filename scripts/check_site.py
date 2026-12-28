#!/usr/bin/env python3
"""Checks the website for the mistakes that have reached the live site before.

Run from the repo root:   python3 scripts/check_site.py
The pre-commit hook runs it against exactly what is about to be committed:
                          python3 scripts/check_site.py <folder with the staged files>

When an app launches: set its "app_store" link below and put the same link on
its page. When a policy must always say something, add it to "privacy_must_say".
"""
import datetime
import pathlib
import re
import subprocess
import sys

APPS = {
    "gridspace": {
        "name": "GridSpace",
        # Released: the page must carry this link and no greyed-out button
        "app_store": "https://apps.apple.com/us/app/id6772653161",
        "privacy_must_say": [
            "Google AdMob",
            "Ad performance data from AdMob may be shared with Firebase Analytics",
        ],
    },
    "quotewells": {
        "name": "Quotewells",
        "app_store": "https://apps.apple.com/app/id6840039298",
        "privacy_must_say": ["Firebase Analytics", "Firebase Crashlytics", "does not display ads"],
    },
    "ripplezen": {
        "name": "RippleZen",
        "app_store": "https://apps.apple.com/app/id6840470536",
        "privacy_must_say": ["Firebase Analytics", "Firebase Crashlytics", "does not display ads"],
    },
}

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
problems = []


def read(name):
    path = root / name
    return path.read_text(encoding="utf-8") if path.is_file() else None


def last_updated(html):
    found = re.search(r"Last updated:</strong>\s*([A-Z][a-z]+ \d{1,2}, \d{4})", html or "")
    return datetime.datetime.strptime(found.group(1), "%B %d, %Y").date() if found else None


def committed(name):
    """The file as of the last commit, or None if it is new."""
    result = subprocess.run(["git", "show", f"HEAD:{name}"], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


home, support = read("index.html") or "", read("support.html") or ""

for slug, app in APPS.items():
    name = app["name"]
    page, privacy = read(f"{slug}.html"), read(f"privacy-{slug}.html")
    listed = f'href="{slug}.html"' in home

    # An app's files go live together, so an unfinished app can stay out of a commit
    if page is None and privacy is None and not listed:
        if committed(f"{slug}.html") is not None:
            problems.append(f"{name}: its pages have been removed")
        continue

    if page is None:
        problems.append(f"{name}: {slug}.html is missing")
    if privacy is None:
        problems.append(f"{name}: privacy-{slug}.html is missing")
    if not listed:
        problems.append(f"{name}: no card linking to {slug}.html on the home page")
    if f"mailto:{slug}@skipstoneapps.com" not in support:
        problems.append(f"{name}: no support card with {slug}@skipstoneapps.com on the support page")

    if page is not None:
        if f'href="privacy-{slug}.html"' not in page:
            problems.append(f"{slug}.html: no link to its privacy policy")
        if app["app_store"]:
            if f'href="{app["app_store"]}"' not in page:
                problems.append(f"{slug}.html: App Store link is missing ({app['app_store']})")
            if "btn-disabled" in page:
                problems.append(f"{slug}.html: download button is greyed out, but {name} is released")
        elif "apps.apple.com" in page:
            problems.append(f"{slug}.html: has an App Store link; set app_store for {slug} in scripts/check_site.py")

    if privacy is not None:
        for sentence in app["privacy_must_say"]:
            if sentence not in privacy:
                problems.append(f'privacy-{slug}.html: no longer says "{sentence}"')
        now, before = last_updated(privacy), last_updated(committed(f"privacy-{slug}.html"))
        if now is None:
            problems.append(f"privacy-{slug}.html: no readable 'Last updated' date")
        elif before and now < before:
            problems.append(f"privacy-{slug}.html: 'Last updated' went back from {before:%B %-d, %Y} "
                            f"to {now:%B %-d, %Y}: is this an older copy of the page?")

# Every link and picture that points inside the site must exist
for path in sorted(root.glob("*.html")):
    for target in re.findall(r'(?:href|src)="([^"]+)"', path.read_text(encoding="utf-8")):
        if re.match(r"(https?:|mailto:|#|data:)", target):
            continue
        if not (root / target.split("#")[0].split("?")[0]).exists():
            problems.append(f"{path.name}: links to {target}, which doesn't exist")

if problems:
    print("Website check failed:")
    for problem in problems:
        print(f"  - {problem}")
    sys.exit(1)
print(f"Website check passed ({len(APPS)} apps, {len(list(root.glob('*.html')))} pages).")
