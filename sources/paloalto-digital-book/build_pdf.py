#!/usr/bin/env python3
"""Compile the 2-Tab Executive Digital Book into an Exact 7-Page
Phone-Width Continuous-Scroll Interactive PDF for Google Drive Mobile.

Architecture (EXACTLY 7 pages — 1 smooth continuous phone-width page per chapter):
  Tab 1 — 1 · Summary (Pages 1–4):
    1. Business Thinking
    2. Strategic Evolution Arc
    3. 7 Rhetorical Moves
    4. Word Choice & Memo
  Tab 2 — 2 · Latest Earnings Call (Pages 5–7):
    1. Proof Points
    2. Spoken Pitch
    3. Word Choices & Style

Why this gives the exact smooth mobile app experience inside Google Drive PDF:
  - Fixed exact smartphone width (4.06in = 390px) -> Google Drive Mobile fits
    width 1:1 to your phone screen with ZERO pinch-zooming and ZERO side panning.
  - Dynamic per-chapter continuous height (via CSS named @page rules) -> each
    chapter is ONE seamless vertical scroll page with ZERO mid-chapter page
    breaks, ZERO chopped boxes, and ZERO empty trailing gaps.
  - Large native-reader typography (17.5px Charter serif prose + stacked mobile
    cards for every table) matching the live HTML reader design.
  - Real clickable internal PDF anchor links on EVERY page:
      * Top numbered 2-Tab switcher (1 Summary | 2 Earnings · <Quarter>)
      * Top Chapter Pills (all chapters in active tab visible & tappable)
      * Bottom Prev / Next + Tab Switch bar at the end of every chapter
"""

from __future__ import annotations

import json
import math
import re
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

import build_book

ROOT_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = ROOT_DIR / "manifest.json"

# Exact smartphone width (390px at 96dpi -> 1:1 Pixel 10 / iPhone width)
PAGE_WIDTH_IN = 4.06
PAGE_WIDTH_PX = 390

ACCENT_STYLES = {
    "slate": {
        "color": "#1E293B",
        "soft": "rgba(30, 41, 59, 0.08)",
        "soft_solid": "#EFF3F8",
        "border": "#CBD5E1",
    },
    "crimson": {
        "color": "#B91C1C",
        "soft": "rgba(185, 28, 28, 0.08)",
        "soft_solid": "#FEF2F2",
        "border": "#FECACA",
    },
    "green": {
        "color": "#3D7A00",
        "soft": "rgba(61, 122, 0, 0.09)",
        "soft_solid": "#EDF6E3",
        "border": "#BDD99E",
    },
    "sapphire": {
        "color": "#0067B8",
        "soft": "rgba(0, 103, 184, 0.09)",
        "soft_solid": "#EBF5FF",
        "border": "#BFDBFE",
    },
    "amber": {
        "color": "#B45309",
        "soft": "rgba(180, 83, 9, 0.09)",
        "soft_solid": "#FFFBEB",
        "border": "#FDE68A",
    },
    "terracotta": {
        "color": "#A84A28",
        "soft": "rgba(168, 74, 40, 0.09)",
        "soft_solid": "#FDF2ED",
        "border": "#F5CCB8",
    },
    "cobalt": {
        "color": "#1D4ED8",
        "soft": "rgba(29, 78, 216, 0.09)",
        "soft_solid": "#EFF6FF",
        "border": "#BFDBFE",
    },
    "azure": {
        "color": "#0076CE",
        "soft": "rgba(0, 118, 206, 0.09)",
        "soft_solid": "#F0F9FF",
        "border": "#BAE6FD",
    },
    "cyber": {
        "color": "#C2410C",
        "soft": "rgba(194, 65, 12, 0.09)",
        "soft_solid": "#FFF7ED",
        "border": "#FED7AA",
    },
}


