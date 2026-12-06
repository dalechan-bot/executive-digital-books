#!/usr/bin/env python3
"""Zero-dependency Python 3 compiler for the 2-Tab Executive Digital Book.

Compiles manifest.json + tab1_playbook.md + tab2_earnings_pitch.md into a
single self-contained, 100% Pure HTML + CSS interactive Digital Book
(index.html + <Leader>_Executive_Digital_Book.html) engineered specifically
for Google Drive Mobile's JavaScript-disabled HTML preview WebView!

Core Architecture (ZERO JavaScript Required):
  - Hidden <input type="radio"> and <input type="checkbox"> state elements sit
    at the very top of <body>:
      * 7 page radios (p-0-0 .. p-0-3 for Tab 1 Summary; p-1-0 .. p-1-2 for Tab 2)
      * 3 theme radios (theme-paper, theme-crisp, theme-night)
      * 2 font radios (font-serif, font-sans)
      * 4 size radios (size-s, size-m, size-l, size-xl)
      * 1 checkbox (aa-open) for the mobile Aa Reader Settings drawer
  - Every interactive control (Tab switcher, Chapter Pills, Prev/Next buttons,
    Aa button, Theme/Font/Size toggles) is a native <label for="...">.
  - Pure CSS sibling selectors (:checked ~) show ONLY the active page sheet,
    swap tab accent colors, update the active chapter pill strip, show exact
    per-page Prev/Next buttons + counters, and swap CSS variables (--desk,
    --paper, --ink, --rsize, --rfont).
  - Progressive enhancement <script> adds smooth scroll-to-top on page turn,
    touch swipe left/right, keyboard ArrowLeft/ArrowRight, and localStorage
    persistence when opened in browsers where JS is enabled (Chrome, Safari,
    Drive Web desktop, Antigravity) — while remaining 100% functional with JS
    completely disabled in Google Drive Mobile!
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = ROOT_DIR / "manifest.json"

ACCENTS = {
    "slate": {
        "light": "#1E293B",
        "light_soft": "rgba(30, 41, 59, 0.09)",
        "light_border": "rgba(30, 41, 59, 0.25)",
        "light_contrast": "#FFFFFF",
        "night": "#94A3B8",
        "night_soft": "rgba(148, 163, 184, 0.14)",
        "night_border": "rgba(148, 163, 184, 0.34)",
        "night_contrast": "#0D1117",
    },
    "green": {
        "light": "#3D7A00",
        "light_soft": "rgba(61, 122, 0, 0.10)",
        "light_border": "rgba(61, 122, 0, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#84CC16",
        "night_soft": "rgba(132, 204, 22, 0.14)",
        "night_border": "rgba(132, 204, 22, 0.36)",
        "night_contrast": "#0D1117",
    },
    "crimson": {
        "light": "#B91C1C",
        "light_soft": "rgba(185, 28, 28, 0.09)",
        "light_border": "rgba(185, 28, 28, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#F87171",
        "night_soft": "rgba(248, 113, 113, 0.14)",
        "night_border": "rgba(248, 113, 113, 0.36)",
        "night_contrast": "#0D1117",
    },
    "sapphire": {
        "light": "#0067B8",
        "light_soft": "rgba(0, 103, 184, 0.09)",
        "light_border": "rgba(0, 103, 184, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#60A5FA",
        "night_soft": "rgba(96, 165, 250, 0.14)",
        "night_border": "rgba(96, 165, 250, 0.36)",
        "night_contrast": "#0D1117",
    },
    "amber": {
        "light": "#B45309",
        "light_soft": "rgba(180, 83, 9, 0.09)",
        "light_border": "rgba(180, 83, 9, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#FBBF24",
        "night_soft": "rgba(251, 191, 36, 0.14)",
        "night_border": "rgba(251, 191, 36, 0.36)",
        "night_contrast": "#0D1117",
    },
    "terracotta": {
        "light": "#A84A28",
        "light_soft": "rgba(168, 74, 40, 0.09)",
        "light_border": "rgba(168, 74, 40, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#FB923C",
        "night_soft": "rgba(251, 146, 60, 0.14)",
        "night_border": "rgba(251, 146, 60, 0.36)",
        "night_contrast": "#0D1117",
    },
    "cobalt": {
        "light": "#1D4ED8",
        "light_soft": "rgba(29, 78, 216, 0.09)",
        "light_border": "rgba(29, 78, 216, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#60A5FA",
        "night_soft": "rgba(96, 165, 250, 0.14)",
        "night_border": "rgba(96, 165, 250, 0.36)",
        "night_contrast": "#0D1117",
    },
    "azure": {
        "light": "#0076CE",
        "light_soft": "rgba(0, 118, 206, 0.09)",
        "light_border": "rgba(0, 118, 206, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#38BDF8",
        "night_soft": "rgba(56, 189, 248, 0.14)",
        "night_border": "rgba(56, 189, 248, 0.36)",
        "night_contrast": "#0D1117",
    },
    "cyber": {
        "light": "#C2410C",
        "light_soft": "rgba(194, 65, 12, 0.09)",
        "light_border": "rgba(194, 65, 12, 0.28)",
        "light_contrast": "#FFFFFF",
        "night": "#FB923C",
        "night_soft": "rgba(251, 146, 60, 0.14)",
        "night_border": "rgba(251, 146, 60, 0.36)",
        "night_contrast": "#0D1117",
    },
}


def escape_text(text: str) -> str:
    return html.escape(text, quote=True)


def render_inline(text: str) -> str:
    """Render inline markdown: bold, italic, code — safely escaped."""
    code_tokens: list[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        code_tokens.append(f"<code>{escape_text(match.group(1))}</code>")
        return f"\x00CODE{len(code_tokens) - 1}\x00"

    working = re.sub(r"`([^`]+)`", _stash_code, text)
    working = escape_text(working)
    working = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", working)
    working = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", working)

    for idx, token in enumerate(code_tokens):
        working = working.replace(f"\x00CODE{idx}\x00", token)
    return working


def is_table_separator(line: str) -> bool:
    stripped = line.strip()
    if "|" not in stripped:
        return False
    cells = [c.strip() for c in stripped.strip("|").split("|")]
    return bool(cells) and all(bool(re.fullmatch(r":?-{3,}:?", c)) for c in cells)


def split_table_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def markdown_to_html(md_body: str) -> str:
    """Convert a single book page's markdown body into semantic HTML with mobile card data-labels."""
    lines = md_body.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        stripped = lines[i].strip()
        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("### "):
            out.append(f"<h3>{render_inline(stripped[4:].strip())}</h3>")
            i += 1
            continue
        if stripped.startswith("#### "):
            out.append(f"<h4>{render_inline(stripped[5:].strip())}</h4>")
            i += 1
            continue

        if stripped.startswith("> "):
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            joined = " ".join(quote_lines)
            if joined.startswith("**Quarter:**") or joined.startswith("**Keynote:**"):
                out.append(f'<div class="meta-strip">{render_inline(joined)}</div>')
            else:
                out.append(f"<blockquote><p>{render_inline(joined)}</p></blockquote>")
            continue

        if "|" in stripped and i + 1 < n and is_table_separator(lines[i + 1]):
            headers = split_table_row(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_table_row(lines[i]))
                i += 1

            parts = ['<div class="table-wrap"><table class="book-table"><thead><tr>']
            for h in headers:
                parts.append(f"<th>{render_inline(h)}</th>")
            parts.append("</tr></thead><tbody>")
            for row in rows:
                parts.append("<tr>")
                for col_idx, header_text in enumerate(headers):
                    cell_text = row[col_idx] if col_idx < len(row) else ""
                    clean_label = escape_text(re.sub(r"\*+|`", "", header_text).strip())
                    parts.append(
                        f'<td data-label="{clean_label}">{render_inline(cell_text)}</td>'
                    )
                parts.append("</tr>")
            parts.append("</tbody></table></div>")
            out.append("".join(parts))
            continue

        if re.match(r"^[-*]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                item_text = re.sub(r"^[-*]\s+", "", lines[i].strip())
                items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                item_text = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{render_inline(item_text)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        para_lines: list[str] = []
        while i < n:
            cur = lines[i].strip()
            if (
                not cur
                or cur == "---"
                or cur.startswith("#")
                or cur.startswith(">")
                or re.match(r"^[-*]\s+", cur)
                or re.match(r"^\d+\.\s+", cur)
                or ("|" in cur and i + 1 < n and is_table_separator(lines[i + 1]))
            ):
                break
            para_lines.append(cur)
            i += 1
        if para_lines:
            out.append(f"<p>{render_inline(' '.join(para_lines))}</p>")

    return "\n".join(out)


def parse_tab_pages(md_path: Path, pill_labels: list[str], is_pitch_tab: bool) -> list[dict[str, str]]:
    """Split a tab markdown file on `## ` headings into standalone book pages."""
    raw = md_path.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^##\s+", raw)
    pages: list[dict[str, str]] = []

    for section in sections:
        section = section.strip()
        if not section:
            continue
        lines = section.splitlines()
        title = lines[0].strip()
        body_md = "\n".join(lines[1:]).strip()
        idx = len(pages)
        pill = pill_labels[idx] if idx < len(pill_labels) else re.sub(r"^\d+\.\s*", "", title)
        body_html = markdown_to_html(body_md)

        delivery_badge = ""
        if is_pitch_tab and "spoken pitch" in title.lower():
            plain_words = re.findall(r"\b[\w'-]+\b", body_md)
            word_count = len(plain_words)
            minutes = round(word_count / 150.0, 1)
            delivery_badge = (
                f'<div class="delivery-pill">'
                f'<span class="delivery-dot" aria-hidden="true"></span>'
                f"Spoken Script · ~{minutes} min ({word_count} words)"
                f"</div>"
            )

        pages.append(
            {
                "title": title,
                "pill": pill,
                "html": delivery_badge + body_html,
            }
        )
    return pages


def build_svg_icon_data_uri(accent_hex: str) -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
        '<rect width="128" height="128" rx="28" fill="#1E293B"/>'
        '<rect x="22" y="20" width="84" height="88" rx="10" fill="#FBF9F4"/>'
        f'<rect x="22" y="20" width="16" height="88" rx="4" fill="{accent_hex}"/>'
        '<rect x="48" y="38" width="46" height="8" rx="4" fill="#1E293B"/>'
        '<rect x="48" y="56" width="38" height="6" rx="3" fill="#64748B"/>'
        '<rect x="48" y="70" width="42" height="6" rx="3" fill="#64748B"/>'
        '<circle cx="88" cy="92" r="7" fill="#1E293B"/>'
        "</svg>"
    )
    return "data:image/svg+xml," + quote(svg)


def render_zero_js_html(manifest: dict, compiled_tabs: list[dict]) -> str:
    esc = escape_text
    raw_title = manifest.get("book_title", "Executive Playbook")
    display_title = raw_title.replace("Executive Playbook", "Digital Book")
    updated_display = esc(manifest.get("last_updated_display", ""))
    earnings_cov = esc(manifest.get("last_earnings_covered", ""))
    store_key = re.sub(r"[^a-z0-9]+", "_", display_title.lower()).strip("_") + "_css_v1"

    tab2_accent_name = compiled_tabs[1]["accent_name"] if len(compiled_tabs) > 1 else "green"
    tab2_hex = ACCENTS.get(tab2_accent_name, ACCENTS["green"])["light"]
    icon_uri = build_svg_icon_data_uri(tab2_hex)

    # 1. Hidden state inputs at very top of <body> (theme/font/size/aa BEFORE page radios
    #    so CSS sibling selectors like `#theme-night:checked ~ #p-1-0:checked ~ .book-app` match!)
    state_inputs: list[str] = [
        '<input class="state-input" type="radio" name="book_theme" id="theme-paper" checked>',
        '<input class="state-input" type="radio" name="book_theme" id="theme-crisp">',
        '<input class="state-input" type="radio" name="book_theme" id="theme-night">',
        '<input class="state-input" type="radio" name="book_font" id="font-serif" checked>',
        '<input class="state-input" type="radio" name="book_font" id="font-sans">',
        '<input class="state-input" type="radio" name="book_size" id="size-s">',
        '<input class="state-input" type="radio" name="book_size" id="size-m" checked>',
        '<input class="state-input" type="radio" name="book_size" id="size-l">',
        '<input class="state-input" type="radio" name="book_size" id="size-xl">',
        '<input class="state-input" type="checkbox" id="aa-open">',
    ]
    flat_ids: list[str] = []
    for t_idx, tab in enumerate(compiled_tabs):
        for p_idx in range(len(tab["pages"])):
            rid = f"p-{t_idx}-{p_idx}"
            flat_ids.append(rid)
            chk = " checked" if (t_idx == 0 and p_idx == 0) else ""
            state_inputs.append(
                f'<input class="state-input" type="radio" name="book_page" id="{rid}"{chk}>'
            )

    # 2. Dynamic CSS state-machine rules (:checked ~ .book-app ...)
    state_css: list[str] = []

    for t_idx, tab in enumerate(compiled_tabs):
        acc = ACCENTS.get(tab["accent_name"], ACCENTS["slate"])
        tab_radios = [f"#p-{t_idx}-{p_idx}:checked" for p_idx in range(len(tab["pages"]))]

        # Active tab accent variables (Light + Night override!)
        light_sel = ",\n".join(f"{r} ~ .book-app" for r in tab_radios)
        night_sel = ",\n".join(f"#theme-night:checked ~ {r} ~ .book-app" for r in tab_radios)
        state_css.append(
            f"{light_sel} {{"
            f" --accent: {acc['light']};"
            f" --asoft: {acc['light_soft']};"
            f" --aborder: {acc['light_border']};"
            f" --acontrast: {acc['light_contrast']};"
            f" }}"
        )
        state_css.append(
            f"{night_sel} {{"
            f" --accent: {acc['night']};"
            f" --asoft: {acc['night_soft']};"
            f" --aborder: {acc['night_border']};"
            f" --acontrast: {acc['night_contrast']};"
            f" }}"
        )

        # Highlight active top tab label + show ONLY active tab's chapter pills strip
        tab_btn_sel = ",\n".join(f"{r} ~ .book-app .tab-lbl-{t_idx}" for r in tab_radios)
        tab_num_sel = ",\n".join(f"{r} ~ .book-app .tab-lbl-{t_idx} .tab-num" for r in tab_radios)
        pill_strip_sel = ",\n".join(f"{r} ~ .book-app .pills-tab-{t_idx}" for r in tab_radios)

        state_css.append(
            f"{tab_btn_sel} {{"
            f" background: var(--paper); color: var(--ink);"
            f" border: 1.5px solid var(--accent);"
            f" box-shadow: 0 2px 6px rgba(0,0,0,0.06);"
            f" }}"
        )
        state_css.append(
            f"{tab_num_sel} {{ background: var(--accent); color: var(--acontrast); }}"
        )
        state_css.append(f"{pill_strip_sel} {{ display: flex; }}")

        # Per-page visibility: active sheet, active pill, active bottom bar
        for p_idx in range(len(tab["pages"])):
            rid = f"#p-{t_idx}-{p_idx}"
            state_css.append(
                f"{rid}:checked ~ .book-app #sheet-{t_idx}-{p_idx} {{ display: block; }}"
            )
            state_css.append(
                f"{rid}:checked ~ .book-app #foot-{t_idx}-{p_idx} {{ display: grid; }}"
            )
            state_css.append(
                f"{rid}:checked ~ .book-app .pill-{t_idx}-{p_idx} {{"
                f" background: var(--accent); color: var(--acontrast);"
                f" border-color: var(--accent); font-weight: 700;"
                f" }}"
            )

    # 3. Top 2-Tab Labels
    tab_labels_html: list[str] = []
    for t_idx, tab in enumerate(compiled_tabs):
        lbl = "Summary" if tab["evergreen"] else f"Earnings · {earnings_cov}"
        tab_labels_html.append(
            f'<label class="tab-btn tab-lbl-{t_idx}" for="p-{t_idx}-0">'
            f'<span class="tab-num">{esc(tab["number"])}</span>'
            f'<span>{esc(lbl)}</span>'
            f"</label>"
        )

    # 4. Per-Tab Horizontal Scrollable Chapter Pills
    pills_strips_html: list[str] = []
    for t_idx, tab in enumerate(compiled_tabs):
        pills: list[str] = []
        for p_idx, page in enumerate(tab["pages"]):
            pills.append(
                f'<label class="pill-btn pill-{t_idx}-{p_idx}" for="p-{t_idx}-{p_idx}">'
                f'{esc(page["pill"])}'
                f"</label>"
            )
        pills_strips_html.append(
            f'<nav class="pills-bar pills-tab-{t_idx}" aria-label="{esc(tab["short_label"])} chapters">'
            f'{"".join(pills)}'
            f"</nav>"
        )

    # 5. Standalone Page Sheets & Exact Per-Page Bottom Nav Bars
    sheets_html: list[str] = []
    footers_html: list[str] = []

    for t_idx, tab in enumerate(compiled_tabs):
        total_in_tab = len(tab["pages"])
        kicker = "1 · SUMMARY" if tab["evergreen"] else f"2 · EARNINGS CALL · {earnings_cov}"
        other_t = 1 - t_idx if len(compiled_tabs) == 2 else t_idx

        for p_idx, page in enumerate(tab["pages"]):
            sheets_html.append(
                f'<article class="book-card" id="sheet-{t_idx}-{p_idx}">'
                f'  <div class="ch-meta">'
                f'    <span class="ch-kicker">{esc(kicker)}</span>'
                f'    <span class="ch-counter">{p_idx + 1} / {total_in_tab}</span>'
                f"  </div>"
                f'  <h1 class="ch-title">{esc(page["title"])}</h1>'
                f'  <div class="prose">{page["html"]}</div>'
                f"</article>"
            )

            # Bottom Prev / Next <label> controls
            if p_idx > 0:
                prev_el = f'<label class="nav-btn" for="p-{t_idx}-{p_idx - 1}">← Prev</label>'
            elif t_idx > 0:
                prev_last = len(compiled_tabs[t_idx - 1]["pages"]) - 1
                prev_el = f'<label class="nav-btn" for="p-{t_idx - 1}-{prev_last}">← Summary</label>'
            else:
                prev_el = '<span class="nav-btn is-disabled">← Prev</span>'

            if p_idx < total_in_tab - 1:
                next_el = f'<label class="nav-btn is-next" for="p-{t_idx}-{p_idx + 1}">Next →</label>'
            else:
                nxt_txt = "Earnings →" if other_t == 1 else "Summary →"
                next_el = f'<label class="nav-btn is-next" for="p-{other_t}-0">{esc(nxt_txt)}</label>'

            # Tappable page dots inside active tab
            dots = "".join(
                f'<label class="dot{" is-cur" if d == p_idx else ""}" for="p-{t_idx}-{d}" aria-label="Page {d + 1}"></label>'
                for d in range(total_in_tab)
            )

            footers_html.append(
                f'<div class="bottom-inner" id="foot-{t_idx}-{p_idx}">'
                f"  {prev_el}"
                f'  <div class="nav-center">'
                f'    <div class="nav-count">{p_idx + 1} / {total_in_tab}</div>'
                f'    <div class="nav-dots">{dots}</div>'
                f"  </div>"
                f"  {next_el}"
                f"</div>"
            )

    flat_ids_json = json.dumps(flat_ids)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="{esc(display_title)}">
<meta name="theme-color" content="#EDE9DF" id="meta-theme">
<link rel="icon" type="image/svg+xml" href="{icon_uri}">
<link rel="apple-touch-icon" href="{icon_uri}">
<title>{esc(display_title)} — Summary &amp; {earnings_cov}</title>
<style>
*, *::before, *::after {{ box-sizing: border-box; }}

html, body {{
  margin: 0;
  padding: 0;
  max-width: 100%;
  overflow-x: hidden;
  background: #EDE9DF;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}}

/* Visually hidden state inputs — iOS WKWebView safe (never display:none, never horizontal scroll) */
.state-input {{
  position: fixed;
  top: 0;
  left: 0;
  width: 1px;
  height: 1px;
  margin: 0;
  padding: 0;
  opacity: 0;
  clip: rect(0 0 0 0);
  clip-path: inset(50%);
  overflow: hidden;
  border: 0;
}}

/* Base Theme Variables (Paper Default) */
.book-app {{
  --desk: #EDE9DF;
  --paper: #FBF9F4;
  --elev: #F4EFE4;
  --chrome: rgba(251, 249, 244, 0.96);
  --ink: #1B2028;
  --ink2: #4B5563;
  --muted: #6B7280;
  --border: #E2DACB;
  --bstrong: #CFC5B2;
  --shadow: 0 8px 26px rgba(27, 32, 40, 0.07), 0 1px 2px rgba(27, 32, 40, 0.05);
  --code: rgba(30, 41, 59, 0.07);
  --rfont: Charter, "Bitstream Charter", "Iowan Old Style", Georgia, Cambria, serif;
  --ufont: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --rsize: 17.5px;
  --accent: #1E293B;
  --asoft: rgba(30, 41, 59, 0.09);
  --aborder: rgba(30, 41, 59, 0.25);
  --acontrast: #FFFFFF;

  min-height: 100vh;
  background: var(--desk);
  color: var(--ink);
  font-family: var(--ufont);
  transition: background-color 0.2s ease, color 0.2s ease;
}}

/* Pure-CSS Theme State Overrides */
#theme-crisp:checked ~ .book-app {{
  --desk: #F1F3F4;
  --paper: #FFFFFF;
  --elev: #F8F9FA;
  --chrome: rgba(255, 255, 255, 0.96);
  --ink: #111827;
  --ink2: #374151;
  --muted: #6B7280;
  --border: #E5E7EB;
  --bstrong: #D1D5DB;
  --code: #F3F4F6;
}}

#theme-night:checked ~ .book-app {{
  --desk: #0D1117;
  --paper: #161B22;
  --elev: #1D242E;
  --chrome: rgba(22, 27, 34, 0.96);
  --ink: #E6EDF3;
  --ink2: #C9D1D9;
  --muted: #8B949E;
  --border: #30363D;
  --bstrong: #484F58;
  --shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
  --code: rgba(230, 237, 243, 0.09);
}}

