#!/usr/bin/env python3
"""Build the SVG cards used by profile/README.md (dark and light variants).

Three cards are written to ``assets/``:

* ``hero-*.svg``    static headline, no external data.
* ``score-*.svg``   score ring and per-category points from a LIVE audit of
                    geoready.dev, run with the open-source engine
                    (``geo audit --format json``).
* ``project-*.svg`` stats, star history and latest releases of
                    Auriti-Labs/geo-optimizer-skill (GitHub API plus data/stars-monthly.json).

Standard library only. If a data source fails, the matching card is left as it
was and a workflow warning is printed, so a bad day never publishes a broken
image. Fonts (OFL) are embedded from ``scripts/fonts`` so the SVGs render the
same inside an <img> tag, where no external font can load.

Usage:
    GITHUB_TOKEN=... python scripts/build_assets.py [--audit-json FILE]
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import math
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"
REPO = "Auriti-Labs/geo-optimizer-skill"
AUDIT_URL = "https://geoready.dev"

# Colours are the GeoReady app tokens (frontend/src/styles/global.css).
THEMES = {
    "dark": dict(bg="#090C0C", card="#0D1212", card2="#111818", line="#1F2929", line2="#2C3B3B",
                 ink="#E8F0EF", ink2="#A3B3B1", ink3="#74878A", accent="#2DD4BF", deep="#0D9488", glow=0.16),
    "light": dict(bg="#F4F6F6", card="#FFFFFF", card2="#F4F6F6", line="#DDE3E2", line2="#C5CFCE",
                  ink="#0A1514", ink2="#3F5456", ink3="#66797B", accent="#0D9488", deep="#0D9488", glow=0.10),
}

# Rubric categories in README order: (audit key, label, rim tag)
CATS = [
    ("google_ai", "Google AI readiness", "GAI"), ("robots", "Robots.txt", "ROB"),
    ("schema", "Schema JSON-LD", "SCH"), ("content", "Content", "CNT"),
    ("brand_entity", "Brand & Entity", "BRD"), ("meta", "Meta tags", "META"),
    ("llms", "llms.txt", "LLM"), ("signals", "Signals", "SIG"), ("ai_discovery", "AI Discovery", "DISC"),
]

# ------------------------------------------------------------------ helpers
esc = html.escape


def font_face(family: str, file: str, style: str = "normal", weight: str = "400 700") -> str:
    data = base64.b64encode((FONTS / file).read_bytes()).decode()
    return (f"@font-face{{font-family:'{family}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


FACES = {
    "geist": lambda: font_face("Geist", "geist.woff2"),
    "mono": lambda: font_face("Geist Mono", "geist-mono.woff2", weight="400 600"),
    "serif": lambda: font_face("Instrument Serif", "instrument-serif.woff2", weight="400"),
    "serif-i": lambda: font_face("Instrument Serif", "instrument-serif-italic.woff2", style="italic", weight="400"),
}
SANS = "Geist, ui-sans-serif, system-ui, sans-serif"
MONO = "'Geist Mono', ui-monospace, Menlo, Consolas, monospace"
SERIF = "'Instrument Serif', Georgia, 'Times New Roman', serif"


def frame(w: int, h: int, t: dict, title: str, desc: str, faces: list[str], css: str, body: str) -> str:
    """Wrap a card: rounded panel, embedded fonts, accessible title and description."""
    fonts = "".join(FACES[f]() for f in faces)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-labelledby="t d"><title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>'
            f'<style>{fonts}{css}</style>'
            f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="6" fill="{t["bg"]}" stroke="{t["line"]}"/>'
            f'{body}</svg>')


def polar(cx: float, cy: float, r: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def fmt_date(iso: str) -> str:
    d = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return f"{d.day} {d.strftime('%b')}"


# ------------------------------------------------------------------ hero
def hero(t: dict) -> str:
    css = (f".e{{font:500 12px {MONO};letter-spacing:.16em;fill:{t['ink3']}}}"
           f".h{{font:400 58px {SERIF};fill:{t['ink']};letter-spacing:-.01em}}"
           f".h i{{font-style:italic;fill:{t['accent']}}}"
           f".s{{font:400 17px {SANS};fill:{t['ink2']}}}")
    body = (f'<defs><radialGradient id="g" cx="0" cy="0" r="1" gradientTransform="translate(160 -20) scale(520 300)">'
            f'<stop stop-color="{t["deep"]}" stop-opacity="{t["glow"]}"/><stop offset="1" stop-color="{t["deep"]}" stop-opacity="0"/></radialGradient></defs>'
            f'<rect x="1" y="1" width="898" height="318" rx="5" fill="url(#g)"/>'
            '<g transform="translate(44 36) scale(.92)"><rect width="48" height="48" rx="11" fill="#0D9488"/>'
            '<path d="M11.74 13.71 A16 16 0 1 1 11.74 34.29" fill="none" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/>'
            '<path d="M8 24 C12 14 18 34 24 24 C30 14 36 34 40 24" fill="none" stroke="#fff" stroke-width="2.1" stroke-linecap="round" stroke-opacity=".72"/></g>'
            '<text class="e" x="102" y="63">AURITI LABS</text>'
            '<text class="h" x="44" y="172">Make your website</text>'
            '<text class="h" x="44" y="236"><tspan font-style="italic" fill="%s">readable</tspan> for AI answer engines.</text>' % t["accent"] +
            '<text class="s" x="44" y="284">The open-source engine that scores how ready a site is for AI answer engines, and writes the fixes.</text>')
    return frame(900, 320, t, "Auriti Labs",
                 "Make your website readable for AI answer engines. Open-source tools for AI search visibility.",
                 ["serif", "serif-i", "mono", "geist"], css, body)


# ------------------------------------------------------------------ score ring
def score_card(t: dict, audit: dict, engine: str) -> str:
    sb, smax = audit["score_breakdown"], audit["score_max"]
    rows = [(label, tag, int(sb.get(k, 0)), int(smax[k])) for k, label, tag in CATS]
    total, band = int(audit["score"]), str(audit["band"]).title()
    CX = CY = 160
    R_ARC = 92
    C = 2 * math.pi * R_ARC
    GAP = 2.4
    css = (f".t{{stroke:{t['line2']};stroke-width:1.4;stroke-linecap:round}}.t.on{{stroke:{t['accent']}}}"
           f".at{{fill:none;stroke:{t['line']}}}.af{{fill:none;stroke:{t['deep']}}}"
           f".rim{{font:500 8.5px {MONO};letter-spacing:.06em;fill:{t['ink3']}}}"
           f".sw{{opacity:0;transform-origin:{CX}px {CY}px}}"
           f".big{{font:400 72px {SERIF};fill:{t['ink']}}}.band{{font:500 11px {MONO};letter-spacing:.16em;fill:{t['accent']}}}"
           f".sub{{font:400 11px {MONO};fill:{t['ink3']}}}"
           f".n{{font:400 14px {SANS};fill:{t['ink']}}}.v{{font:500 13px {MONO};fill:{t['ink2']}}}"
           f".cap{{font:500 11px {MONO};letter-spacing:.12em;fill:{t['ink3']}}}.foot{{font:400 12px {MONO};fill:{t['ink3']}}}"
           # Motion only for people who allow it; the resting state is already complete.
           f"@media (prefers-reduced-motion:no-preference){{.t.on{{animation:lit .3s backwards}}"
           f".af{{animation:grow .8s cubic-bezier(.2,.7,.2,1) backwards}}.sw{{animation:sweep 2s linear 1 both}}"
           f".fade{{animation:fade .8s 1.5s backwards}}}}"
           f"@keyframes lit{{from{{stroke:{t['line2']}}}}}@keyframes grow{{from{{stroke-dasharray:0 {C:.1f}}}}}"
           f"@keyframes fade{{from{{opacity:0}}}}"
           f"@keyframes sweep{{0%{{transform:rotate(0);opacity:1}}94%{{opacity:1}}100%{{transform:rotate(360deg);opacity:0}}}}")
    ring, start = [], 0
    for label, tag, got, mx in rows:
        for k in range(mx):                                   # one tick per rubric point
            p = start + k
            a = p * 3.6 - 90
            x1, y1 = polar(CX, CY, 112, a)
            x2, y2 = polar(CX, CY, 124 if k == 0 else 119, a)
            on = " on" if k < got else ""
            style = f' style="animation-delay:{p * 0.02:.2f}s"' if on else ""
            ring.append(f'<line class="t{on}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"{style}/>')
        length = (mx / 100) * C - GAP
        off = -((start / 100) * C + GAP / 2)
        common = f'cx="{CX}" cy="{CY}" r="{R_ARC}" stroke-width="11" transform="rotate(-90 {CX} {CY})" stroke-dashoffset="{off:.1f}"'
        ring.append(f'<circle class="at" {common} stroke-dasharray="{length:.1f} {C:.1f}"/>')
        if got:
            ring.append(f'<circle class="af" {common} stroke-dasharray="{(got / mx) * length:.1f} {C:.1f}" style="animation-delay:{start * 0.02:.2f}s"/>')
        lx, ly = polar(CX, CY, 142, (start + mx / 2) * 3.6 - 90)
        ring.append(f'<text class="rim" x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" dominant-baseline="middle">{tag}</text>')
        start += mx
    # Sweep: a bright head with a fading trail, turning once clockwise from 12 o'clock
    sweep = []
    for i in range(14):
        a0, a1 = -90 - (i + 1) * 2.2, -90 - i * 2.2
        p = [polar(CX, CY, 86, a0), polar(CX, CY, 128, a0), polar(CX, CY, 128, a1), polar(CX, CY, 86, a1)]
        sweep.append(f'<path d="M{p[0][0]:.1f} {p[0][1]:.1f}L{p[1][0]:.1f} {p[1][1]:.1f}A128 128 0 0 1 {p[2][0]:.1f} {p[2][1]:.1f}'
                     f'L{p[3][0]:.1f} {p[3][1]:.1f}A86 86 0 0 0 {p[0][0]:.1f} {p[0][1]:.1f}Z" fill="{t["accent"]}" fill-opacity="{0.34 * (1 - i / 14):.2f}"/>')
    hx1, hy1 = polar(CX, CY, 86, -90)
    hx2, hy2 = polar(CX, CY, 128, -90)
    sweep.append(f'<line x1="{hx1:.1f}" y1="{hy1:.1f}" x2="{hx2:.1f}" y2="{hy2:.1f}" stroke="{t["accent"]}" stroke-width="1.6"/>')
    centre = (f'<g class="fade"><text class="big" x="{CX}" y="{CY + 14}" text-anchor="middle">{total}</text>'
              f'<text class="band" x="{CX}" y="{CY + 38}" text-anchor="middle">{esc(band.upper())}</text>'
              f'<text class="sub" x="{CX}" y="{CY + 56}" text-anchor="middle">out of 100</text></g>')
    # Legend: one row per category
    legend = [f'<text class="cap" x="470" y="62">CATEGORY</text><text class="cap" x="858" y="62" text-anchor="end">POINTS</text>']
    for i, (label, _tag, got, mx) in enumerate(rows):
        y = 92 + i * 36
        legend.append(f'<line x1="470" x2="858" y1="{y - 22}" y2="{y - 22}" stroke="{t["line"]}"/>')
        legend.append(f'<text class="n" x="470" y="{y}">{esc(label)}</text>')
        legend.append(f'<rect x="700" y="{y - 9}" width="90" height="4" rx="2" fill="{t["line"]}"/>'
                      f'<rect x="700" y="{y - 9}" width="{90 * got / mx:.1f}" height="4" rx="2" fill="{t["deep"]}"/>')
        legend.append(f'<text class="v" x="858" y="{y}" text-anchor="end">{got}/{mx}</text>')
    when = dt.datetime.fromisoformat(audit["timestamp"]).strftime("%-d %b %Y")
    foot = f'<text class="foot" x="40" y="428">Live audit of geoready.dev, {when}. Engine {esc(engine)}, rubric v{audit.get("score_version", "?")}.</text>'
    body = (f'<svg x="40" y="30" width="380" height="380" viewBox="0 0 320 320" overflow="visible">{"".join(ring)}'
            f'<g class="sw">{"".join(sweep)}</g>{centre}</svg>{"".join(legend)}{foot}')
    return frame(900, 450, t, f"GEO score of geoready.dev: {total} out of 100, {band}",
                 "Ring of the nine rubric categories, one tick per point, followed by the points earned in each category. "
                 + "; ".join(f"{l} {g}/{m}" for l, _, g, m in rows),
                 ["serif", "mono", "geist"], css, body)


# ------------------------------------------------------------------ project card
def project_card(t: dict, d: dict) -> str:
    css = (f".v{{font:600 26px {MONO};fill:{t['ink']};letter-spacing:-.02em}}.l{{font:400 12px {SANS};fill:{t['ink3']}}}"
           f".cap{{font:500 11px {MONO};letter-spacing:.12em;fill:{t['ink3']}}}.ax{{font:400 10px {MONO};fill:{t['ink3']}}}"
           f".tag{{font:400 13px {MONO};fill:{t['ink']}}}.dt{{font:400 12px {MONO};fill:{t['ink3']}}}.end{{font:600 12px {MONO};fill:{t['accent']}}}"
           f"@media (prefers-reduced-motion:no-preference){{.ln{{stroke-dasharray:1200;animation:draw 1.6s ease-out backwards}}}}"
           f"@keyframes draw{{from{{stroke-dashoffset:1200}}}}")
    stats = [(f"{d['stars']:,}", "GitHub stars"), (f"{d['forks']:,}", "forks"),
             (d["releases"][0][0], f"latest release, {d['releases'][0][1]}"), (d["license"], "license")]
    out = []
    for i, (v, lab) in enumerate(stats):
        x = 24 + i * 216
        out.append(f'<rect x="{x}" y="24" width="204" height="76" rx="6" fill="{t["card"]}" stroke="{t["line"]}"/>'
                   f'<text class="v" x="{x + 16}" y="62">{esc(v)}</text><text class="l" x="{x + 16}" y="84">{esc(lab)}</text>')
    # Star chart: one scale for gridlines, labels and marks
    months = d["months"]                                      # [(label, cumulative)]
    ymax = max(400, math.ceil(months[-1][1] / 400) * 400)
    X0, X1, Y0, Y1 = 74, 566, 304, 160
    X = lambda i: X0 + i / (len(months) - 1) * (X1 - X0)
    Y = lambda v: Y0 - v / ymax * (Y0 - Y1)
    out.append(f'<rect x="24" y="116" width="560" height="224" rx="6" fill="{t["card"]}" stroke="{t["line"]}"/>'
               f'<text class="cap" x="40" y="142">STARS, CUMULATIVE</text><text class="ax" x="568" y="142" text-anchor="end">{esc(d["span"])}</text>')
    for k in range(5):
        v = ymax * k / 4
        out.append(f'<line x1="{X0}" x2="{X1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{t["line"]}"/>'
                   f'<text class="ax" x="{X0 - 8}" y="{Y(v) + 3:.1f}" text-anchor="end">{int(v):,}</text>')
    for i, (lab, _) in enumerate(months):
        if i % 2 == 0 or i == len(months) - 1:
            out.append(f'<text class="ax" x="{X(i):.1f}" y="324" text-anchor="middle">{esc(lab)}</text>')
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(months))
    out.append(f'<polygon points="{X(0):.1f},{Y(0):.1f} {pts} {X(len(months) - 1):.1f},{Y(0):.1f}" fill="{t["accent"]}" fill-opacity=".10"/>'
               f'<polyline class="ln" points="{pts}" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linejoin="round"/>'
               f'<circle cx="{X(len(months) - 1):.1f}" cy="{Y(months[-1][1]):.1f}" r="4" fill="{t["accent"]}"/>'
               f'<text class="end" x="{X(len(months) - 1) - 10:.1f}" y="{Y(months[-1][1]) - 10:.1f}" text-anchor="end">{months[-1][1]:,}</text>')
    # Latest releases
    out.append(f'<rect x="600" y="116" width="276" height="224" rx="6" fill="{t["card"]}" stroke="{t["line"]}"/>'
               f'<text class="cap" x="616" y="142">LATEST RELEASES</text>')
    for i, (tag, date) in enumerate(d["releases"][:6]):
        y = 176 + i * 26
        fill = t["accent"] if i == 0 else t["line2"]
        out.append(f'<circle cx="620" cy="{y - 4}" r="3.5" fill="{fill}"/><text class="tag" x="636" y="{y}">{esc(tag)}</text>'
                   f'<text class="dt" x="860" y="{y}" text-anchor="end">{esc(date)}</text>')
        if i:
            out.append(f'<line x1="616" x2="860" y1="{y - 19}" y2="{y - 19}" stroke="{t["line"]}"/>')
    return frame(900, 364, t, f"{REPO} on GitHub",
                 f"{d['stars']:,} stars, {d['forks']:,} forks, latest release {d['releases'][0][0]}, {d['license']} license. "
                 "Cumulative star history by month and the six most recent releases.",
                 ["mono", "geist"], css, "".join(out))


# ------------------------------------------------------------------ data sources
def gh_get(path: str, accept: str = "application/vnd.github+json"):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={"Accept": accept, "User-Agent": "auriti-labs-profile-assets"})
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:                     # name the failing call in the warning
        raise RuntimeError(f"{path}: HTTP {exc.code}") from exc


# Star history lives in data/stars-monthly.json as {"YYYY-MM": stars at the end of that month}.
# The dated stargazers endpoint rejects the workflow's token (403), so the daily job only
# overwrites the current month with today's count and commits the file. A month in which the
# job never ran is drawn flat (shortcut: repair it with --rebuild-stars from a user token).
STARS_CACHE = ROOT / "data" / "stars-monthly.json"


def next_month(key: str) -> str:
    y, m = int(key[:4]), int(key[5:])
    return f"{y + 1}-01" if m == 12 else f"{y}-{m + 1:02d}"


def month_label(key: str) -> str:
    y, m = int(key[:4]), int(key[5:])
    return dt.date(y, m, 1).strftime("%b") + (f" {y}" if m == 1 else "")


def update_star_cache(stars_now: int, today: dt.date) -> dict[str, int]:
    cache = json.loads(STARS_CACHE.read_text())
    cur = today.strftime("%Y-%m")
    key = max(cache)
    while key < cur:                                          # carry the last value over skipped months
        nxt = next_month(key)
        cache.setdefault(nxt, cache[key])
        key = nxt
    cache[cur] = stars_now
    STARS_CACHE.write_text(json.dumps(dict(sorted(cache.items())), indent=1) + "\n")
    return dict(sorted(cache.items()))


def rebuild_star_cache() -> None:
    """Rebuild the whole history from the dated stargazers endpoint (needs a user token)."""
    stamps, page = [], 1
    while True:                                               # 100 stargazers per page
        chunk = gh_get(f"repos/{REPO}/stargazers?per_page=100&page={page}", "application/vnd.github.star+json")
        stamps += [c["starred_at"][:7] for c in chunk]
        if len(chunk) < 100:
            break
        page += 1
    cache, key, cum = {}, min(stamps), 0
    while key <= max(stamps):
        cum += stamps.count(key)
        cache[key] = cum
        key = next_month(key)
    STARS_CACHE.parent.mkdir(exist_ok=True)
    STARS_CACHE.write_text(json.dumps(cache, indent=1) + "\n")


def load_github() -> dict:
    repo = gh_get(f"repos/{REPO}")
    today = dt.date.today()
    cache = update_star_cache(repo["stargazers_count"], today)
    first = min(cache)
    rels = [r for r in gh_get(f"repos/{REPO}/releases?per_page=30") if not r["draft"] and not r["prerelease"]]
    rels.sort(key=lambda r: r["published_at"], reverse=True)
    return dict(stars=repo["stargazers_count"], forks=repo["forks_count"],
                license=(repo.get("license") or {}).get("spdx_id") or "n/a",
                months=[(month_label(k), v) for k, v in cache.items()],
                span=f"{dt.date(int(first[:4]), int(first[5:]), 1).strftime('%b %Y')} to {today.day} {today.strftime('%b %Y')}",
                releases=[(r["tag_name"], fmt_date(r["published_at"])) for r in rels[:6]])


def load_audit(path: str | None) -> dict:
    if path:
        data = json.loads(Path(path).read_text())
    else:
        exe = os.environ.get("GEO_CMD") or shutil.which("geo")
        if not exe:
            raise RuntimeError("the `geo` command is not installed")
        out = subprocess.run([exe, "audit", "--url", AUDIT_URL, "--format", "json"], capture_output=True, text=True, timeout=180)
        data = json.loads(out.stdout)
    if data.get("error") or "score_breakdown" not in data:
        raise RuntimeError(f"audit failed: {data.get('error')}")
    return data


# ------------------------------------------------------------------ main
def write(name: str, make) -> None:
    for theme, t in THEMES.items():
        (ASSETS / f"{name}-{theme}.svg").write_text(make(t), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-json", help="use a saved audit instead of running one")
    ap.add_argument("--rebuild-stars", action="store_true", help="rebuild data/stars-monthly.json from the API, then exit")
    args = ap.parse_args()
    if args.rebuild_stars:
        rebuild_star_cache()
        return 0
    ASSETS.mkdir(exist_ok=True)
    write("hero", hero)
    try:
        audit = load_audit(args.audit_json)
        try:
            engine = metadata.version("geo-optimizer-skill")
        except metadata.PackageNotFoundError:
            engine = "unknown"
        write("score", lambda t: score_card(t, audit, engine))
    except Exception as exc:                                  # keep yesterday's card
        print(f"::warning::score card not updated: {exc}")
    try:
        data = load_github()
        write("project", lambda t: project_card(t, data))
    except Exception as exc:
        print(f"::warning::project card not updated: {exc}")
    return 0  # a data hiccup must not fail the schedule; the warning above is the signal


if __name__ == "__main__":
    sys.exit(main())
