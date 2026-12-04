"""Render every graphic into dist/ and regenerate README.md.

Usage: python3 scripts/build.py [--site-out DIR]
  --site-out  also copy the website assets (explain window, activity panel) into DIR.

Every graphic is a dark window. The hero runs a short ProtoSleepNet explanation on four
synthetic 30 s epochs; the activity panel scores a year of GitHub contributions like a night.
"""

import base64
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).parent))
import kit  # noqa: E402
import sleep  # noqa: E402
import sync_site  # noqa: E402
from kit import P, STAGE_COLOR, HEAT  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
RAW = "https://raw.githubusercontent.com/guidogagl/guidogagl/output"
USER = "guidogagl"

# ---------------------------------------------------------------- timing (one loop = 4 epochs)
SLOT = 6.0
SLOTS = [  # stage, epoch, clock, confidence, prototype, pattern, similarity, AASM rule
    ("W", 12, "00:06:00", 0.91, 3, "posterior alpha, eyes closed", 0.86, "alpha in > 50% of the epoch"),
    ("N2", 214, "01:47:00", 0.94, 17, "spindle + K-complex", 0.88, "K-complex or spindle present"),
    ("N3", 388, "03:14:00", 0.97, 31, "high-amplitude slow waves", 0.91, "slow waves in >= 20% of the epoch"),
    ("R", 601, "05:00:30", 0.89, 42, "sawtooth waves", 0.83, "sawtooth waves, low chin EMG"),
]
D = SLOT * len(SLOTS)
STAGE_NAME = {"W": "Wake", "N1": "N1", "N2": "N2", "N3": "N3", "R": "REM"}


def _kt(times):
    return ";".join(f"{min(max(t / D, 0), 1):.4f}" for t in times)


def vis(i, on, off=5.7, fade=0.25):
    """Opacity animation: visible inside slot i from `on` to `off` seconds."""
    s = i * SLOT
    return (f'<animate attributeName="opacity" values="0;0;1;1;0;0" '
            f'keyTimes="{_kt([0, s + on, s + on + fade, s + off, s + off + 0.2, D])}" '
            f'dur="{D:g}s" repeatCount="indefinite"/>')


def wipe(i, on, dur, full, attr="width", start=0):
    s = i * SLOT
    return (f'<animate attributeName="{attr}" values="{start};{start};{full};{full}" '
            f'keyTimes="{_kt([0, s + on, s + on + dur, D])}" dur="{D:g}s" repeatCount="indefinite"/>')


def tspan(s, cls, weight=400):
    return f'<tspan class="{cls}" font-weight="{weight}">{escape(s)}</tspan>'


def line(x, y, parts, size=13):
    return f'<text x="{x}" y="{y}" font-size="{size}" class="mono" xml:space="preserve">{"".join(parts)}</text>'