/* Pure-CSS Font & Size State Overrides */
#font-sans:checked ~ .book-app {{
  --rfont: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}}
#size-s:checked ~ .book-app {{ --rsize: 15.5px; }}
#size-m:checked ~ .book-app {{ --rsize: 17.5px; }}
#size-l:checked ~ .book-app {{ --rsize: 19.5px; }}
#size-xl:checked ~ .book-app {{ --rsize: 21.5px; }}

/* Highlight active Aa setting pills via pure CSS */
#theme-paper:checked ~ .book-app .lbl-theme-paper,
#theme-crisp:checked ~ .book-app .lbl-theme-crisp,
#theme-night:checked ~ .book-app .lbl-theme-night,
#font-serif:checked ~ .book-app .lbl-font-serif,
#font-sans:checked ~ .book-app .lbl-font-sans,
#size-s:checked ~ .book-app .lbl-size-s,
#size-m:checked ~ .book-app .lbl-size-m,
#size-l:checked ~ .book-app .lbl-size-l,
#size-xl:checked ~ .book-app .lbl-size-xl {{
  background: var(--accent);
  color: var(--acontrast);
  border-color: var(--accent);
}}

/* Mobile Aa Drawer Toggle via Pure CSS Checkbox */
#aa-open:checked ~ .book-app .settings-drawer {{ display: block; }}
#aa-open:checked ~ .book-app .aa-backdrop {{ display: block; }}
#aa-open:checked ~ .book-app .aa-btn {{
  background: var(--accent);
  color: var(--acontrast);
  border-color: var(--accent);
}}

