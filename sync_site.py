#!/usr/bin/env python3
"""Build & sync the Executive Digital Books PWA Shelf for GitHub Pages.

Auto-discovers every *-digital-book folder under sources/ (so you can add as
many companies as you wish without editing this script), builds any missing
book HTML, injects a crisp '← Shelf' navigation button and iOS PNG icons into
each hosted book, and generates a clean Company-Name-Only Bookshelf (index.html),
PWA manifest, PNG icons, and .nojekyll ready for GitHub Pages & iPhone Home Screen.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

HOME = Path.home()
SITE_DIR = Path(__file__).resolve().parent
SOURCES_DIR = SITE_DIR / "sources"

PREFERRED_ORDER = [
    "nvidia",
    "amd",
    "microsoft",
    "aws",
    "anthropic",
    "spacex",
    "dell",
    "paloalto",
]

KNOWN_ACCENTS: dict[str, tuple[str, str]] = {
    "nvidia": ("#3D7A00", "#84CC16"),
    "amd": ("#B91C1C", "#F87171"),
    "microsoft": ("#0067B8", "#60A5FA"),
    "aws": ("#B45309", "#FBBF24"),
    "anthropic": ("#A84A28", "#FB923C"),
    "spacex": ("#1D4ED8", "#60A5FA"),
    "dell": ("#0076CE", "#38BDF8"),
    "paloalto": ("#C2410C", "#FB923C"),
}

FALLBACK_ACCENTS: list[tuple[str, str]] = [
    ("#0F766E", "#2DD4BF"),
    ("#4338CA", "#818CF8"),
    ("#9333EA", "#C084FC"),
    ("#BE123C", "#FB7185"),
    ("#15803D", "#4ADE80"),
    ("#0369A1", "#38BDF8"),
    ("#B45309", "#FBBF24"),
    ("#334155", "#94A3B8"),
]

SHELF_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
    '<rect width="128" height="128" rx="28" fill="#1E293B"/>'
    '<rect x="20" y="22" width="24" height="84" rx="5" fill="#84CC16"/>'
    '<rect x="52" y="22" width="24" height="84" rx="5" fill="#60A5FA"/>'
    '<rect x="84" y="22" width="24" height="84" rx="5" fill="#FB923C"/>'
    '<rect x="26" y="34" width="12" height="4" rx="2" fill="#0D1117" opacity="0.5"/>'
    '<rect x="58" y="34" width="12" height="4" rx="2" fill="#0D1117" opacity="0.5"/>'
    '<rect x="90" y="34" width="12" height="4" rx="2" fill="#0D1117" opacity="0.5"/>'
    "</svg>"
)

BACK_BUTTON_CSS = """
.shelf-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 10px;
  border-radius: 10px;
  border: 1px solid var(--bstrong);
  background: var(--elev);
  color: var(--ink);
  font-size: 13px;
  font-weight: 700;
  text-decoration: none;
  flex-shrink: 0;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
}
.shelf-back:active { opacity: 0.72; }
.mast-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}
"""


def discover_book_dirs() -> list[tuple[str, Path]]:
    """Auto-discover all *-digital-book directories under sources/ (or fallback to ~/)."""
    found: dict[str, Path] = {}
    search_roots = [SOURCES_DIR] if SOURCES_DIR.is_dir() else [HOME]
    for root in search_roots:
        for mf_path in sorted(root.glob("*-digital-book/manifest.json")):
            book_dir = mf_path.parent
            slug = book_dir.name[: -len("-digital-book")]
            if slug:
                found[slug] = book_dir

    order_index = {slug: idx for idx, slug in enumerate(PREFERRED_ORDER)}
    ordered_slugs = sorted(
        found.keys(),
        key=lambda s: (order_index.get(s, 10_000), s.lower()),
    )
    return [(slug, found[slug]) for slug in ordered_slugs]


def pick_accents(slug: str, mf: dict) -> tuple[str, str]:
    """Return (light_accent, dark_accent) from manifest, known map, or deterministic palette."""
    if mf.get("accent") and mf.get("accent_dark"):
        return str(mf["accent"]), str(mf["accent_dark"])
    if slug in KNOWN_ACCENTS:
        return KNOWN_ACCENTS[slug]
    idx = sum(ord(ch) for ch in slug) % len(FALLBACK_ACCENTS)
    return FALLBACK_ACCENTS[idx]


def ensure_png_icons() -> None:
    """Generate crisp iOS/PWA PNG icons (180, 192, 512) matching SHELF_ICON_SVG."""
    targets = [
        (SITE_DIR / "apple-touch-icon.png", 180),
        (SITE_DIR / "icon-192.png", 192),
        (SITE_DIR / "icon-512.png", 512),
    ]
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return

    base = 1024
    s = base / 128.0
    img = Image.new("RGB", (base, base), "#1E293B")
    draw = ImageDraw.Draw(img, "RGBA")

    spines = [
        (20, "#84CC16"),
        (52, "#60A5FA"),
        (84, "#FB923C"),
    ]
    for x, color in spines:
        draw.rounded_rectangle(
            [x * s, 22 * s, (x + 24) * s, 106 * s],
            radius=5 * s,
            fill=color,
        )
        draw.rounded_rectangle(
            [(x + 6) * s, 34 * s, (x + 18) * s, 38 * s],
            radius=2 * s,
            fill=(13, 17, 23, 128),
        )

    for path, size in targets:
        resized = img.resize((size, size), Image.Resampling.LANCZOS)
        resized.save(path, format="PNG", optimize=True)


def inject_shelf_back_link(book_html: str) -> str:
    """Inject a crisp '← Shelf' link and iOS PNG apple-touch-icon + manifest into each hosted book."""
    book_html = re.sub(
        r'<link rel="apple-touch-icon" href="data:image/svg\+xml,[^"]*">',
        '<link rel="manifest" href="../manifest.webmanifest">\n'
        '<link rel="apple-touch-icon" sizes="180x180" href="../apple-touch-icon.png">',
        book_html,
        count=1,
    )
    if 'class="shelf-back"' in book_html:
        return book_html
    book_html = book_html.replace("</style>", BACK_BUTTON_CSS + "\n</style>", 1)
    target = '<label class="aa-btn" for="aa-open" aria-label="Reader settings">Aa</label>'
    replacement = (
        '<div class="mast-actions">'
        '<a class="shelf-back" href="../" aria-label="Back to Executive Shelf">← Shelf</a>'
        '<label class="aa-btn" for="aa-open" aria-label="Reader settings">Aa</label>'
        "</div>"
    )
    if target in book_html:
        book_html = book_html.replace(target, replacement, 1)
    return book_html


def build_shelf_html(cards: list[dict], updated_label: str) -> str:
    icon_uri = "data:image/svg+xml," + quote(SHELF_ICON_SVG)
    count = len(cards)
    book_word = "Book" if count == 1 else "Books"
    show_search = count > 10

    cards_html = []
    for c in cards:
        esc = html.escape
        cards_html.append(
            f'<a class="company-tile" href="./{esc(c["slug"])}/" '
            f'data-name="{esc(c["company"].lower())}" '
            f'style="--card-accent:{esc(c["accent"])};--card-accent-dark:{esc(c["accent_dark"])}">'
            f'  <span class="tile-spine" aria-hidden="true"></span>'
            f'  <span class="tile-name">{esc(c["company"])}</span>'
            f'  <span class="tile-arrow" aria-hidden="true">›</span>'
            f'</a>'
        )

    search_block = (
        '<div class="search-wrap">'
        '<input id="shelfSearch" class="search-input" type="search" '
        'placeholder="Filter companies…" autocomplete="off" aria-label="Filter companies">'
        "</div>"
        if show_search
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="Exec Books">
<meta name="theme-color" content="#EDE9DF" id="meta-theme">
<link rel="manifest" href="./manifest.webmanifest">
<link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon.png">
<link rel="icon" type="image/png" sizes="192x192" href="./icon-192.png">
<link rel="icon" type="image/svg+xml" href="{icon_uri}">
<title>Executive Digital Books</title>
<style>
*, *::before, *::after {{ box-sizing: border-box; }}
:root {{
  --desk: #EDE9DF;
  --paper: #FBF9F4;
  --elev: #F4EFE4;
  --chrome: rgba(251, 249, 244, 0.94);
  --ink: #1B2028;
  --ink2: #4B5563;
  --muted: #6B7280;
  --border: #E2DACB;
  --bstrong: #CFC5B2;
  --shadow: 0 4px 14px rgba(27, 32, 40, 0.05), 0 1px 2px rgba(27, 32, 40, 0.04);
  --ufont: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}}
html[data-theme="night"] {{
  --desk: #0D1117;
  --paper: #161B22;
  --elev: #1D242E;
  --chrome: rgba(22, 27, 34, 0.94);
  --ink: #E6EDF3;
  --ink2: #C9D1D9;
  --muted: #8B949E;
  --border: #30363D;
  --bstrong: #484F58;
  --shadow: 0 8px 22px rgba(0, 0, 0, 0.38);
}}
html, body {{
  margin: 0;
  padding: 0;
  background: var(--desk);
  color: var(--ink);
  font-family: var(--ufont);
  -webkit-font-smoothing: antialiased;
  min-height: 100vh;
}}
.topbar {{
  position: sticky;
  top: 0;
  z-index: 30;
  background: var(--chrome);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
  padding: max(12px, env(safe-area-inset-top)) 16px 12px;
}}
.top-inner {{
  max-width: 920px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}}
.brand {{
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}}
.brand-mark {{
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: #1E293B;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  padding: 7px;
  flex-shrink: 0;
}}
.brand-mark i {{
  display: block;
  width: 4.5px;
  height: 19px;
  border-radius: 2px;
}}
.brand-title {{
  font-size: 16.5px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
}}
.brand-sub {{
  font-size: 11.5px;
  color: var(--muted);
  margin-top: 1px;
}}
.mode-btn {{
  appearance: none;
  border: 1px solid var(--bstrong);
  background: var(--paper);
  color: var(--ink);
  border-radius: 10px;
  padding: 7px 11px;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  flex-shrink: 0;
  touch-action: manipulation;
}}
.wrap {{
  max-width: 920px;
  margin: 0 auto;
  padding: 18px 14px calc(36px + env(safe-area-inset-bottom));
}}
.search-wrap {{
  margin-bottom: 14px;
}}
.search-input {{
  width: 100%;
  appearance: none;
  background: var(--paper);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 11px 14px;
  font-size: 15px;
  font-family: var(--ufont);
  outline: none;
}}
.search-input:focus {{
  border-color: var(--bstrong);
}}
.shelf-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 11px;
}}
@media (min-width: 640px) {{
  .shelf-grid {{
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 13px;
  }}
}}
.company-tile {{
  display: flex;
  align-items: center;
  min-height: 64px;
  text-decoration: none;
  color: var(--ink);
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: var(--shadow);
  transition: transform 0.14s ease, border-color 0.14s ease;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
}}
.company-tile:active {{
  transform: scale(0.98);
}}
.company-tile[hidden] {{
  display: none;
}}
.tile-spine {{
  width: 6px;
  align-self: stretch;
  flex-shrink: 0;
  background: var(--card-accent);
}}
html[data-theme="night"] .tile-spine {{
  background: var(--card-accent-dark);
}}
.tile-name {{
  flex: 1;
  min-width: 0;
  padding: 14px 8px 14px 13px;
  font-size: 15.5px;
  font-weight: 700;
  letter-spacing: -0.015em;
  line-height: 1.25;
  overflow-wrap: break-word;
}}
.tile-arrow {{
  padding-right: 12px;
  font-size: 19px;
  font-weight: 600;
  color: var(--muted);
  flex-shrink: 0;
}}
</style>
</head>
<body>
<header class="topbar">
  <div class="top-inner">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <i style="background:#84CC16"></i>
        <i style="background:#60A5FA"></i>
        <i style="background:#FB923C"></i>
      </div>
      <div>
        <div class="brand-title">Executive Digital Books</div>
        <div class="brand-sub">{count} {book_word} · Updated {html.escape(updated_label)}</div>
      </div>
    </div>
    <button class="mode-btn" id="themeToggle" type="button">Night</button>
  </div>
</header>

<main class="wrap">
  {search_block}
  <section class="shelf-grid" id="shelfGrid" aria-label="Companies">
    {"".join(cards_html)}
  </section>
</main>

<script>
(function(){{
  var KEY = "exec_shelf_theme";
  var btn = document.getElementById("themeToggle");
  var meta = document.getElementById("meta-theme");
  function apply(mode){{
    if(mode === "night"){{
      document.documentElement.setAttribute("data-theme", "night");
      btn.textContent = "Paper";
      meta.setAttribute("content", "#0D1117");
    }} else {{
      document.documentElement.removeAttribute("data-theme");
      btn.textContent = "Night";
      meta.setAttribute("content", "#EDE9DF");
    }}
  }}
  var cur = "paper";
  try {{ cur = localStorage.getItem(KEY) || "paper"; }} catch(e) {{}}
  apply(cur);
  btn.addEventListener("click", function(){{
    cur = cur === "night" ? "paper" : "night";
    try {{ localStorage.setItem(KEY, cur); }} catch(e) {{}}
    apply(cur);
  }});
  var search = document.getElementById("shelfSearch");
  if(search){{
    var tiles = Array.prototype.slice.call(document.querySelectorAll(".company-tile"));
    search.addEventListener("input", function(){{
      var q = search.value.trim().toLowerCase();
      tiles.forEach(function(el){{
        el.hidden = q !== "" && el.getAttribute("data-name").indexOf(q) === -1;
      }});
    }});
  }}
}})();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build & sync the Executive Digital Books PWA Shelf."
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="Rebuild each book's index.html via build_book.py before syncing.",
    )
    args = parser.parse_args()

    book_dirs = discover_book_dirs()
    cards: list[dict] = []
    for slug, repo in book_dirs:
        mf = json.loads((repo / "manifest.json").read_text(encoding="utf-8"))
        index_path = repo / "index.html"
        if args.build or not index_path.exists():
            subprocess.run([sys.executable, "build_book.py"], cwd=repo, check=True)
        src_html = index_path.read_text(encoding="utf-8")
        hosted_html = inject_shelf_back_link(src_html)

        out_dir = SITE_DIR / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(hosted_html, encoding="utf-8")

        accent, accent_dark = pick_accents(slug, mf)
        company = mf.get("company") or slug.replace("-", " ").title()
        cards.append(
            {
                "slug": slug,
                "company": company,
                "accent": accent,
                "accent_dark": accent_dark,
            }
        )

    ensure_png_icons()

    updated_label = datetime.now(timezone.utc).strftime("%b %-d, %Y")
    (SITE_DIR / "index.html").write_text(
        build_shelf_html(cards, updated_label), encoding="utf-8"
    )

    webmanifest = {
        "id": "/executive-digital-books/",
        "name": "Executive Digital Books",
        "short_name": "Exec Books",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#EDE9DF",
        "theme_color": "#EDE9DF",
        "icons": [
            {
                "src": "./icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any maskable",
            },
            {
                "src": "./icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable",
            },
        ],
    }
    (SITE_DIR / "manifest.webmanifest").write_text(
        json.dumps(webmanifest, indent=2) + "\n", encoding="utf-8"
    )
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")

    print(
        f"Synced {len(cards)} Executive Digital Books into {SITE_DIR} "
        f"(company-name shelf + {len(cards)} book routes + PNG PWA icons)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