# ---------------------------------------------------------------- the explain panel
def run_panel(w, uid):
    """ProtoSleepNet explaining four epochs, one after another. Local coordinates, width w."""
    by, bh = 40, 104
    mid, amp = by + bh / 2, 44
    out = [line(0, 16, [tspan("$ ", "accent", 700), tspan("protosleepnet explain ", "ink"),
                        tspan("guidogagl.edf --channel C4-M1" if w > 600 else "guidogagl.edf", "soft")])]
    # EEG box, grid, time axis
    out.append(f'<rect x="0" y="{by}" width="{w}" height="{bh}" rx="6" fill="{P["bar"]}" stroke="{P["line"]}"/>')
    for k in (1, 2):
        x = w * k / 3
        out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{by + 1}" y2="{by + bh - 1}" stroke="{P["line"]}" stroke-dasharray="2 4"/>')
    for k in range(4):
        out.append(kit.text(min(max(w * k / 3, 8), w - 10), by + bh + 15, f"{10 * k} s", 10.5, "dim mono", 400,
                            "start" if k == 0 else "end" if k == 3 else "middle"))
    ly = by + bh + 44
    n = 520 if w > 600 else 420
    for i, (st, ep, clock, conf, proto, pattern, sim, rule) in enumerate(SLOTS):
        col = STAGE_COLOR[st]
        sig, events = sleep.epoch(st, n=n)
        d = kit.path([(w * k / (n - 1), mid - amp * v) for k, v in enumerate(sig)])
        g = [f'<g opacity="0">{vis(i, 0.05)}']
        g.append(kit.text(w, 16, f"epoch {ep} · {clock}", 12, "soft mono", 400, "end"))
        # the trace draws in, with a cursor at its head
        g.append(f'<clipPath id="{uid}d{i}"><rect x="0" y="{by}" width="0" height="{bh}">{wipe(i, 0.05, 1.6, w)}</rect></clipPath>')
        g.append(f'<path d="{d}" fill="none" stroke="{P["ink"]}" stroke-opacity="0.85" stroke-width="1.2" '
                 f'stroke-linejoin="round" clip-path="url(#{uid}d{i})"/>')
        g.append(f'<line x1="0" x2="0" y1="{by + 2}" y2="{by + bh - 2}" stroke="{P["accent"]}" stroke-width="1.5" opacity="0">'
                 f'{wipe(i, 0.05, 1.6, w, "x1")}{wipe(i, 0.05, 1.6, w, "x2")}{vis(i, 0.05, 1.65, 0.05)}</line>')
        # the evidence lights up
        rects = "".join(f'<rect x="{w * a / 30:.1f}" y="{by}" width="{w * (b - a) / 30:.1f}" height="{bh}"/>' for a, b, _ in events)
        ev = [f'<g opacity="0">{vis(i, 1.9)}', f'<clipPath id="{uid}e{i}">{rects}</clipPath>']
        for a, b, lab in events:
            x = w * a / 30
            ev.append(f'<rect x="{x:.1f}" y="{by}" width="{w * (b - a) / 30:.1f}" height="{bh}" fill="{col}" fill-opacity="0.13"/>')
            ev.append(f'<line x1="{x:.1f}" x2="{w * b / 30:.1f}" y1="{by + 0.5}" y2="{by + 0.5}" stroke="{col}" stroke-width="2"/>')
            ev.append(kit.text(round(x + 5, 1), by + 15, lab, 10.5, "mono", 500, extra=f'fill="{col}"'))
        ev.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="1.9" stroke-linejoin="round" clip-path="url(#{uid}e{i})"/>')
        g.append("".join(ev) + "</g>")
        # the readout, line by line
        bw = 150 if w > 600 else 110
        rows = [
            (2.5, [tspan("stage  ", "dim"), f'<tspan fill="{col}" font-weight="700">{STAGE_NAME[st]:<4}</tspan>']),
            (3.2, [tspan("proto  ", "dim"), tspan(f"#{proto:<3}", "accent", 600), tspan(pattern, "ink"),
                   tspan(f"   sim {sim:.2f}", "soft") if w > 600 else ""]),
            (3.9, [tspan("rule   ", "dim"), tspan("AASM ", "teal", 600), tspan(rule, "ink"), tspan("  ✓", "ok", 700)]),
        ]
        for r, (t, parts) in enumerate(rows):
            y = ly + 26 * r
            g.append(f'<clipPath id="{uid}r{i}{r}"><rect x="-2" y="{y - 14}" width="0" height="20">{wipe(i, t, 0.45, w + 4)}</rect></clipPath>'
                     f'<g clip-path="url(#{uid}r{i}{r})">{line(0, y, parts)}</g>')
        bx = 108
        g.append(f'<rect x="{bx}" y="{ly - 10}" width="{bw}" height="10" rx="3" fill="{P["line"]}" opacity="0">{vis(i, 2.5)}</rect>'
                 f'<rect x="{bx}" y="{ly - 10}" width="0" height="10" rx="3" fill="{col}">{wipe(i, 2.6, 0.6, round(bw * conf, 1))}</rect>'
                 f'<text x="{bx + bw + 10}" y="{ly}" font-size="13" class="ink mono" opacity="0">{conf:.2f}{vis(i, 3.1)}</text>')
        out.append("".join(g) + "</g>")
    # the night so far: one block per epoch, the active one lit and filling up
    ny = ly + 3 * 26 + 8
    out.append(kit.text(0, ny + 15, "night", 12, "dim mono"))
    bw = (w - 64) / len(SLOTS)
    for i, (st, *_r) in enumerate(SLOTS):
        x, col = 64 + i * bw, STAGE_COLOR[st]
        out.append(f'<rect x="{x:.1f}" y="{ny}" width="{bw - 8:.1f}" height="22" rx="5" fill="{col}" fill-opacity="0.1" stroke="{P["line"]}"/>'
                   f'<rect x="{x:.1f}" y="{ny}" width="{bw - 8:.1f}" height="22" rx="5" fill="{col}" fill-opacity="0.22" stroke="{col}" opacity="0">{vis(i, 0.05, 5.8)}</rect>'
                   f'<rect x="{x:.1f}" y="{ny + 19}" width="0" height="3" fill="{col}">{wipe(i, 0.05, 5.7, round(bw - 8, 1))}</rect>'
                   + kit.text(round(x + 10, 1), ny + 15, f"{STAGE_NAME[st]}", 11.5, "mono", 600, extra=f'fill="{col}"'))
    return "".join(out)


PANEL_H = 40 + 104 + 44 + 3 * 26 + 8 + 22  # 296

# ---------------------------------------------------------------- hero
ROLE = "Young Research Group Leader"
PLACE = "Medical AI · JKU Linz"
TAGLINE = "Sleep models that show their evidence."
KV = [("lab", "XMAI · Linz · Leuven · Pisa"), ("stack", "PyTorch · PhysioEx"),
      ("focus", "explainable sleep staging, clinical EEG"), ("now", "ProtoSleepNet, npj Digital Medicine")]
TITLE = (f"Guido Gagliardi. {ROLE}, {PLACE}. {TAGLINE} Animation: ProtoSleepNet explains four "
         "synthetic EEG epochs (Wake, N2, N3, REM) with the prototype and AASM rule behind each stage.")


def portrait(cx, cy, r):
    """Round photo with an accent ring (website hero only: GitHub already shows the avatar)."""
    return (f'<clipPath id="ph"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
            f'<circle cx="{cx}" cy="{cy}" r="{r + 9}" fill="{P["accent"]}" fill-opacity="0.12"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r + 4}" fill="none" stroke="{P["accent"]}" stroke-width="2"/>'
            f'<image x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" href="{_img64(ROOT / "assets/photo.jpg")}" '
            f'clip-path="url(#ph)"/>')