label {{
  cursor: pointer;
  touch-action: manipulation;
  user-select: none;
  -webkit-user-select: none;
  -webkit-tap-highlight-color: transparent;
}}
label > * {{
  pointer-events: none;
}}

/* Sticky Masthead */
.masthead {{
  position: sticky;
  top: 0;
  z-index: 40;
  background: var(--chrome);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
}}

.mast-inner {{
  max-width: 860px;
  margin: 0 auto;
  padding: 10px 14px 10px;
}}

.mast-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}}

.brand {{
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}}

.brand-icon {{
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--accent);
  color: var(--acontrast);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background 0.2s;
}}

.brand-text {{ min-width: 0; }}

.brand-title {{
  font-size: 15.5px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}

.brand-sub {{
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}

.aa-btn {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 6px 12px;
  border-radius: 10px;
  border: 1px solid var(--bstrong);
  background: var(--paper);
  color: var(--ink);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: -0.02em;
  flex-shrink: 0;
}}

/* 2-Tab Segmented Bar with Numbered Badges */
.tab-bar {{
  display: grid;
  grid-template-columns: 1fr 1.15fr;
  gap: 8px;
}}

.tab-btn {{
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: var(--elev);
  color: var(--ink2);
  font-size: 13.5px;
  font-weight: 700;
  white-space: nowrap;
  transition: all 0.16s;
}}

.tab-num {{
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: var(--border);
  color: var(--ink2);
  font-size: 11.5px;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}}

/* Pure-CSS Aa Drawer + Tap-Outside Backdrop */
.aa-backdrop {{
  display: none;
  position: fixed;
  inset: 0;
  z-index: 50;
  background: rgba(15, 23, 42, 0.22);
}}

.drawer-anchor {{
  position: relative;
  max-width: 860px;
  margin: 0 auto;
  z-index: 60;
}}

.settings-drawer {{
  display: none;
  position: fixed;
  right: 14px;
  top: 56px;
  z-index: 65;
  width: 282px;
  background: var(--paper);
  border: 1px solid var(--bstrong);
  border-radius: 14px;
  box-shadow: 0 16px 38px rgba(0, 0, 0, 0.22);
  padding: 14px;
}}

.drawer-head {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border);
}}

