#!/usr/bin/env python3
"""Build & sync the unified 8-Book Executive Digital Books PWA Shelf for GitHub Pages.

Reads manifest.json + compiled index.html from all 8 local digital book repos,
injects a crisp native '← Shelf' navigation button into each book's masthead,
and generates the mobile-first Executive Books Shelf (index.html), PWA manifest,
and .nojekyll ready for instant GitHub Pages deployment & iPhone Add-to-Home-Screen.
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


def resolve_book_dir(folder_name: str) -> Path:
    """Prefer in-repo sources/<folder_name>, falling back to ~/<folder_name>."""
    in_repo = SOURCES_DIR / folder_name
    if in_repo.is_dir():
        return in_repo
    return HOME / folder_name


BOOKS = [
    {
        "slug": "nvidia",
        "folder": "nvidia-digital-book",
        "company": "NVIDIA",
        "leader": "Jensen Huang",
        "ticker": "NASDAQ: NVDA",
        "accent": "#3D7A00",
        "accent_dark": "#84CC16",
        "tagline": "Accelerated Computing & AI Factories",
    },
    {
        "slug": "amd",
        "folder": "amd-digital-book",
        "ticker": "NASDAQ: AMD",
        "accent": "#B91C1C",
        "accent_dark": "#F87171",
        "tagline": "Open Ecosystem, Chiplets & Helios AI",
    },
    {
        "slug": "microsoft",
        "folder": "microsoft-digital-book",
        "ticker": "NASDAQ: MSFT",
        "accent": "#0067B8",
        "accent_dark": "#60A5FA",
        "tagline": "Agents & Infra, Azure & Multi-Model Foundry",
    },
    {
        "slug": "aws",
        "folder": "aws-digital-book",
        "ticker": "NASDAQ: AMZN",
        "accent": "#B45309",
        "accent_dark": "#FBBF24",
        "tagline": "Capacity, Inference & Deterministic Trust",
    },
    {
        "slug": "anthropic",
        "folder": "anthropic-digital-book",
        "ticker": "NASDAQ: ANT",
        "accent": "#A84A28",
        "accent_dark": "#FB923C",
        "tagline": "Empirical Scaling, Claude & Safety Stewardship",
    },
    {
        "slug": "spacex",
        "folder": "spacex-digital-book",
        "ticker": "NASDAQ: SPCX",
        "accent": "#1D4ED8",
        "accent_dark": "#60A5FA",
        "tagline": "Super Intelligence, Starlink & Starship",
    },
    {
        "slug": "dell",
        "folder": "dell-digital-book",
        "ticker": "NYSE: DELL",
        "accent": "#0076CE",
        "accent_dark": "#38BDF8",
        "tagline": "Dell AI Factory & Turnkey Rack Velocity",
    },
    {
        "slug": "paloalto",
        "folder": "paloalto-digital-book",
        "ticker": "NASDAQ: PANW",
        "accent": "#C2410C",
        "accent_dark": "#FB923C",
        "tagline": "Platformization, Cortex & Idira Identity",
    },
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

    # Render at high resolution (1024x1024) with full-bleed #1E293B background
    # (iOS automatically masks apple-touch-icon into a squircle, so opaque corners avoid black artifacts)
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
    # Replace SVG data-URI apple-touch-icon (ignored by iOS Safari) with real PNG + shared manifest
    book_html = re.sub(
        r'<link rel="apple-touch-icon" href="data:image/svg\+xml,[^"]*">',
        '<link rel="manifest" href="../manifest.webmanifest">\n'
        '<link rel="apple-touch-icon" sizes="180x180" href="../apple-touch-icon.png">',
        book_html,
        count=1,
    )
    if "class=\"shelf-back\"" in book_html:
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


def extract_headline_metric(repo: Path) -> str:
    """Pull the top verified metric from Tab 2 Proof Points table."""
    tab2 = repo / "tab2_earnings_pitch.md"
    if not tab2.exists():
        return ""
    for line in tab2.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("| **") and "Metric" not in s and "---" not in s:
            cols = [c.strip() for c in s.strip("|").split("|")]
            if len(cols) >= 2:
                label = re.sub(r"\*+|`", "", cols[0]).strip()
                val = re.sub(r"\*+|`", "", cols[1]).strip()
                return f"{label}: {val}"
    return ""


def build_shelf_html(cards: list[dict], updated_label: str) -> str:
    icon_uri = "data:image/svg+xml," + quote(SHELF_ICON_SVG)
    cards_html = []
    for c in cards:
        esc = html.escape
        cards_html.append(
            f'<a class="book-tile" href="./{esc(c["slug"])}/" '
            f'style="--card-accent:{esc(c["accent"])};--card-accent-dark:{esc(c["accent_dark"])}">'
            f'  <div class="tile-spine"></div>'
            f'  <div class="tile-body">'
            f'    <div class="tile-top">'
            f'      <span class="tile-company">{esc(c["company"])}</span>'
            f'      <span class="tile-qtr">{esc(c["quarter"])}</span>'
            f'    </div>'
            f'    <div class="tile-leader">{esc(c["leader"])}</div>'
            f'    <div class="tile-tag">{esc(c["tagline"])}</div>'
            f'    <div class="tile-metric">{esc(c["metric"])}</div>'
            f'    <div class="tile-foot">'
            f'      <span class="tile-ticker">{esc(c["ticker"])}</span>'
            f'      <span class="tile-open">Read Book →</span>'
            f'    </div>'
            f'  </div>'
            f'</a>'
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
<title>Executive Digital Books — 8 CEO Playbooks</title>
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
  --shadow: 0 6px 20px rgba(27, 32, 40, 0.06), 0 1px 2px rgba(27, 32, 40, 0.04);
  --ufont: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --rfont: Charter, "Bitstream Charter", "Iowan Old Style", Georgia, serif;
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
  --shadow: 0 10px 28px rgba(0, 0, 0, 0.42);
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
  width: 36px;
  height: 36px;
  border-radius: 10px;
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
  width: 5px;
  height: 20px;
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
  padding: 16px 14px calc(36px + env(safe-area-inset-bottom));
}}
.tip-banner {{
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 12px 14px;
  margin-bottom: 16px;
  font-size: 12.5px;
  line-height: 1.48;
  color: var(--ink2);
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}}
.tip-banner strong {{ color: var(--ink); }}
.shelf-grid {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}}
@media (min-width: 640px) {{
  .shelf-grid {{ grid-template-columns: repeat(2, 1fr); gap: 14px; }}
}}
.book-tile {{
  display: flex;
  text-decoration: none;
  color: inherit;
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: 16px;
  overflow: hidden;
  box-shadow: var(--shadow);
  transition: transform 0.14s ease, border-color 0.14s ease;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
}}
.book-tile:active {{ transform: scale(0.985); }}
.tile-spine {{
  width: 7px;
  flex-shrink: 0;
  background: var(--card-accent);
}}
html[data-theme="night"] .tile-spine {{ background: var(--card-accent-dark); }}
.tile-body {{
  flex: 1;
  min-width: 0;
  padding: 14px 15px 13px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}}
.tile-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}}
.tile-company {{
  font-size: 11px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--card-accent);
}}
html[data-theme="night"] .tile-company {{ color: var(--card-accent-dark); }}
.tile-qtr {{
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--elev);
  border: 1px solid var(--border);
  color: var(--ink2);
  white-space: nowrap;
}}
.tile-leader {{
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.2;
  color: var(--ink);
}}
.tile-tag {{
  font-family: var(--rfont);
  font-size: 14px;
  color: var(--ink2);
  line-height: 1.38;
}}
.tile-metric {{
  margin-top: 6px;
  padding: 7px 9px;
  border-radius: 9px;
  background: var(--elev);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.35;
}}
.tile-foot {{
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
}}
.tile-ticker {{
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  color: var(--muted);
  font-weight: 600;
}}
.tile-open {{
  font-weight: 800;
  color: var(--card-accent);
}}
html[data-theme="night"] .tile-open {{ color: var(--card-accent-dark); }}
.foot-note {{
  text-align: center;
  margin-top: 20px;
  font-size: 11.5px;
  color: var(--muted);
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
        <div class="brand-sub">8 CEO Playbooks · Updated {html.escape(updated_label)}</div>
      </div>
    </div>
    <button class="mode-btn" id="themeToggle" type="button">Night</button>
  </div>
</header>

<main class="wrap">
  <div class="tip-banner">
    <div><strong>iPhone Tip:</strong> Tap Safari's <strong>Share → Add to Home Screen</strong> once for full-screen app mode, working tabs, swipe navigation, Night mode, and native iOS word <strong>Translate</strong>.</div>
  </div>
  <section class="shelf-grid" aria-label="Executive Digital Books">
    {"".join(cards_html)}
  </section>
  <div class="foot-note">Tab 1 Evergreen Summary + Tab 2 Weekly Auto-Refreshed Earnings Call · 100% Static Mobile Web App</div>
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
}})();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build & sync the 8-Book Executive Digital Books PWA Shelf."
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="Rebuild each book's index.html via build_book.py before syncing.",
    )
    args = parser.parse_args()

    cards: list[dict] = []
    for cfg in BOOKS:
        repo = resolve_book_dir(cfg["folder"])
        mf = json.loads((repo / "manifest.json").read_text(encoding="utf-8"))
        index_path = repo / "index.html"
        if args.build or not index_path.exists():
            subprocess.run([sys.executable, "build_book.py"], cwd=repo, check=True)
        src_html = index_path.read_text(encoding="utf-8")
        hosted_html = inject_shelf_back_link(src_html)

        out_dir = SITE_DIR / cfg["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(hosted_html, encoding="utf-8")

        cards.append(
            {
                "slug": cfg["slug"],
                "company": mf.get("company", cfg.get("company", "")),
                "leader": mf.get("leader", cfg.get("leader", "")),
                "quarter": mf["last_earnings_covered"],
                "ticker": cfg["ticker"],
                "accent": cfg["accent"],
                "accent_dark": cfg["accent_dark"],
                "tagline": cfg["tagline"],
                "metric": extract_headline_metric(repo),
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

    print(f"Synced 8 Executive Digital Books into {SITE_DIR} (index.html + 8 book routes + PNG PWA icons)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
