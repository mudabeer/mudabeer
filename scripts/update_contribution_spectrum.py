#!/usr/bin/env python3
"""Fetch GitHub contribution calendar and render assets/contribution-spectrum.svg."""

import datetime as dt
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

USERNAME = os.environ.get("GITHUB_USERNAME", "mudabeer")
OUT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets",
    "contribution-spectrum.svg",
)

LEVEL_COLORS = {
    "1": "#4A140D",
    "2": "#A83220",
    "3": "#FF8C32",
    "4": "#FFB45C",
}


def fetch_contributions(username: str) -> tuple[int, list[tuple[dt.date, str]]]:
    """Fetch public contribution calendar cells and total count from GitHub."""
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "contribution-spectrum-updater/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8")

    total_match = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    total_count = int(total_match.group(1).replace(",", "")) if total_match else 0

    days: list[tuple[dt.date, str]] = []
    for match in re.finditer(r'<td[^>]*class="ContributionCalendar-day"[^>]*>', html):
        tag = match.group(0)
        date_m = re.search(r'data-date="([^"]+)"', tag)
        level_m = re.search(r'data-level="([^"]+)"', tag)
        if date_m and level_m:
            days.append((dt.date.fromisoformat(date_m.group(1)), level_m.group(1)))

    if not days:
        raise RuntimeError(f"No contribution cells found for user '{username}'.")

    days.sort(key=lambda item: item[0])
    return total_count, days