.drawer-title {{
  font-size: 12px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink);
}}

.drawer-close {{
  font-size: 12px;
  font-weight: 700;
  color: var(--accent);
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--asoft);
}}

.set-group {{ margin-bottom: 12px; }}
.set-group:last-child {{ margin-bottom: 0; }}
.set-label {{
  font-size: 10.5px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--muted);
  margin-bottom: 6px;
}}

.seg {{ display: grid; gap: 6px; }}
.seg-2 {{ grid-template-columns: repeat(2, 1fr); }}
.seg-3 {{ grid-template-columns: repeat(3, 1fr); }}
.seg-4 {{ grid-template-columns: repeat(4, 1fr); }}

.seg-btn {{
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 7px 6px;
  border-radius: 9px;
  border: 1px solid var(--border);
  background: var(--elev);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink2);
}}

/* Scrollable Chapter Pills (Only active tab's strip is shown) */
.pills-bar {{
  display: none;
  max-width: 860px;
  margin: 0 auto;
  padding: 10px 14px 4px;
  gap: 8px;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: none;
}}
.pills-bar::-webkit-scrollbar {{ display: none; }}

.pill-btn {{
  flex-shrink: 0;
  padding: 7px 14px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--paper);
  color: var(--ink2);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  transition: all 0.15s;
}}