def identity(x, y, size=46, width=420, photo=False):
    if photo:  # photo left, name block beside it, the rest below
        out = [portrait(x + 52, y - 4, 52),
               f'<text x="{x + 128}" y="{y - 6}" font-size="34" class="ink"><tspan font-weight="700">Guido</tspan>'
               f'<tspan font-weight="300"> Gagliardi</tspan></text>',
               kit.text(x + 129, y + 22, ROLE, 16, "ink", 500), kit.text(x + 129, y + 44, PLACE, 15, "soft"),
               kit.text(x + 1, y + 98, TAGLINE, 15, "accent", 500)]
    else:
        out = [f'<text x="{x}" y="{y}" font-size="{size}" class="ink"><tspan font-weight="700">Guido</tspan>'
               f'<tspan font-weight="300"> Gagliardi</tspan></text>',
               kit.text(x + 1, y + 38, ROLE, 18, "ink", 500), kit.text(x + 1, y + 63, PLACE, 17, "soft"),
               kit.text(x + 1, y + 98, TAGLINE, 15, "accent", 500)]
    for k, (key, val) in enumerate(KV):
        yy = y + 140 + 25 * k
        out.append(f'<clipPath id="kv{k}"><rect x="{x - 2}" y="{yy - 15}" width="0" height="21">'
                   f'<animate attributeName="width" from="0" to="{width}" begin="{0.4 + 0.35 * k:.2f}s" dur="0.5s" fill="freeze"/>'
                   f'</rect></clipPath><g clip-path="url(#kv{k})">'
                   + line(x + 1, yy, [tspan(f"{key:<7}", "dim"), tspan(val, "ink")]) + "</g>")
    return "".join(out)


def hero(photo=False):
    w, h = 1200, 396
    body = (kit.window(w, h, "guidogagl.edf · protosleepnet explain", "synthetic EEG · 30 s epochs")
            + identity(40, 112, photo=photo)
            + f'<line x1="478" x2="478" y1="62" y2="{h - 28}" stroke="{P["line"]}"/>'
            + f'<g transform="translate(506 64)">{run_panel(658, "h")}</g>')
    return kit.svg(w, h, body, TITLE)


def hero_mobile(photo=False):
    w, h = 600, 380 + PANEL_H + 26
    body = (kit.window(w, h, "guidogagl.edf", "synthetic EEG")
            + identity(30, 100, 40, 540) + (portrait(500, 112, 56) if photo else "")
            + f'<line x1="30" x2="{w - 30}" y1="352" y2="352" stroke="{P["line"]}"/>'
            + f'<g transform="translate(30 380)">{run_panel(540, "m")}</g>')
    return kit.svg(w, h, body, TITLE)


def site_explain():
    """Website: the explain window alone."""
    w, h = 760, PANEL_H + 84
    body = (kit.window(w, h, "guidogagl.edf · protosleepnet explain", "synthetic EEG")
            + f'<g transform="translate(26 58)">{run_panel(708, "s")}</g>')
    return kit.svg(w, h, body, "ProtoSleepNet explains four synthetic EEG epochs: the evidence on the trace, "
                   "the matched prototype and the AASM rule behind each stage.")


# ---------------------------------------------------------------- link pills
def _glyph(kind):
    s = f'fill="none" stroke="{P["ink"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"'
    t = s.replace(P["ink"], P["teal"])
    return {
        "website": f'<circle cx="8" cy="8" r="7" {s}/><ellipse cx="8" cy="8" rx="3" ry="7" {s}/><path d="M1 8h14" {s}/>',
        "scholar": f'<path d="M1 6l7-4 7 4-7 4z" {s}/><path d="M4 8v4c2 2 6 2 8 0V8" {s}/>',
        "orcid": f'<circle cx="8" cy="8" r="7" {s}/><path d="M5.5 6v5.5M8 6v5.5h1.5a2.75 2.75 0 0 0 0-5.5H8" {s}/>'
                 f'<circle cx="5.5" cy="4" r="0.7" fill="{P["ink"]}"/>',
        "linkedin": f'<rect x="1" y="1" width="14" height="14" rx="3" {s}/><path d="M4.5 7v4.5M4.5 4.6v.1M7.5 11.5V7m0 2a2 2 0 0 1 4 0v2.5" {s}/>',
        "xmai": f'<rect x="1" y="1" width="6" height="6" rx="1.5" {t}/><rect x="9" y="1" width="6" height="6" rx="1.5" {s}/>'
                f'<rect x="1" y="9" width="6" height="6" rx="1.5" {s}/><rect x="9" y="9" width="6" height="6" rx="1.5" {s}/>',
        "email": f'<rect x="1" y="3" width="14" height="10" rx="2" {s}/><path d="M1.5 4l6.5 5 6.5-5" {s}/>',
    }[kind]


LINKS = [("website", "Website", "https://guidogagl.github.io", "W"),
         ("scholar", "Scholar", "https://scholar.google.com/citations?user=cHr99doAAAAJ", "N1"),
         ("orcid", "ORCID", "https://orcid.org/0000-0003-2020-6439", "N2"),
         ("linkedin", "LinkedIn", "https://www.linkedin.com/in/guido-gagliardi-5764b6121/", "N3"),
         ("xmai", "XMAI Lab", "https://github.com/xmai-lab", "R"),
         ("email", "Email", "mailto:guido.gagliardi@jku.at", "W")]