def render_chapter_body_html(md_body: str, is_spoken_pitch: bool) -> str:
    """Convert chapter markdown into mobile-first HTML with stacked cards for tables."""
    esc = build_book.escape_text
    inline = build_book.render_inline
    is_sep = build_book.is_table_separator
    split_row = build_book.split_table_row

    out: list[str] = []

    if is_spoken_pitch:
        plain_words = re.findall(r"\b[\w'-]+\b", md_body)
        wc = len(plain_words)
        mins = round(wc / 150.0, 1)
        out.append(
            f'<div class="delivery-pill">'
            f'<span class="delivery-dot"></span>'
            f"Spoken Script · ~{mins} min ({wc} words)"
            f"</div>"
        )

    lines = md_body.splitlines()
    i = 0
    n = len(lines)

    while i < n:
        stripped = lines[i].strip()
        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("### "):
            out.append(f"<h3>{inline(stripped[4:].strip())}</h3>")
            i += 1
            continue

        if stripped.startswith("#### "):
            out.append(f"<h4>{inline(stripped[5:].strip())}</h4>")
            i += 1
            continue

        if stripped.startswith("> "):
            qlines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                qlines.append(lines[i].strip()[1:].strip())
                i += 1
            joined = " ".join(qlines)
            if joined.startswith("**Quarter:**") or joined.startswith("**Keynote:**"):
                out.append(f'<div class="meta-strip">{inline(joined)}</div>')
            else:
                out.append(f"<blockquote><p>{inline(joined)}</p></blockquote>")
            continue

        # Markdown Table -> Stacked Mobile Cards (matching IMG_6106 / IMG_6107)
        if "|" in stripped and i + 1 < n and is_sep(lines[i + 1]):
            headers = split_row(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1

            clean_headers = [esc(re.sub(r"\*+|`", "", h).strip()) for h in headers]
            cards: list[str] = ['<div class="card-stack">']
            for row in rows:
                fields: list[str] = []
                for c_idx, label in enumerate(clean_headers):
                    val = inline(row[c_idx]) if c_idx < len(row) else ""
                    cls = "m-field is-first" if c_idx == 0 else "m-field"
                    fields.append(
                        f'<div class="{cls}">'
                        f'  <div class="m-label">{label}</div>'
                        f'  <div class="m-val">{val}</div>'
                        f"</div>"
                    )
                cards.append(f'<div class="m-card">{"".join(fields)}</div>')
            cards.append("</div>")
            out.append("".join(cards))
            continue

        if re.match(r"^[-*]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                txt = re.sub(r"^[-*]\s+", "", lines[i].strip())
                items.append(f"<li>{inline(txt)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                txt = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{inline(txt)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        plines: list[str] = []
        while i < n:
            cur = lines[i].strip()
            if (
                not cur
                or cur == "---"
                or cur.startswith("#")
                or cur.startswith(">")
                or re.match(r"^[-*]\s+", cur)
                or re.match(r"^\d+\.\s+", cur)
                or ("|" in cur and i + 1 < n and is_sep(lines[i + 1]))
            ):
                break
            plines.append(cur)
            i += 1
        if plines:
            out.append(f"<p>{inline(' '.join(plines))}</p>")

    return "\n".join(out)


def parse_tabs(manifest: dict) -> list[dict]:
    tabs_out: list[dict] = []
    for tab in manifest["tabs"]:
        md_path = ROOT_DIR / tab["source"]
        raw = md_path.read_text(encoding="utf-8")
        sections = re.split(r"(?m)^##\s+", raw)
        chapters: list[dict] = []
        pill_labels = tab.get("pill_labels", [])
        is_pitch = not bool(tab.get("evergreen", False))

        for sec in sections:
            sec = sec.strip()
            if not sec:
                continue
            lines = sec.splitlines()
            title = lines[0].strip()
            body_md = "\n".join(lines[1:]).strip()
            idx = len(chapters)
            pill = pill_labels[idx] if idx < len(pill_labels) else re.sub(r"^\d+\.\s*", "", title)
            is_spoken = is_pitch and ("spoken pitch" in title.lower())
            chapters.append(
                {
                    "num": idx + 1,
                    "title": title,
                    "pill": pill,
                    "html": render_chapter_body_html(body_md, is_spoken),
                }
            )

        tabs_out.append(
            {
                "id": tab["id"],
                "number": tab["number"],
                "short_label": tab["short_label"],
                "full_label": tab["full_label"],
                "accent_name": tab["accent_name"],
                "evergreen": bool(tab.get("evergreen", False)),
                "chapters": chapters,
            }
        )
    return tabs_out


def build_html(
    manifest: dict,
    tabs: list[dict],
    page_heights_in: list[float] | None = None,
) -> str:
    esc = build_book.escape_text
    raw_title = manifest.get("book_title", "Executive Digital Book")
    display_title = raw_title.replace("Executive Playbook", "Digital Book")
    updated_display = esc(manifest.get("last_updated_display", ""))
    earnings_cov = esc(manifest.get("last_earnings_covered", ""))

    named_page_css: list[str] = []
    sections_html: list[str] = []
    page_seq = 0

    for t_idx, tab in enumerate(tabs):
        acc = ACCENT_STYLES.get(tab["accent_name"], ACCENT_STYLES["slate"])
        total_ch = len(tab["chapters"])
        other_t_idx = 1 - t_idx if len(tabs) == 2 else t_idx
        other_tab = tabs[other_t_idx]

        for c_idx, ch in enumerate(tab["chapters"], start=1):
            anchor = f'page-{tab["id"]}-{c_idx}'
            page_name = f"chp{page_seq}"

            if page_heights_in is not None:
                h_in = page_heights_in[page_seq]
                named_page_css.append(
                    f"@page {page_name} {{ size: {PAGE_WIDTH_IN}in {h_in:.3f}in; margin: 0; }}"
                )
                page_style_extra = f"page:{page_name};height:{h_in:.3f}in;"
            else:
                page_style_extra = "height:auto;"

            # Top numbered 2-Tab Segmented Switcher (clickable PDF anchor links!)
            tab_links: list[str] = []
            for ot_idx, ot in enumerate(tabs):
                ot_acc = ACCENT_STYLES.get(ot["accent_name"], ACCENT_STYLES["slate"])
                is_cur = ot_idx == t_idx
                ot_label = "Summary" if ot["evergreen"] else f"Earnings · {earnings_cov}"
                cls = "tab-btn is-active" if is_cur else "tab-btn"
                tab_links.append(
                    f'<a class="{cls}" href="#page-{ot["id"]}-1" '
                    f'style="--t-accent:{ot_acc["color"]};">'
                    f'<span class="tab-num">{ot["number"]}</span>'
                    f'<span class="tab-txt">{esc(ot_label)}</span>'
                    f"</a>"
                )

            # All Chapter Pills visible & tappable (2x2 clean grid for 4 chapters, 3-col for 3 chapters)
            pill_grid_cls = "pills-grid is-four" if total_ch == 4 else "pills-grid is-three"
            pills_html: list[str] = []
            for p_idx, p_ch in enumerate(tab["chapters"], start=1):
                p_cls = "pill-btn is-active" if p_idx == c_idx else "pill-btn"
                pills_html.append(
                    f'<a class="{p_cls}" href="#page-{tab["id"]}-{p_idx}">{esc(p_ch["pill"])}</a>'
                )

            # Bottom Prev / Next buttons
            if c_idx > 1:
                prev_html = f'<a class="nav-btn" href="#page-{tab["id"]}-{c_idx - 1}">← Prev</a>'
            elif t_idx > 0:
                prev_tab = tabs[t_idx - 1]
                prev_last = len(prev_tab["chapters"])
                prev_html = f'<a class="nav-btn" href="#page-{prev_tab["id"]}-{prev_last}">← Summary</a>'
            else:
                prev_html = '<span class="nav-btn is-disabled">← Prev</span>'

            if c_idx < total_ch:
                next_html = f'<a class="nav-btn is-next" href="#page-{tab["id"]}-{c_idx + 1}">Next →</a>'
            else:
                nxt_lbl = f"Earnings →" if other_t_idx == 1 else "Summary →"
                next_html = f'<a class="nav-btn is-next" href="#page-{other_tab["id"]}-1">{esc(nxt_lbl)}</a>'

            kicker_txt = "1 · SUMMARY" if tab["evergreen"] else f"2 · EARNINGS CALL · {earnings_cov}"

            sections_html.append(
                f'<section class="pdf-chapter" id="{anchor}" data-seq="{page_seq}" '
                f'style="{page_style_extra}--accent:{acc["color"]};--asoft:{acc["soft"]};'
                f'--asoft-solid:{acc["soft_solid"]};--aborder:{acc["border"]};">'
                f'  <header class="masthead">'
                f'    <div class="mast-top">'
                f'      <div class="brand">'
                f'        <div class="brand-icon">'
                f'          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
                f'            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>'
                f'            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>'
                f'          </svg>'
                f'        </div>'
                f'        <div class="brand-text">'
                f'          <div class="brand-title">{esc(display_title)}</div>'
                f'          <div class="brand-sub">Updated {updated_display} · Tab 2 auto-refreshes weekly</div>'
                f'        </div>'
                f'      </div>'
                f'      <span class="mode-badge">2-Tab</span>'
                f'    </div>'
                f'    <nav class="tab-bar">{"".join(tab_links)}</nav>'
                f'  </header>'
                f'  <nav class="{pill_grid_cls}">{"".join(pills_html)}</nav>'
                f'  <div class="card-wrap">'
                f'    <article class="book-card">'
                f'      <div class="ch-meta">'
                f'        <span class="ch-kicker">{esc(kicker_txt)}</span>'
                f'        <span class="ch-counter">{c_idx} / {total_ch}</span>'
                f'      </div>'
                f'      <h1 class="ch-title">{esc(ch["title"])}</h1>'
                f'      <div class="prose">{ch["html"]}</div>'
                f'    </article>'
                f'  </div>'
                f'  <footer class="bottom-nav">'
                f'    <div class="nav-row">'
                f"      {prev_html}"
                f'      <a class="nav-center" href="#{anchor}">↑ Top · {c_idx} / {total_ch}</a>'
                f"      {next_html}"
                f'    </div>'
                f'  </footer>'
                f"</section>"
            )
            page_seq += 1

    named_css_block = "\n".join(named_page_css)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{esc(display_title)} — Mobile Interactive 2-Tab PDF</title>
<style>
{named_css_block}

*, *::before, *::after {{ box-sizing: border-box; }}

html, body {{
  margin: 0;
  padding: 0;
  width: {PAGE_WIDTH_IN}in;
  background: #EDE9DF;
  color: #1B2028;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}}

a {{ color: inherit; text-decoration: none; }}

.pdf-chapter {{
  width: {PAGE_WIDTH_IN}in;
  background: #EDE9DF;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  page-break-after: always;
  break-after: page;
}}
.pdf-chapter:last-child {{
  page-break-after: auto;
  break-after: auto;
}}

/* Masthead — Matches Pixel 10 Interactive Digital Book */
.masthead {{
  background: #FBF9F4;
  border-bottom: 1px solid #E2DACB;
  padding: 12px 13px 11px;
}}

.mast-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}}

.brand {{
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}}

.brand-icon {{
  width: 33px;
  height: 33px;
  border-radius: 9px;
  background: var(--accent);
  color: #FFFFFF;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}}

.brand-text {{ min-width: 0; }}

.brand-title {{
  font-size: 15px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: #111827;
}}

.brand-sub {{
  font-size: 10.5px;
  color: #6B7280;
  line-height: 1.25;
  margin-top: 1px;
}}

.mode-badge {{
  padding: 4px 9px;
  border-radius: 8px;
  border: 1px solid #CFC5B2;
  background: #F4EFE4;
  font-size: 11px;
  font-weight: 700;
  color: #4B5563;
  flex-shrink: 0;
}}

/* Numbered 2-Tab Segmented Bar */
.tab-bar {{
  display: grid;
  grid-template-columns: 1fr 1.18fr;
  gap: 8px;
}}

.tab-btn {{
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 8.5px 8px;
  border-radius: 11px;
  border: 1px solid #DDD4C2;
  background: #F2EDE2;
  color: #4B5563;
  font-size: 12.8px;
  font-weight: 700;
  white-space: nowrap;
}}

.tab-num {{
  width: 19px;
  height: 19px;
  border-radius: 5.5px;
  background: #DDD4C2;
  color: #4B5563;
  font-size: 11px;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}}

.tab-btn.is-active {{
  background: #FBF9F4;
  color: #111827;
  border: 1.5px solid var(--t-accent);
}}

.tab-btn.is-active .tab-num {{
  background: var(--t-accent);
  color: #FFFFFF;
}}

/* Chapter Pills (All Visible & Tappable — Zero Clipping) */
.pills-grid {{
  display: grid;
  gap: 6px;
  padding: 10px 13px 2px;
}}
.pills-grid.is-four {{
  grid-template-columns: 1fr 1fr;
}}
.pills-grid.is-three {{
  grid-template-columns: 1fr 1fr 1.2fr;
}}

.pill-btn {{
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 7px 8px;
  border-radius: 999px;
  border: 1px solid #DDD4C2;
  background: #FBF9F4;
  color: #4B5563;
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.15;
  white-space: nowrap;
}}

.pill-btn.is-active {{
  background: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
  font-weight: 700;
}}

/* Main Ivory Reading Card */
.card-wrap {{
  padding: 10px 13px 12px;
  flex: 1;
}}

.book-card {{
  background: #FBF9F4;
  border: 1px solid #DFD7C5;
  border-top: 3.5px solid var(--accent);
  border-radius: 15px;
  padding: 18px 16px 20px;
}}

.ch-meta {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}}

.ch-kicker {{
  font-size: 10.8px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--accent);
}}

.ch-counter {{
  font-size: 10.8px;
  font-weight: 700;
  color: #6B7280;
  background: #F4EFE4;
  border: 1px solid #E2DACB;
  padding: 2px 9px;
  border-radius: 999px;
}}

.ch-title {{
  margin: 0 0 15px;
  font-size: 21.5px;
  font-weight: 800;
  line-height: 1.22;
  letter-spacing: -0.025em;
  color: #111827;
  padding-bottom: 13px;
  border-bottom: 1px solid #E2DACB;
}}

/* Large Smooth Mobile Reader Prose (17.2px Charter serif @ 390px = exact IMG_6106/6107!) */
.prose {{
  font-family: Charter, "Bitstream Charter", "Iowan Old Style", Georgia, Cambria, serif;
  font-size: 17.2px;
  line-height: 1.68;
  color: #1B2028;
}}

.prose p {{
  margin: 0 0 15px;
}}
.prose p:last-child {{
  margin-bottom: 0;
}}

.prose h3 {{
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-size: 16.2px;
  font-weight: 800;
  line-height: 1.3;
  color: #111827;
  margin: 22px 0 8px;
  padding-left: 10px;
  border-left: 3px solid var(--accent);
}}
.prose h3:first-child {{
  margin-top: 2px;
}}

.prose strong {{
  font-weight: 700;
  color: #0F172A;
}}

.prose code {{
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.85em;
  background: rgba(30, 41, 59, 0.08);
  padding: 1px 5px;
  border-radius: 4px;
}}

.prose ul, .prose ol {{
  margin: 6px 0 15px;
  padding-left: 22px;
}}

.prose li {{
  margin-bottom: 9px;
}}
.prose li:last-child {{
  margin-bottom: 0;
}}

.prose blockquote {{
  margin: 13px 0 16px;
  padding: 11px 13px;
  border-left: 3px solid var(--accent);
  background: var(--asoft-solid);
  border-radius: 0 10px 10px 0;
  font-style: italic;
  font-size: 16px;
  line-height: 1.56;
  color: #1F2937;
}}
.prose blockquote p {{
  margin: 0;
}}

.meta-strip {{
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-size: 12.8px;
  line-height: 1.48;
  color: #374151;
  background: #F4EFE4;
  border: 1px solid #E2DACB;
  border-left: 3px solid var(--accent);
  border-radius: 10px;
  padding: 10px 12px;
  margin: 0 0 15px;
}}

.delivery-pill {{
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-size: 12.2px;
  font-weight: 700;
  color: var(--accent);
  background: var(--asoft-solid);
  border: 1px solid var(--aborder);
  padding: 5px 12px;
  border-radius: 999px;
  margin: 0 0 14px;
}}

.delivery-dot {{
  width: 6.5px;
  height: 6.5px;
  border-radius: 50%;
  background: var(--accent);
}}

/* Stacked Mobile Cards (Matching IMG_6106 & IMG_6107) */
.card-stack {{
  margin: 14px 0 4px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}}

.m-card {{
  background: #F4EFE4;
  border: 1px solid #DFD7C5;
  border-left: 3.5px solid var(--accent);
  border-radius: 13px;
  padding: 12px 14px;
  margin-bottom: 12px;
}}
.m-card:last-child {{
  margin-bottom: 0;
}}

.m-field {{
  padding: 8px 0;
  border-bottom: 1px dashed #D8CEBC;
}}
.m-field.is-first {{
  padding-top: 0;
}}
.m-field:last-child {{
  padding-bottom: 0;
  border-bottom: none;
}}

.m-label {{
  font-size: 10.2px;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--accent);
  margin-bottom: 3px;
}}

.m-val {{
  font-size: 15px;
  line-height: 1.48;
  color: #1B2028;
}}
.m-field.is-first .m-val {{
  font-size: 16px;
  font-weight: 700;
  color: #111827;
}}

/* Bottom Clickable Chapter Footer */
.bottom-nav {{
  background: #FBF9F4;
  border-top: 1px solid #E2DACB;
  padding: 11px 13px 13px;
}}

.nav-row {{
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 8px;
}}

.nav-btn {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 8.5px 14px;
  border-radius: 10px;
  border: 1px solid #CFC5B2;
  background: #FFFFFF;
  color: #1B2028;
  font-size: 13px;
  font-weight: 700;
  justify-self: start;
  white-space: nowrap;
}}

.nav-btn.is-next {{
  justify-self: end;
  background: var(--accent);
  border-color: var(--accent);
  color: #FFFFFF;
}}

.nav-btn.is-disabled {{
  opacity: 0.36;
  background: #F4EFE4;
  color: #6B7280;
}}

.nav-center {{
  font-size: 12px;
  font-weight: 700;
  color: #57534E;
  text-align: center;
  padding: 4px 8px;
  border-radius: 8px;
}}
</style>
</head>
<body>
{"".join(sections_html)}
</body>
</html>
"""


def main() -> int:
    if not MANIFEST_PATH.exists():
        print(f"ERROR: Missing manifest at {MANIFEST_PATH}", file=sys.stderr)
        return 1

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    tabs = parse_tabs(manifest)
    out_pdf_name = manifest.get("paths", {}).get("output_pdf", "Executive_Digital_Book.pdf")
    out_pdf_path = ROOT_DIR / out_pdf_name

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": PAGE_WIDTH_PX, "height": 844})

        # Pass 1: Measure exact natural pixel height of each of the 7 chapters at 390px phone width
        probe_html = build_html(manifest, tabs, page_heights_in=None)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False, encoding="utf-8") as tf:
            tf.write(probe_html)
            probe_path = Path(tf.name)

        try:
            page.goto(f"file://{probe_path}", wait_until="load")
            page.emulate_media(media="print")
            heights_px = page.evaluate(
                """() => Array.from(document.querySelectorAll('.pdf-chapter')).map(
                    el => Math.ceil(el.getBoundingClientRect().height)
                )"""
            )
        finally:
            probe_path.unlink(missing_ok=True)

        # Convert each chapter's exact height to inches (+ tiny 0.08in buffer so zero 1px spillover)
        heights_in = [round((h / 96.0) + 0.08, 3) for h in heights_px]

        # Pass 2: Render final 7-page variable-height PDF with named @page rules & clickable links
        final_html = build_html(manifest, tabs, page_heights_in=heights_in)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False, encoding="utf-8") as tf:
            tf.write(final_html)
            final_path = Path(tf.name)

        try:
            page.goto(f"file://{final_path}", wait_until="load")
            page.emulate_media(media="print")
            page.pdf(
                path=str(out_pdf_path),
                prefer_css_page_size=True,
                print_background=True,
                display_header_footer=False,
                outline=True,
            )
        finally:
            final_path.unlink(missing_ok=True)
            browser.close()

    # Verify exact page count, exact phone width, and clickable link annotations
    raw_pdf = out_pdf_path.read_bytes()
    boxes = re.findall(rb"/MediaBox\s*\[([^\]]+)\]", raw_pdf)
    links = re.findall(rb"/Subtype\s*/Link", raw_pdf)
    size_kb = out_pdf_path.stat().st_size / 1024.0

    expected_pages = sum(len(t["chapters"]) for t in tabs)
    print(f"Built {out_pdf_path.name} ({size_kb:.1f} KB, {len(boxes)} exact pages, {len(links)} clickable PDF links)")
    for idx, bx in enumerate(boxes, start=1):
        nums = [float(x) for x in bx.decode().split()]
        print(f"  Page {idx}: {nums[2]/72:.2f}in x {nums[3]/72:.2f}in")

    if len(boxes) != expected_pages:
        print(
            f"ERROR: Expected {expected_pages} pages, got {len(boxes)}!",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