/* Main Book Stage (ONLY active .book-card displays!) */
.stage {{
  max-width: 860px;
  margin: 8px auto 0;
  padding: 0 14px calc(92px + env(safe-area-inset-bottom));
}}

.book-card {{
  display: none;
  background: var(--paper);
  border: 1px solid var(--border);
  border-top: 3.5px solid var(--accent);
  border-radius: 16px;
  box-shadow: var(--shadow);
  padding: 20px 18px 24px;
  min-height: 60vh;
}}
@media (min-width: 641px) {{
  .book-card {{ padding: 30px 36px 36px; }}
}}

.ch-meta {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}}

.ch-kicker {{
  font-size: 11.5px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--accent);
}}

.ch-counter {{
  font-size: 11.5px;
  font-weight: 700;
  color: var(--muted);
  background: var(--elev);
  border: 1px solid var(--border);
  padding: 2px 9px;
  border-radius: 999px;
}}

.ch-title {{
  margin: 0 0 16px;
  font-family: var(--ufont);
  font-size: 23px;
  font-weight: 800;
  line-height: 1.22;
  letter-spacing: -0.025em;
  color: var(--ink);
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border);
}}
@media (min-width: 641px) {{
  .ch-title {{ font-size: 27px; }}
}}

/* Editorial Prose */
.prose {{
  font-family: var(--rfont);
  font-size: var(--rsize);
  line-height: 1.72;
  color: var(--ink);
}}
.prose p {{ margin: 0 0 1em; }}
.prose p:last-child {{ margin-bottom: 0; }}
.prose h3 {{
  font-family: var(--ufont);
  font-size: calc(var(--rsize) * 0.96);
  font-weight: 800;
  line-height: 1.3;
  margin: 1.35em 0 0.5em;
  padding-left: 10px;
  border-left: 3px solid var(--accent);
  color: var(--ink);
}}
.prose h3:first-child {{ margin-top: 0.1em; }}
.prose strong {{ font-weight: 700; }}
.prose code {{
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.86em;
  background: var(--code);
  padding: 1px 5px;
  border-radius: 4px;
}}
.prose ul, .prose ol {{ margin: 0.4em 0 1em; padding-left: 1.35em; }}
.prose li {{ margin-bottom: 0.48em; }}
.prose blockquote {{
  margin: 0.85em 0 1.05em;
  padding: 12px 14px;
  border-left: 3px solid var(--accent);
  background: var(--asoft);
  border-radius: 0 10px 10px 0;
  font-style: italic;
  font-size: calc(var(--rsize) * 0.94);
  line-height: 1.58;
}}
.prose blockquote p {{ margin: 0; }}