def pill(kind, label, stage):
    w = 50 + 7.4 * len(label)
    body = (f'<rect x="0.5" y="0.5" width="{w - 1:.1f}" height="33" rx="8" fill="{P["bg"]}" stroke="{P["line"]}"/>'
            f'<rect x="0.5" y="8" width="3" height="18" rx="1.5" fill="{STAGE_COLOR[stage]}"/>'
            f'<g transform="translate(15 9)">{_glyph(kind)}</g>' + kit.text(40, 21.5, label, 13, "ink", 500))
    return kit.svg(round(w), 34, body, label)


# ---------------------------------------------------------------- activity: heatmap + scoring sweep
def contributions():
    """The contribution calendar of the last year (GitHub GraphQL via gh; cached in data/)."""
    cache = ROOT / "data/contributions.json"
    q = ("query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{"
         "totalContributions weeks{contributionDays{date contributionCount}}}}}}")
    try:
        raw = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}", "-F", f"u={USER}"],
                             check=True, capture_output=True, text=True).stdout
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(raw)
    except Exception:
        raw = cache.read_text()
    cal = json.loads(raw)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [[(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in w["contributionDays"]]
             for w in cal["weeks"]]
    return cal["totalContributions"], weeks


def streaks(days):
    longest = cur = 0
    for _, c in days:
        cur = cur + 1 if c else 0
        longest = max(longest, cur)
    tail = days[:-1] if days and days[-1][1] == 0 else days  # today may still be empty
    current = 0
    for _, c in reversed(tail):
        if not c:
            break
        current += 1
    return longest, current


def activity():
    total, weeks = contributions()
    days = [d for w in weeks for d in w]
    nz = sorted(c for _, c in days if c)
    qs = [nz[min(len(nz) - 1, int(p * len(nz)))] for p in (0.25, 0.5, 0.75)] if nz else [1, 2, 3]
    level = lambda c: 0 if c == 0 else 1 + sum(c > q for q in qs)  # noqa: E731
    longest, current = streaks(days)
    wsum = [sum(c for _, c in w) for w in weeks]
    bi = max(range(len(wsum)), key=wsum.__getitem__)
    wz = sorted(s for s in wsum if s)
    t1, t2 = (wz[int(len(wz) / 3)], wz[int(2 * len(wz) / 3)]) if wz else (1, 2)
    depth = ["W" if s == 0 else "N1" if s <= t1 else "N2" if s <= t2 else "N3" for s in wsum]
    n3 = depth.count("N3")

    W, H = 1200, 318
    x0, y0, step, cell = 72, 92, 16, 12
    cols = len(weeks)
    hw = cols * step
    out = [kit.window(W, H, "~/guidogagl · a year of commits, scored like a night",
                      f"updated {days[-1][0].strftime('%d %b %Y')}")]
    out.append(f'<text x="{x0}" y="66" font-size="15"><tspan class="ink" font-weight="700">{total} contributions</tspan>'
               f'<tspan class="soft"> in the last year · one column per week, scored below as sleep depth</tspan></text>')
    # month and weekday labels
    seen = None
    for c, w in enumerate(weeks):
        m = w[-1][0].month
        if m != seen and w[-1][0].day <= 7 and c < cols - 1:
            out.append(kit.text(x0 + c * step, y0 - 8, w[-1][0].strftime("%b"), 10.5, "dim mono"))
        seen = m if w[-1][0].day <= 7 else seen
    for r, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(kit.text(x0 - 10, y0 + r * step + 10, lab, 10, "dim mono", 400, "end"))

    def cells():
        s = []
        for c, w in enumerate(weeks):
            for day, cnt in w:
                r = (day.weekday() + 1) % 7
                s.append(f'<rect x="{x0 + c * step}" y="{y0 + r * step}" width="{cell}" height="{cell}" rx="2.5" '
                         f'fill="{HEAT[level(cnt)]}"/>')
        return "".join(s)

    # sleep depth per week, as a stepped line
    rows = ["W", "N1", "N2", "N3"]
    hy0, rh = y0 + 7 * step + 22, 13
    ys = {s: hy0 + rows.index(s) * rh for s in rows}
    pts = []
    for c, s in enumerate(depth):
        pts += [(x0 + c * step, ys[s]), (x0 + (c + 1) * step - 4, ys[s])]
    hyp_d = kit.path(pts)
    segs = "".join(f'<line x1="{x0 + c * step}" x2="{x0 + (c + 1) * step - 4}" y1="{ys[s]}" y2="{ys[s]}" '
                   f'stroke="{STAGE_COLOR[s]}" stroke-width="3" stroke-linecap="round"/>' for c, s in enumerate(depth))
    for s in rows:
        out.append(kit.text(x0 - 10, ys[s] + 3.5, s, 10, "dim mono", 400, "end"))
        out.append(f'<line x1="{x0}" x2="{x0 + hw - 4}" y1="{ys[s]}" y2="{ys[s]}" stroke="{P["line"]}" stroke-dasharray="2 4"/>')

    # the sweep: everything left of the cursor is "scored" (bright), the rest waits
    sweep, hold = 14.0, 3.0
    T = sweep + hold
    f = sweep / T
    ktimes = f"0;{f:.4f};1"
    out.append(f'<g opacity="0.28">{cells()}</g>')
    out.append(f'<path d="{hyp_d}" fill="none" stroke="{P["soft"]}" stroke-opacity="0.25" stroke-width="1.2"/>')
    out.append(f'<clipPath id="sw"><rect x="{x0 - 2}" y="{y0 - 4}" width="0" height="{hy0 + 3 * rh + 12 - y0}">'
               f'<animate attributeName="width" values="0;{hw + 2};{hw + 2}" keyTimes="{ktimes}" dur="{T:g}s" repeatCount="indefinite"/>'
               f'</rect></clipPath>')
    out.append(f'<g clip-path="url(#sw)">{cells()}'
               f'<path d="{hyp_d}" fill="none" stroke="{P["soft"]}" stroke-opacity="0.6" stroke-width="1.2"/>{segs}</g>')
    out.append(f'<line x1="{x0 - 2}" x2="{x0 - 2}" y1="{y0 - 4}" y2="{hy0 + 3 * rh + 8}" stroke="{P["accent"]}" stroke-width="1.5" stroke-opacity="0.7">'
               + "".join(f'<animate attributeName="{a}" values="{x0 - 2};{x0 + hw};{x0 + hw}" keyTimes="{ktimes}" '
                         f'dur="{T:g}s" repeatCount="indefinite"/>' for a in ("x1", "x2")) + "</line>")
    # a glowing dot rides the hypnogram, in step with the cursor
    lens = [0.0]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        lens.append(lens[-1] + math.hypot(xb - xa, yb - ya))
    kp = [L / lens[-1] for L in lens] + [1.0]
    kt = [f * (x - x0) / (pts[-1][0] - x0) for x, _ in pts] + [1.0]
    kt[0] = 0.0
    out.append('<filter id="glow" x="-2" y="-2" width="5" height="5"><feGaussianBlur stdDeviation="3"/></filter>')
    motion = (f'<animateMotion path="{hyp_d}" keyPoints="{";".join(f"{v:.4f}" for v in kp)}" '
              f'keyTimes="{";".join(f"{v:.4f}" for v in kt)}" calcMode="linear" dur="{T:g}s" repeatCount="indefinite"/>')
    out.append(f'<circle r="6" fill="{P["accent"]}" filter="url(#glow)">{motion}</circle>'
               f'<circle r="2.6" fill="#ffffff">{motion}</circle>')

    # numbers on the right
    sx = x0 + hw + 40
    busiest = weeks[bi][0][0]
    stats = [("longest streak", f"{longest} days"), ("current streak", f"{current} days"),
             ("busiest week", f"{busiest.strftime('%d %b')} · {wsum[bi]}"), ("weeks in N3", f"{n3} of {cols}")]
    for k, (lab, val) in enumerate(stats):
        out.append(kit.text(sx, y0 + 4 + 52 * k, lab, 11, "dim mono"))
        out.append(kit.text(sx, y0 + 28 + 52 * k, val, 20, "ink", 650))
    out.append(kit.text(x0 + hw - 4 - 5 * 15 - 40, H - 16, "less", 10.5, "dim mono", 400, "end"))
    for k, c in enumerate(HEAT):
        out.append(f'<rect x="{x0 + hw - 4 - 5 * 15 - 32 + 15 * k}" y="{H - 26}" width="11" height="11" rx="2" fill="{c}"/>')
    out.append(kit.text(x0 + hw - 4, H - 16, "more", 10.5, "dim mono", 400, "end"))
    return kit.svg(W, H, "".join(out), f"GitHub activity of the last year: {total} contributions, longest streak "
                   f"{longest} days; a cursor scores the weeks and draws them as a hypnogram.")


# ---------------------------------------------------------------- news window
def md_plain(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return re.sub(r"\*+", "", s).replace(" · ", " · ").strip()


def headline(s):
    m = re.search(r"\*\*(.+?)\*\*", s)
    return m.group(1) if m else md_plain(s).split(",")[0]


def news_svg(items, w=1200, shown=5, per=6.0):
    """Latest news, one at a time; the sidebar shows where you are. Loops."""
    items = items[:shown]
    n = len(items)
    T = per * n
    side = 230 if w > 700 else 150
    rowh = 34
    h = max(34 + 18 + rowh * n + 18, 230)

    def show(k, off=per - 0.3):
        s0 = k * per
        kt = [0, s0 + 0.01, s0 + 0.3, s0 + off, s0 + off + 0.25, T]
        return (f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{";".join(f"{min(t / T, 1):.4f}" for t in kt)}" '
                f'dur="{T:g}s" repeatCount="indefinite"/>')
    out = [kit.window(w, h, "~/news", f"latest {n} · all on guidogagl.github.io"),
           f'<rect x="1" y="35" width="{side}" height="{h - 36}" fill="{P["bar"]}"/>',
           f'<line x1="{side + 1}" x2="{side + 1}" y1="35" y2="{h - 1}" stroke="{P["line"]}"/>']
    wrapc = 92 if w > 700 else 50
    for k, (d, body) in enumerate(items):
        date = dt.date.fromisoformat(d)
        y = 52 + rowh * k
        lab = date.strftime("%d %b %Y") if w > 700 else date.strftime("%b %Y")
        out.append(f'<circle cx="22" cy="{y + 12}" r="3" fill="{P["line"]}"/>')
        out.append(kit.text(36, y + 16.5, lab, 12, "dim mono"))
        out.append(f'<g opacity="0">{show(k)}<rect x="1" y="{y}" width="{side}" height="{rowh - 6}" fill="{P["bg"]}"/>'
                   f'<rect x="1" y="{y}" width="3" height="{rowh - 6}" fill="{P["accent"]}"/>'
                   f'<circle cx="22" cy="{y + 12}" r="3.5" fill="{P["accent"]}"/>'
                   + kit.text(36, y + 16.5, lab, 12, "ink mono", 600) + "</g>")
        # right pane
        px = side + 30
        pane = [kit.text(px, 74, date.strftime("%d %B %Y"), 12, "accent mono"),
                kit.text(px, 104, headline(body), 21 if w > 700 else 18, "ink", 700)]
        for j, ln in enumerate(kit.wrap(md_plain(body), wrapc)[:4]):
            pane.append(kit.text(px, 134 + 21 * j, ln, 14 if w > 700 else 13, "soft"))
        pane.append(f'<rect x="{px}" y="{h - 22}" width="0" height="2" fill="{P["accent"]}">'
                    f'<animate attributeName="width" values="0;0;{w - px - 30};{w - px - 30}" '
                    f'keyTimes="0;{k * per / T:.4f};{(k + 1) * per / T - 0.001:.4f};1" dur="{T:g}s" repeatCount="indefinite"/></rect>')
        out.append(f'<g opacity="0">{show(k)}{"".join(pane)}</g>')
    return kit.svg(w, h, "".join(out), "Latest news: " + " | ".join(f"{d}: {md_plain(b)}" for d, b in items))


# ---------------------------------------------------------------- cards
def _img64(p):
    mime = {".png": "image/png", ".svg": "image/svg+xml"}.get(Path(p).suffix, "image/jpeg")
    return f"data:{mime};base64,{base64.b64encode(Path(p).read_bytes()).decode()}"


def card(fname, title, venue, blurb, image, logo=False):
    w, h = 600, 224
    tx = 214
    body = [kit.window(w, h, fname, bar=30)]
    if logo:  # transparent logos sit straight on the window
        body.append(f'<image x="34" y="56" width="146" height="146" preserveAspectRatio="xMidYMid meet" href="{_img64(image)}"/>')
    else:     # paper figures have a white background: give them a white tile
        body += ['<clipPath id="c"><rect x="16" y="46" width="182" height="162" rx="8"/></clipPath>',
                 '<rect x="16" y="46" width="182" height="162" rx="8" fill="#ffffff"/>',
                 f'<image x="22" y="52" width="170" height="150" preserveAspectRatio="xMidYMid meet" '
                 f'href="{_img64(image)}" clip-path="url(#c)"/>']
    y = 70
    for ln in kit.wrap(title, 40)[:3]:
        body.append(kit.text(tx, y, ln, 15.5, "ink", 650))
        y += 20
    vw = 7.0 * len(venue) + 16
    body.append(f'<rect x="{tx}" y="{y - 6}" width="{vw:.0f}" height="20" rx="5" fill="none" stroke="{P["accent"]}" stroke-opacity="0.6"/>'
                + kit.text(tx + 8, y + 8, venue, 11.5, "accent mono"))
    y += 36
    for ln in kit.wrap(blurb, 52)[:4]:
        body.append(kit.text(tx, y, ln, 12.5, "soft"))
        y += 17
    return kit.svg(w, h, "".join(body), f"{title}. {venue}. {blurb}")


ORGS = [
    dict(slug="xmai", file="lab/xmai", title="XMAI Lab · eXplainable Medical AI", venue="Pisa · Linz · Leuven",
         blurb="Explainable AI for biosignals and clinical medicine, shared between MLPI (Pisa), "
               "KFI MAI (JKU Linz) and ESAT-STADIUS (KU Leuven).",
         image=ROOT / "assets/xmai-mark-dark.svg", url="https://github.com/xmai-lab"),
    dict(slug="physioex", file="lib/physioex", title="PhysioEx", venue="PyPI · Physiol. Meas. 2025",
         blurb="The library my papers are built on: 12 clinical cohorts behind one interface, "
               "staging models, pretrained encoders and explainability methods.",
         image=ROOT / "assets/physioex-logo.png", url="https://github.com/guidogagl/physioex"),
]
PAPER_FILE = {"gagliardi2026prototype": "papers/protosleepnet", "kontras2026neuroatlas": "papers/neuroatlas",
              "gagliardi2026spectral": "papers/spectral-gradients"}


# ---------------------------------------------------------------- README
def short(p):
    return p["title"].split(":")[0] if ":" in p["title"] else "ProtoSleepNet"


def _blocks(papers, base, link):
    """The shared blocks, as (heading, html). `base` prefixes image paths, `link` wraps one image."""
    pills = "\n".join(link(u, base + "links/" + k + ".svg", lab, 'height="34"') for k, lab, u, _ in LINKS)
    orgs = "\n".join(link(o["url"], base + "cards/" + o["slug"] + ".svg", o["title"] + ": " + o["blurb"], 'width="49%"')
                     for o in ORGS)
    pap = "\n".join(link(p["url"], base + "cards/" + p["key"] + ".svg", p["title"] + ", " + p["venue"], 'width="49%"')
                    for p in papers)
    commits = link("https://github.com/" + USER, base + "activity.svg",
                   "GitHub activity of the last year, scored like a night", 'width="100%"')
    return pills, orgs, pap, commits


def _plinks(papers):
    return " · ".join("**" + short(p) + "** [paper](" + p["url"] + ")"
                      + (" [code](" + p["code"] + ")" if p["code"] else "") for p in papers)


def readme(papers, news, bio):
    raw = lambda f: f"{RAW}/{f}"  # noqa: E731

    def link(href, src, alt, extra):
        return f'  <a href="{href}"><img src="{src}" {extra} alt="{escape(alt, {chr(34): "&quot;"})}" /></a>'
    pills, orgs, pap, commits = _blocks(papers, RAW + "/", link)
    archive = "\n".join(f"- **{dt.date.fromisoformat(d).strftime('%d %b %Y')}** · {b}" for d, b in news)
    return f"""<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="{raw('hero-mobile.svg')}" />
    <img src="{raw('hero.svg')}" width="100%" alt="{TITLE}" />
  </picture>
</p>

<p align="center">
{pills}
</p>

{bio}

### Latest news

<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="{raw('news-mobile.svg')}" />
    <img src="{raw('news.svg')}" width="100%" alt="Latest news" />
  </picture>
</p>

<details>
<summary>All news, newest first</summary>

<!-- NEWS:START -->
{archive}
<!-- NEWS:END -->
</details>

### Building

<p align="center">
{orgs}
</p>

### Commits

<p align="center">
{commits}
</p>

### Selected papers

<p align="center">
{pap}
</p>

<p align="center"><sub>{_plinks(papers)}</sub></p>

<sub>The EEG in the banner is synthetic: stage-shaped signals drawn by a script, not a recording.
Everything here is drawn by [scripts/build.py](scripts/build.py) and refreshed daily; the website home
at [guidogagl.github.io](https://guidogagl.github.io) shows the same blocks.</sub>
"""


SITE_CSS = """
.xh img{max-width:100%;height:auto}
.xh h3{margin-top:2.2rem;font-weight:600}
.xh-bio{display:flex;align-items:center;gap:2rem}.xh-bio-text{flex:1}.xh-bio-text p{margin:0}
.xh-photo{width:150px;height:150px;border-radius:50%;object-fit:cover;flex-shrink:0;padding:4px;border:2px solid #c297ff;box-shadow:0 0 0 6px #c297ff1f}
@media (max-width:600px){.xh-bio{flex-direction:column-reverse;gap:1rem}}
.xh-pills{text-align:center;margin:.6rem 0 1.2rem}.xh-pills a{display:inline-block;margin:2px}
.xh-cards{display:flex;flex-wrap:wrap;gap:1.5%;justify-content:center}.xh-cards a{width:49%;margin-bottom:1%}
.xh-cards a img{width:100%}
.xnews{background:#0d1117;border:1px solid #262c36;border-radius:12px;overflow:hidden;color:#e6edf3;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.xnews .xbar{display:flex;align-items:center;gap:8px;height:34px;padding:0 14px;background:#161b22;border-bottom:1px solid #262c36}
.xnews .xdot{width:10px;height:10px;border-radius:50%;border:1.5px solid}
.xnews .xtitle{margin-left:12px;color:#8b949e;font-size:12.5px;flex:1}
.xnews .xnav button{background:none;border:1px solid #262c36;border-radius:6px;color:#8b949e;font:inherit;font-size:12px;
  padding:2px 10px;margin-left:6px;cursor:pointer}.xnews .xnav button:hover:not(:disabled){color:#e6edf3;border-color:#c297ff}
.xnews .xnav button:disabled{opacity:.35;cursor:default}
.xnews .xbody{display:flex;min-height:210px}
.xnews .xside{width:190px;flex-shrink:0;background:#161b22;border-right:1px solid #262c36;max-height:250px;overflow-y:auto;padding:10px 0}
.xnews .xdate{display:flex;align-items:center;gap:10px;width:100%;background:none;border:0;border-left:3px solid transparent;
  color:#5c6672;font:inherit;font-size:12px;padding:7px 14px;text-align:left;cursor:pointer}
.xnews .xdate::before{content:"";width:6px;height:6px;border-radius:50%;background:#262c36;flex-shrink:0}
.xnews .xdate:hover{color:#8b949e}
.xnews .xdate.on{background:#0d1117;border-left-color:#c297ff;color:#e6edf3;font-weight:600}
.xnews .xdate.on::before{background:#c297ff}
.xnews .xpane{flex:1;padding:22px 28px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif}
.xnews .xitem{display:none}.xnews .xitem.on{display:block;animation:xin .35s ease}
.xnews .xwhen{color:#c297ff;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;margin-bottom:8px}
.xnews .xtext,.xnews .xtext p{color:#c9d1d9 !important;font-size:15px;line-height:1.65;margin:0}
.xnews .xtext strong,.xnews .xtext em{color:#fff !important}
.xnews .xtext a{color:#c297ff !important;text-decoration:none;border-bottom:1px solid #c297ff66}
@keyframes xin{from{opacity:0;transform:translateY(4px)}to{opacity:1}}
@media (max-width:600px){.xnews .xbody{flex-direction:column}.xnews .xside{width:auto;max-height:none;display:flex;overflow-x:auto;
  border-right:0;border-bottom:1px solid #262c36;padding:0}.xnews .xdate{width:auto;white-space:nowrap;border-left:0;
  border-bottom:3px solid transparent}.xnews .xdate.on{border-bottom-color:#c297ff}.xh-cards a{width:100%}}
"""

SITE_NEWS = """
<div class="xnews" id="xnews">
  <div class="xbar">
    <span class="xdot" style="border-color:#e05d8c"></span><span class="xdot" style="border-color:#f2a541"></span><span class="xdot" style="border-color:#5b8ec9"></span>
    <span class="xtitle">~/news</span>
    <span class="xnav"><button type="button" data-step="1" aria-label="Older news">&lsaquo; older</button><button type="button" data-step="-1" aria-label="Newer news">newer &rsaquo;</button></span>
  </div>
  <div class="xbody">
    {% assign xnews = site.news | sort: "date" | reverse %}
    <nav class="xside" aria-label="News by date">
      {% for item in xnews %}<button type="button" class="xdate" data-i="{{ forloop.index0 }}">{{ item.date | date: "%d %b %Y" }}</button>{% endfor %}
    </nav>
    <div class="xpane">
      {% for item in xnews %}<article class="xitem" data-i="{{ forloop.index0 }}">
        <div class="xwhen">{{ item.date | date: "%d %B %Y" }}</div>
        <div class="xtext">{{ item.content }}</div>
      </article>{% endfor %}
    </div>
  </div>
</div>
<script>
(function () {
  var box = document.getElementById("xnews");
  var dates = box.querySelectorAll(".xdate"), items = box.querySelectorAll(".xitem");
  var nav = box.querySelectorAll(".xnav button"), cur = 0;
  function show(i) {
    cur = Math.max(0, Math.min(items.length - 1, i));
    for (var k = 0; k < items.length; k++) {
      items[k].classList.toggle("on", k === cur);
      dates[k].classList.toggle("on", k === cur);
    }
    dates[cur].scrollIntoView({ block: "nearest", inline: "nearest" });
    nav[0].disabled = cur === items.length - 1;
    nav[1].disabled = cur === 0;
  }
  dates.forEach(function (b) { b.addEventListener("click", function () { show(+b.dataset.i); }); });
  nav.forEach(function (b) { b.addEventListener("click", function () { show(cur + +b.dataset.step); }); });
  show(0);
})();
</script>
"""


def site_home(papers):
    """The website home: the README blocks, with an interactive news window. Goes to _includes/home.html."""
    base = "{{ '/assets/img/sleep/' | relative_url }}"

    def link(href, src, alt, extra):
        extra = "" if "width" in extra else extra  # the CSS sizes cards
        return f'<a href="{href}"><img src="{src}" {extra} alt="{escape(alt, {chr(34): "&quot;"})}" loading="lazy"></a>'
    pills, orgs, pap, commits = _blocks(papers, base, link)
    plinks = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", _plinks(papers))
    plinks = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', plinks)
    return f"""<!-- Generated by github.com/{USER}/{USER} scripts/build.py: edit there, not here. -->
<style>{SITE_CSS}</style>
<div class="xh">
<picture>
  <source media="(max-width: 600px)" srcset="{base}hero-mobile.svg">
  <img src="{base}hero.svg" width="1200" height="396" alt="{escape(TITLE)}">
</picture>
<p class="xh-pills">
{pills}
</p>
<div class="xh-bio">
<div class="xh-bio-text">{{% capture xbio %}}{{% include bio.md %}}{{% endcapture %}}{{{{ xbio | markdownify }}}}</div>
</div>
<h3>Latest news</h3>
{SITE_NEWS}
<h3>Building</h3>
<div class="xh-cards">
{orgs}
</div>
<h3>Commits</h3>
{commits.replace('<img ', '<img width="1200" height="318" ')}
<h3>Selected papers</h3>
<div class="xh-cards">
{pap}
</div>
<p class="text-center"><small>{plinks}</small></p>
</div>
"""


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    for d in ("links", "cards", "site"):
        (DIST / d).mkdir(parents=True)
    news = sync_site.news()
    files = {"hero.svg": hero(), "hero-mobile.svg": hero_mobile(), "activity.svg": activity(),
             "news.svg": news_svg(news), "news-mobile.svg": news_svg(news, w=600)}
    for k, lab, _, st in LINKS:
        files[f"links/{k}.svg"] = pill(k, lab, st)
    papers = sync_site.papers()
    for p in papers:
        files[f"cards/{p['key']}.svg"] = card(PAPER_FILE[p["key"]], p["title"], p["venue"], p["blurb"], p["preview"])
    for o in ORGS:
        files[f"cards/{o['slug']}.svg"] = card(o["file"], o["title"], o["venue"], o["blurb"], o["image"], logo=True)
    files["site/home.html"] = site_home(papers)
    files["site/hero.svg"], files["site/hero-mobile.svg"] = hero(photo=True), hero_mobile(photo=True)
    for name, content in files.items():
        (DIST / name).write_text(content, encoding="utf-8")
    (ROOT / "README.md").write_text(readme(papers, news, sync_site.bio()), encoding="utf-8")
    if "--site-out" in sys.argv:  # path of the website repo: copy what its home needs
        site = Path(sys.argv[sys.argv.index("--site-out") + 1])
        img = site / "assets/img/sleep"
        shutil.rmtree(img, ignore_errors=True)
        shutil.copytree(DIST, img, ignore=shutil.ignore_patterns("site"))
        shutil.copy(DIST / "site/home.html", site / "_includes/home.html")
        for f in ("hero.svg", "hero-mobile.svg"):  # the website hero carries the photo
            shutil.copy(DIST / "site" / f, img / f)
    for name in sorted(files):
        print(f"{os.path.getsize(DIST / name) / 1024:7.1f} KB  {name}")


if __name__ == "__main__":
    main()