def build_svg(username: str, total_count: int, days: list[tuple[dt.date, str]]) -> str:
    """Render the 52-week x 7-day Contribution Spectrum SVG."""
    first_date = days[0][0]
    first_sunday = first_date - dt.timedelta(days=(first_date.weekday() + 1) % 7)

    max_col = max((d - first_sunday).days // 7 for d, _ in days)
    col_offset = max(0, max_col - 51)

    # Chronological month labels placed at the first week column of each new month
    month_labels: list[tuple[int, str]] = []
    seen_months: set[tuple[int, int]] = set()
    for d, _ in days:
        col = (d - first_sunday).days // 7 - col_offset
        if col < 0 or col > 51:
            continue
        ym = (d.year, d.month)
        if ym not in seen_months and d.day <= 7:
            seen_months.add(ym)
            # Avoid overlapping label at the very right edge
            if col <= 49:
                month_labels.append((36 + col * 16, d.strftime("%b")))

    level_rects: dict[str, list[str]] = {"1": [], "2": [], "3": [], "4": []}
    for d, level in days:
        if level not in level_rects:
            continue
        col = (d - first_sunday).days // 7 - col_offset
        if col < 0 or col > 51:
            continue
        row = (d.weekday() + 1) % 7  # Sunday=0 .. Saturday=6
        x = 36 + col * 16
        y = 22 + row * 16
        cls = ""
        if level == "3":
            cls = f' class="anim-node-{(col % 3) + 1}"'
        elif level == "4":
            cls = f' class="anim-node-{((col + 1) % 3) + 1}"'
        level_rects[level].append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2"{cls}/>')

    month_svg = "\n      ".join(
        f'<text x="{x}" y="12">{label}</text>' for x, label in month_labels
    )

    groups_svg = []
    for lvl in ("1", "2", "3", "4"):
        color = LEVEL_COLORS[lvl]
        inner = "\n      ".join(level_rects[lvl])
        groups_svg.append(f'    <g fill="{color}">\n      {inner}\n    </g>')
    cells_svg = "\n".join(groups_svg)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 380" width="100%" role="img" aria-label="04 // Contribution Spectrum — {username} ({total_count} contributions in the last year)">
  <style>
    .font-display {{ font-family: 'Mona Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
    .font-mono {{ font-family: 'Fragment Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}

    @keyframes dash-flow {{
      from {{ stroke-dashoffset: 0; }}
      to {{ stroke-dashoffset: -120; }}
    }}
    @keyframes node-pulse {{
      0%, 100% {{ opacity: 0.55; }}
      50% {{ opacity: 1; }}
    }}
    @keyframes scan-sweep {{
      0% {{ transform: translateX(0px); opacity: 0.25; }}
      10% {{ opacity: 0.75; }}
      90% {{ opacity: 0.75; }}
      100% {{ transform: translateX(832px); opacity: 0.25; }}
    }}
    .anim-dash-flow {{ animation: dash-flow 20s linear infinite; }}
    .anim-dash-slow {{ animation: dash-flow 32s linear infinite; }}
    .anim-node-1 {{ animation: node-pulse 6s ease-in-out infinite; }}
    .anim-node-2 {{ animation: node-pulse 6s ease-in-out 2s infinite; }}
    .anim-node-3 {{ animation: node-pulse 6s ease-in-out 4s infinite; }}
    .anim-scan-sweep {{ animation: scan-sweep 18s linear infinite; }}
  </style>

  <defs>
    <pattern id="chalkGrid" width="56" height="56" patternUnits="userSpaceOnUse">
      <path d="M 56 0 L 0 0 0 56" fill="none" stroke="#242424" stroke-opacity="0.55" stroke-width="1"/>
    </pattern>
    <pattern id="spectrum-base-grid" width="16" height="16" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="12" height="12" rx="2" fill="#111111" stroke="#242424" stroke-width="0.6"/>
    </pattern>
  </defs>

  <rect x="0" y="0" width="1000" height="380" fill="#030303"/>
  <rect x="0" y="0" width="1000" height="380" fill="url(#chalkGrid)"/>

  <text x="16" y="34" class="font-mono" fill="#FF8C32" font-size="11.5" letter-spacing="1.2">04 // CONTRIBUTION SPECTRUM</text>
  <text x="16" y="72" class="font-display" fill="#E8E2DA" font-size="32" font-weight="600" letter-spacing="-0.6">Temporal Activity Aperture</text>
  <text x="984" y="72" text-anchor="end" class="font-mono" fill="#88837D" font-size="11.5">52-WEEK SPECTRAL FRAME // LIVE GITHUB DATA</text>

  <!-- Outer Frame -->
  <rect x="16" y="96" width="968" height="266" rx="2" fill="#030303" stroke="#2A2623" stroke-opacity="0.6" stroke-width="1"/>

  <!-- Top Spectral Wave Interference Header -->
  <g transform="translate(40, 114)">
    <line x1="0" y1="36" x2="920" y2="36" stroke="#242424" stroke-width="0.75"/>
    <path d="M 0 24 Q 115 6, 230 24 T 460 24 T 690 24 T 920 24" fill="none" stroke="#FF8C32" stroke-width="1" stroke-dasharray="18 6" stroke-opacity="0.6" class="anim-dash-flow"/>
    <path d="M 0 24 Q 76 38, 153 24 T 306 24 T 460 24 T 613 24 T 766 24 T 920 24" fill="none" stroke="#A83220" stroke-width="0.85" stroke-dasharray="10 8" stroke-opacity="0.6" class="anim-dash-slow"/>
    <text x="4" y="12" class="font-mono" fill="#88837D" font-size="9.5">λ 620nm · T-52W</text>
    <text x="460" y="12" text-anchor="middle" class="font-mono" fill="#FFB45C" font-size="9.5">THERMAL ACCRETION SPECTRUM</text>
    <text x="916" y="12" text-anchor="end" class="font-mono" fill="#88837D" font-size="9.5">T-00W · PRESENT</text>
  </g>

  <!-- Matrix Box -->
  <rect x="40" y="168" width="920" height="150" rx="2" fill="#0B0B0B" fill-opacity="0.45" stroke="#2A2623" stroke-opacity="0.5"/>
  <g transform="translate(60, 174)">
    <g fill="#88837D" class="font-mono" font-size="9.5">
      {month_svg}
    </g>
    <g fill="#88837D" class="font-mono" font-size="9.5">
      <text x="4" y="44">Mon</text><text x="4" y="76">Wed</text><text x="4" y="108">Fri</text>
    </g>
    <rect x="36" y="22" width="832" height="112" fill="url(#spectrum-base-grid)"/>
{cells_svg}
    <g class="anim-scan-sweep">
      <line x1="36" y1="20" x2="36" y2="136" stroke="#FFB45C" stroke-width="0.9" stroke-opacity="0.55"/>
    </g>
  </g>

  <!-- Bottom Calibration Scale -->
  <line x1="40" y1="330" x2="960" y2="330" stroke="#2A2623" stroke-opacity="0.35" stroke-width="1"/>
  <text x="40" y="348" class="font-mono" fill="#88837D" font-size="10.5">INSTRUMENT // GITHUB.COM/{username.upper()} · {total_count} CONTRIBUTIONS IN THE LAST YEAR</text>
  <text x="872" y="348" text-anchor="end" class="font-mono" fill="#88837D" font-size="10.5">LUMINOSITY SCALE</text>
  <rect x="884" y="338" width="12" height="12" rx="2" fill="#111111" stroke="#2A2623"/>
  <rect x="900" y="338" width="12" height="12" rx="2" fill="#4A140D"/>
  <rect x="916" y="338" width="12" height="12" rx="2" fill="#A83220"/>
  <rect x="932" y="338" width="12" height="12" rx="2" fill="#FF8C32"/>
  <rect x="948" y="338" width="12" height="12" rx="2" fill="#FFB45C"/>

  <line x1="0" y1="379" x2="1000" y2="379" stroke="#2A2623" stroke-opacity="0.45" stroke-width="1"/>
</svg>
"""
    ET.fromstring(svg.encode("utf-8"))
    return svg


def main() -> int:
    total_count, days = fetch_contributions(USERNAME)
    svg = build_svg(USERNAME, total_count, days)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Updated {OUT_PATH} for '{USERNAME}' ({total_count} contributions across {len(days)} days).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