.meta-strip {{
  font-family: var(--ufont);
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink2);
  background: var(--elev);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 10px;
  padding: 10px 13px;
  margin: 0 0 16px;
}}

.delivery-pill {{
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-family: var(--ufont);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--accent);
  background: var(--asoft);
  border: 1px solid var(--aborder);
  padding: 5px 12px;
  border-radius: 999px;
  margin: 0 0 14px;
}}
.delivery-dot {{
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
}}

/* Responsive Tables -> Stacked Mobile Cards on <= 640px */
.table-wrap {{ margin: 14px 0 18px; font-family: var(--ufont); }}
.book-table {{
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 14.5px;
  line-height: 1.5;
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: 12px;
  overflow: hidden;
}}
.book-table thead th {{
  background: var(--asoft);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  text-align: left;
  padding: 11px 13px;
  border-bottom: 1px solid var(--aborder);
}}
.book-table tbody td {{
  padding: 11px 13px;
  vertical-align: top;
  border-bottom: 1px solid var(--border);
  color: var(--ink);
}}
.book-table tbody tr:last-child td {{ border-bottom: none; }}

@media (max-width: 640px) {{
  .book-table, .book-table tbody, .book-table tr, .book-table td {{
    display: block;
    width: 100%;
  }}
  .book-table {{
    border: none;
    background: transparent;
    border-radius: 0;
    overflow: visible;
  }}
  .book-table thead {{ display: none; }}
  .book-table tbody tr {{
    background: var(--elev);
    border: 1px solid var(--border);
    border-left: 3.5px solid var(--accent);
    border-radius: 13px;
    padding: 12px 14px;
    margin-bottom: 12px;
  }}
  .book-table tbody tr:last-child {{ margin-bottom: 0; }}
  .book-table tbody td {{
    padding: 8px 0;
    border-bottom: 1px dashed var(--border);
    font-size: calc(var(--rsize) * 0.88);
    line-height: 1.5;
  }}
  .book-table tbody td:first-child {{
    padding-top: 0;
    font-size: calc(var(--rsize) * 0.94);
    font-weight: 700;
  }}
  .book-table tbody td:last-child {{
    padding-bottom: 0;
    border-bottom: none;
  }}
  .book-table tbody td::before {{
    content: attr(data-label);
    display: block;
    font-size: 10.5px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--accent);
    margin-bottom: 3px;
  }}
}}

/* Fixed Thumb-Zone Bottom Bar (Only active page's bar displays!) */
.bottom-bar {{
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 45;
  background: var(--chrome);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-top: 1px solid var(--border);
  padding: 9px 14px calc(9px + env(safe-area-inset-bottom));
}}

.bottom-inner {{
  display: none;
  max-width: 860px;
  margin: 0 auto;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 10px;
}}

.nav-btn {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 8.5px 15px;
  border-radius: 11px;
  border: 1px solid var(--bstrong);
  background: var(--paper);
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
  justify-self: start;
  white-space: nowrap;
}}

.nav-btn.is-next {{
  justify-self: end;
  background: var(--accent);
  color: var(--acontrast);
  border-color: var(--accent);
}}

.nav-btn.is-disabled {{
  opacity: 0.36;
  cursor: default;
}}

.nav-center {{
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}}

.nav-count {{
  font-size: 12px;
  font-weight: 700;
  color: var(--muted);
}}

.nav-dots {{
  display: flex;
  gap: 5px;
  align-items: center;
}}

.dot {{
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: var(--bstrong);
  display: inline-block;
}}

.dot.is-cur {{
  width: 16px;
  background: var(--accent);
}}

/* ================================================================
   GENERATED PURE-CSS STATE MACHINE SELECTORS (ZERO JS REQUIRED!)
   ================================================================ */
{chr(10).join(state_css)}
</style>
</head>
<body>
{chr(10).join(state_inputs)}

<div class="book-app" id="bookApp">
  <label class="aa-backdrop" for="aa-open" aria-label="Close display settings"></label>

  <header class="masthead">
    <div class="mast-inner">
      <div class="mast-top">
        <div class="brand">
          <div class="brand-icon" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
          </div>
          <div class="brand-text">
            <div class="brand-title">{esc(display_title)}</div>
            <div class="brand-sub">Updated {updated_display} · Tab 2 auto-refreshes weekly</div>
          </div>
        </div>
        <label class="aa-btn" for="aa-open" aria-label="Reader settings">Aa</label>
      </div>
      <div class="tab-bar" role="tablist">
        {"".join(tab_labels_html)}
      </div>
    </div>
  </header>

  <div class="drawer-anchor">
    <div class="settings-drawer" role="dialog" aria-label="Display settings">
      <div class="drawer-head">
        <span class="drawer-title">Reader Display</span>
        <label class="drawer-close" for="aa-open">Done</label>
      </div>
      <div class="set-group">
        <div class="set-label">Theme</div>
        <div class="seg seg-3">
          <label class="seg-btn lbl-theme-paper" for="theme-paper">Paper</label>
          <label class="seg-btn lbl-theme-crisp" for="theme-crisp">Crisp</label>
          <label class="seg-btn lbl-theme-night" for="theme-night">Night</label>
        </div>
      </div>
      <div class="set-group">
        <div class="set-label">Typeface</div>
        <div class="seg seg-2">
          <label class="seg-btn lbl-font-serif" for="font-serif">Serif</label>
          <label class="seg-btn lbl-font-sans" for="font-sans">Sans</label>
        </div>
      </div>
      <div class="set-group">
        <div class="set-label">Text Size</div>
        <div class="seg seg-4">
          <label class="seg-btn lbl-size-s" for="size-s">S</label>
          <label class="seg-btn lbl-size-m" for="size-m">M</label>
          <label class="seg-btn lbl-size-l" for="size-l">L</label>
          <label class="seg-btn lbl-size-xl" for="size-xl">XL</label>
        </div>
      </div>
    </div>
  </div>

  {"".join(pills_strips_html)}

  <main class="stage" id="swipeStage">
    {"".join(sheets_html)}
  </main>

  <footer class="bottom-bar">
    {"".join(footers_html)}
  </footer>
</div>

<!-- Optional Progressive Enhancement (Swipe, Arrow Keys, Scroll-to-Top & Persistence when JS is allowed;
     100% of tabs, chapter pills, Prev/Next, Aa drawer, themes, fonts & text sizes work with ZERO JS!) -->
<script>
(function(){{
  var IDS = {flat_ids_json};
  var KEY = "{store_key}";
  var groups = ["book_page", "book_theme", "book_font", "book_size"];

  function saveState(){{
    try {{
      var data = {{}};
      groups.forEach(function(g){{
        var el = document.querySelector('input[name="'+g+'"]:checked');
        if(el) data[g] = el.id;
      }});
      localStorage.setItem(KEY, JSON.stringify(data));
    }} catch(e) {{}}
  }}

  function restoreState(){{
    try {{
      var raw = localStorage.getItem(KEY);
      if(!raw) return;
      var data = JSON.parse(raw);
      groups.forEach(function(g){{
        if(data[g]){{
          var el = document.getElementById(data[g]);
          if(el) el.checked = true;
        }}
      }});
    }} catch(e) {{}}
  }}

  function syncThemeMeta(){{
    var meta = document.getElementById("meta-theme");
    if(!meta) return;
    if(document.getElementById("theme-night").checked) meta.setAttribute("content", "#0D1117");
    else if(document.getElementById("theme-crisp").checked) meta.setAttribute("content", "#F1F3F4");
    else meta.setAttribute("content", "#EDE9DF");
  }}

  function goDelta(delta){{
    var cur = document.querySelector('input[name="book_page"]:checked');
    if(!cur) return;
    var idx = IDS.indexOf(cur.id);
    if(idx === -1) return;
    var nxt = idx + delta;
    if(nxt < 0 || nxt >= IDS.length) return;
    var target = document.getElementById(IDS[nxt]);
    if(target){{
      target.checked = true;
      saveState();
      window.scrollTo({{top: 0, behavior: "smooth"}});
    }}
  }}

  restoreState();
  syncThemeMeta();

  document.querySelectorAll('input[name="book_page"]').forEach(function(inp){{
    inp.addEventListener("change", function(){{
      saveState();
      window.scrollTo({{top: 0, behavior: "smooth"}});
    }});
  }});

  document.querySelectorAll('input[name="book_theme"], input[name="book_font"], input[name="book_size"]').forEach(function(inp){{
    inp.addEventListener("change", function(){{
      saveState();
      syncThemeMeta();
    }});
  }});

  document.addEventListener("keydown", function(e){{
    if(e.key === "ArrowRight") goDelta(1);
    else if(e.key === "ArrowLeft") goDelta(-1);
  }});

  var sx = 0, sy = 0;
  var stage = document.getElementById("swipeStage");
  if(stage){{
    stage.addEventListener("touchstart", function(e){{
      if(e.touches.length === 1){{ sx = e.touches[0].clientX; sy = e.touches[0].clientY; }}
    }}, {{passive: true}});
    stage.addEventListener("touchend", function(e){{
      if(!e.changedTouches.length) return;
      var dx = e.changedTouches[0].clientX - sx;
      var dy = e.changedTouches[0].clientY - sy;
      if(Math.abs(dx) >= 60 && Math.abs(dx) > Math.abs(dy) * 1.5){{
        goDelta(dx < 0 ? 1 : -1);
      }}
    }}, {{passive: true}});
  }}
}})();
</script>
</body>
</html>
"""


def main() -> int:
    if not MANIFEST_PATH.exists():
        print(f"ERROR: Missing manifest at {MANIFEST_PATH}", file=sys.stderr)
        return 1

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    compiled_tabs: list[dict] = []

    for tab in manifest["tabs"]:
        src_path = ROOT_DIR / tab["source"]
        if not src_path.exists():
            print(f"ERROR: Missing source file {src_path}", file=sys.stderr)
            return 1
        pages = parse_tab_pages(
            src_path,
            pill_labels=tab.get("pill_labels", []),
            is_pitch_tab=not bool(tab.get("evergreen", False)),
        )
        compiled_tabs.append(
            {
                "id": tab["id"],
                "number": tab["number"],
                "short_label": tab["short_label"],
                "full_label": tab["full_label"],
                "accent_name": tab["accent_name"],
                "evergreen": bool(tab.get("evergreen", False)),
                "pages": pages,
            }
        )

    final_html = render_zero_js_html(manifest, compiled_tabs)

    out_html_path = ROOT_DIR / manifest.get("paths", {}).get("output_html", "index.html")
    out_html_path.write_text(final_html, encoding="utf-8")

    # Also write the named HTML file synced to Google Drive
    pdf_name = manifest.get("paths", {}).get("output_pdf", "Executive_Digital_Book.pdf")
    named_html_name = Path(pdf_name).with_suffix(".html").name
    named_html_path = ROOT_DIR / named_html_name
    named_html_path.write_text(final_html, encoding="utf-8")

    total_pages = sum(len(t["pages"]) for t in compiled_tabs)
    size_kb = out_html_path.stat().st_size / 1024.0
    print(
        f"Built Pure-CSS Zero-JS Digital Book: {out_html_path.name} & {named_html_path.name} "
        f"({size_kb:.1f} KB, {len(compiled_tabs)} tabs, {total_pages} standalone pages)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
