"""Render every graphic into dist/ and regenerate README.md.

Usage: python3 scripts/build.py [--site-out DIR]
  --site-out  also copy the website assets (hero strip, activity hypnogram) into DIR.
"""

import base64
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kit  # noqa: E402
import sleep  # noqa: E402
import sync_site  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
RAW = "https://raw.githubusercontent.com/guidogagl/guidogagl/output"
USER = "guidogagl"

STAGE_LABEL = {"W": "Wake · alpha rhythm", "N1": "N1 · theta", "N2": "N2 · spindle and K-complex",
               "N3": "N3 · slow waves", "R": "REM · sawtooth waves"}
STAGES = ["W", "R", "N1", "N2", "N3"]


def merged_hypnogram():
    out = []
    for s, m in sleep.hypnogram():
        if out and out[-1][0] == s:
            out[-1] = (s, out[-1][1] + m)
        else:
            out.append((s, m))
    return out


def hypno_layer(segs, x0, x1, y0, y1, label=True, sweep=24, rows=STAGES):
    """Stage-coloured hypnogram with row labels and an animated cursor; returns (svg, keyTimes)."""
    total = sum(m for _, m in segs)
    row_h = (y1 - y0) / (len(rows) - 1)
    ys = {s: y0 + rows.index(s) * row_h for s in rows}
    body, t, prev_y, key_times = [], 0.0, None, []
    for r in rows:
        body.append(f'<line x1="{x0}" x2="{x1}" y1="{ys[r]:.1f}" y2="{ys[r]:.1f}" class="s-faint" '
                    f'stroke-width="1" stroke-dasharray="2 4"/>')
        if label:
            body.append(kit.text(x0 - 10, ys[r] + 4, "REM" if r == "R" else r, 11, "soft mono", 400, "end"))
    for s, m in segs:
        xa = x0 + (x1 - x0) * t / total
        xb = x0 + (x1 - x0) * (t + m) / total
        y = ys[s]
        if prev_y is not None:
            body.append(f'<line x1="{xa:.1f}" x2="{xa:.1f}" y1="{prev_y:.1f}" y2="{y:.1f}" '
                        f'class="s-soft" stroke-width="1" opacity="0.6"/>')
        body.append(f'<line x1="{xa:.1f}" x2="{xb:.1f}" y1="{y:.1f}" y2="{y:.1f}" '
                    f'stroke="{kit.STAGE_COLOR[s]}" stroke-width="{5 if s in ("R", "N3") else 3.5}" '
                    f'stroke-linecap="round"/>')
        key_times.append(t / total)
        t += m
        prev_y = y
    body.append(f'<line x1="{x0}" x2="{x0}" y1="{y0 - 8}" y2="{y1 + 8}" class="s-accent" stroke-width="2">'
                f'<animate attributeName="x1" values="{x0};{x1}" dur="{sweep}s" repeatCount="indefinite"/>'
                f'<animate attributeName="x2" values="{x0};{x1}" dur="{sweep}s" repeatCount="indefinite"/>'
                f"</line>")
    return "".join(body), key_times


def eeg_layer(segs, key_times, x0, x1, ymid, amp, sweep=24, n=320, label_xy=None, cls="s-ink"):
    """EEG strip that switches to the stage under the hypnogram cursor (discrete SMIL)."""
    ds = []
    for i, (s, _) in enumerate(segs):
        sig = sleep.eeg(s, n=n, seed=i % 3)
        ds.append(kit.path([(x0 + (x1 - x0) * k / (n - 1), ymid - amp * v) for k, v in enumerate(sig)]))
    kt = ";".join(f"{k:.4f}" for k in key_times)
    body = (f'<path d="{ds[0]}" fill="none" class="{cls}" stroke-width="1.4" stroke-linejoin="round">'
            f'<animate attributeName="d" values="{";".join(ds)}" keyTimes="{kt}" calcMode="discrete" '
            f'dur="{sweep}s" repeatCount="indefinite"/></path>')
    if label_xy:
        lx, ly = label_xy
        for st in STAGES:
            vals = ";".join("1" if s == st else "0" for s, _ in segs)
            body += (f'<text x="{lx}" y="{ly}" font-size="12" class="soft mono" opacity="{1 if segs[0][0] == st else 0}">'
                     f'<tspan fill="{kit.STAGE_COLOR[st]}">●</tspan> {STAGE_LABEL[st]}'
                     f'<animate attributeName="opacity" values="{vals}" keyTimes="{kt}" calcMode="discrete" '
                     f'dur="{sweep}s" repeatCount="indefinite"/></text>')
    return body


def name_block(x, y, size=52):
    return (f'<text x="{x}" y="{y}" font-size="{size}" class="ink"><tspan font-weight="700">Guido</tspan>'
            f'<tspan font-weight="300"> Gagliardi</tspan></text>')


ROLE = "Young Research Group Leader, Medical AI · JKU Linz"
TOPICS = "Explainable AI for sleep and clinical neurophysiology"
TITLE = f"Guido Gagliardi. {ROLE}. {TOPICS}. Animated synthetic hypnogram and EEG."


def hero():
    segs = merged_hypnogram()
    hyp, kt = hypno_layer(segs, 760, 1160, 40, 168)
    hours = "".join(kit.text(760 + 400 * h / 8, 192, f"{h}h", 10, "soft mono", 400, "middle") for h in range(0, 9, 2))
    body = (name_block(40, 92) + kit.text(42, 128, ROLE, 19, "soft")
            + kit.text(42, 156, TOPICS, 15, "soft") + hyp + hours
            + eeg_layer(segs, kt, 40, 1160, 250, 30, label_xy=(42, 214))
            + kit.text(1160, 214, "synthetic night, 8 h · scored in 30 s epochs", 11, "soft mono", 400, "end"))
    return kit.svg(1200, 290, body, TITLE)


def hero_mobile():
    segs = merged_hypnogram()
    hyp, kt = hypno_layer(segs, 70, 570, 190, 300)
    body = (name_block(30, 70, 40) + kit.text(31, 104, "Young Research Group Leader", 17, "soft")
            + kit.text(31, 128, "Medical AI · JKU Linz", 17, "soft")
            + kit.text(31, 156, TOPICS, 13, "soft") + hyp
            + eeg_layer(segs, kt, 30, 570, 370, 26, n=220, label_xy=(31, 336)))
    return kit.svg(600, 410, body, TITLE)


def site_strip():
    """Website: the EEG line only, cycling through the night."""
    segs = merged_hypnogram()
    _, kt = hypno_layer(segs, 0, 1, 0, 1)
    return kit.svg(1200, 80, eeg_layer(segs, kt, 0, 1200, 46, 28, n=360, label_xy=(0, 12), cls="s-accent"),
                   "Synthetic EEG that changes with the sleep stage")


# ---------------------------------------------------------------- link icons
def _glyph(kind):
    s = 'fill="none" class="s-ink" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"'
    return {
        "website": f'<circle cx="8" cy="8" r="7" {s}/><ellipse cx="8" cy="8" rx="3" ry="7" {s}/><path d="M1 8h14" {s}/>',
        "scholar": f'<path d="M1 6l7-4 7 4-7 4z" {s}/><path d="M4 8v4c2 2 6 2 8 0V8" {s}/>',
        "orcid": f'<circle cx="8" cy="8" r="7" {s}/><path d="M5.5 6v5.5M8 6v5.5h1.5a2.75 2.75 0 0 0 0-5.5H8" {s}/>'
                 f'<circle cx="5.5" cy="4" r="0.6" class="ink"/>',
        "linkedin": f'<rect x="1" y="1" width="14" height="14" rx="3" {s}/><path d="M4.5 7v4.5M4.5 4.6v.1M7.5 11.5V7m0 2a2 2 0 0 1 4 0v2.5" {s}/>',
        "xmai": f'<rect x="1" y="1" width="6" height="6" rx="1.5" {s.replace("s-ink", "s-teal")}/>'
                f'<rect x="9" y="1" width="6" height="6" rx="1.5" {s}/><rect x="1" y="9" width="6" height="6" rx="1.5" {s}/>'
                f'<rect x="9" y="9" width="6" height="6" rx="1.5" {s}/>',
        "email": f'<rect x="1" y="3" width="14" height="10" rx="2" {s}/><path d="M1.5 4l6.5 5 6.5-5" {s}/>',
    }[kind]


LINKS = [("website", "Website", "https://guidogagl.github.io"),
         ("scholar", "Scholar", "https://scholar.google.com/citations?user=cHr99doAAAAJ"),
         ("orcid", "ORCID", "https://orcid.org/0000-0003-2020-6439"),
         ("linkedin", "LinkedIn", "https://www.linkedin.com/in/guido-gagliardi-5764b6121/"),
         ("xmai", "XMAI Lab", "https://github.com/xmai-lab"),
         ("email", "Email", "mailto:guido.gagliardi@jku.at")]


def icon(kind, label):
    w = 46 + 7.6 * len(label)
    body = (f'<rect x="0.75" y="0.75" width="{w - 1.5:.1f}" height="30.5" rx="15.25" fill="none" '
            f'class="s-faint" stroke-width="1.5"/><g transform="translate(14 8)">{_glyph(kind)}</g>'
            + kit.text(38, 20.5, label, 13, "ink", 500))
    return kit.svg(round(w), 32, body, label)


# ---------------------------------------------------------------- activity hypnogram
def contributions():
    """Daily contributions for the last year (GitHub GraphQL via gh; cached in data/)."""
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
    return cal["totalContributions"], [sum(d["contributionCount"] for d in w["contributionDays"])
                                       for w in cal["weeks"]], cal["weeks"][0]["contributionDays"][0]["date"]


def activity():
    total, weeks, start = contributions()
    weeks = weeks[-52:]
    nz = sorted(w for w in weeks if w)
    q = lambda p: nz[min(len(nz) - 1, int(p * len(nz)))] if nz else 1  # noqa: E731
    t1, t2 = q(0.34), q(0.67)
    depth = ["W" if w == 0 else "N1" if w <= t1 else "N2" if w <= t2 else "N3" for w in weeks]
    segs = []
    for s in depth:
        if segs and segs[-1][0] == s:
            segs[-1] = (s, segs[-1][1] + 1)
        else:
            segs.append((s, 1))
    rows = ["W", "N1", "N2", "N3"]
    x0, x1, y0, y1 = 70, 1160, 70, 180
    hyp, _ = hypno_layer(segs, x0, x1, y0, y1, rows=rows, sweep=16)
    start_d = dt.date.fromisoformat(start) + dt.timedelta(weeks=max(0, len(weeks) - 52))
    ticks = ""
    for k in range(0, 52, 4):
        d = start_d + dt.timedelta(weeks=k)
        ticks += kit.text(x0 + (x1 - x0) * k / 52, 204, d.strftime("%b"), 10, "soft mono", 400, "middle")
    deep = sum(1 for s in depth if s == "N3")
    body = (kit.text(70, 30, "A year of work, scored like a night", 18, "ink", 600)
            + kit.text(70, 50, "one epoch = one week of GitHub activity · deeper = busier", 12, "soft")
            + kit.text(1160, 30, f"{total} contributions", 15, "accent", 600, "end")
            + kit.text(1160, 50, f"{deep} weeks in N3", 12, "soft", 400, "end") + hyp + ticks)
    return kit.svg(1200, 220, body, f"GitHub activity of the last year drawn as a hypnogram: {total} contributions")


# ---------------------------------------------------------------- cards
def _img64(p):
    mime = "image/png" if str(p).endswith(".png") else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(Path(p).read_bytes()).decode()}"


def card(title, venue, blurb, image, round_img=False):
    w, h = 600, 196
    clip = '<clipPath id="c"><rect x="16" y="16" width="200" height="164" rx="10"/></clipPath>'
    img_bg = '<rect x="16" y="16" width="200" height="164" rx="10" fill="#ffffff"/>'
    pad = 34 if round_img else 8
    img = (f'<image x="{16 + pad}" y="{16 + pad * 164 / 200:.0f}" width="{200 - 2 * pad}" height="{164 - 2 * pad * 164 / 200:.0f}" '
           f'preserveAspectRatio="xMidYMid meet" href="{_img64(image)}" clip-path="url(#c)"/>')
    tl = kit.wrap(title, 36)[:3]
    y = 42
    body = (f'<defs>{clip}</defs><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" class="card s-faint" stroke-width="1.5"/>'
            + img_bg + img)
    for line in tl:
        body += kit.text(236, y, line, 16, "ink", 650)
        y += 21
    body += kit.text(236, y + 2, venue, 12, "accent", 600)
    y += 24
    for line in kit.wrap(blurb, 50)[:4]:
        body += kit.text(236, y, line, 12.5, "soft")
        y += 17
    return kit.svg(w, h, body, f"{title}. {venue}. {blurb}")


SITE_IMG = sync_site.SITE / "assets/img"
ORGS = [
    dict(slug="xmai", title="XMAI Lab", venue="Research group · Pisa · Linz · Leuven",
         blurb="eXplainable Medical AI: explainable AI for biosignals and clinical medicine, "
               "shared between MLPI (Pisa), KFI MAI (JKU Linz) and ESAT-STADIUS (KU Leuven).",
         image=SITE_IMG / "logos/xmai.png", url="https://github.com/xmai-lab"),
    dict(slug="physioex", title="PhysioEx", venue="PyTorch library · PyPI · Physiol. Meas. 2025",
         blurb="The library my papers are built on: 12 clinical cohorts behind one interface, "
               "staging models, pretrained encoders and explainability methods.",
         image=SITE_IMG / "logos/physioex.png", url="https://github.com/guidogagl/physioex"),
]


# ---------------------------------------------------------------- README
def short(p):
    return p["title"].split(":")[0] if ":" in p["title"] else "ProtoSleepNet"


def readme(papers, news):
    raw = lambda f: f"{RAW}/{f}"  # noqa: E731
    def a(href, src, alt, extra):
        return f'  <a href="{href}"><img src="{RAW}/{src}" {extra} alt="{alt}" /></a>'
    icons = "\n".join(a(u, "links/" + k + ".svg", lab, 'height="32"') for k, lab, u in LINKS)
    orgs = "\n".join(a(o["url"], "cards/" + o["slug"] + ".svg", o["title"] + ": " + o["blurb"], 'width="49%"')
                     for o in ORGS)
    pap = "\n".join(a(p["url"], "cards/" + p["key"] + ".svg", p["title"] + ", " + p["venue"], 'width="49%"')
                    for p in papers)
    plinks = " · ".join("**" + short(p) + "** [paper](" + p["url"] + ")" + (" [code](" + p["code"] + ")" if p["code"] else "")
                        for p in papers)
    nl = "\n".join(f"- **{dt.date.fromisoformat(d).strftime('%b %Y')}** · {b}" for d, b in news)
    return f"""<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="{raw('hero-mobile.svg')}" />
    <img src="{raw('hero.svg')}" width="100%" alt="{TITLE}" />
  </picture>
</p>

<p align="center">
{icons}
</p>

### Building

<p align="center">
{orgs}
</p>

### Selected papers

<p align="center">
{pap}
</p>

<p align="center"><sub>{plinks}</sub></p>

### This year

<p align="center">
  <img src="{raw('activity.svg')}" width="100%" alt="GitHub activity of the last year drawn as a hypnogram" />
</p>

### Latest news

<!-- NEWS:START -->
{nl}
<!-- NEWS:END -->

<sub>The night in the banner is synthetic: a generated hypnogram and stage-shaped EEG, not a recording.
Everything here is drawn by [scripts/build.py](scripts/build.py) and refreshed daily.</sub>
"""


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "links").mkdir(parents=True)
    (DIST / "cards").mkdir()
    files = {"hero.svg": hero(), "hero-mobile.svg": hero_mobile(), "activity.svg": activity(),
             "site-strip.svg": site_strip()}
    for k, lab, _ in LINKS:
        files[f"links/{k}.svg"] = icon(k, lab)
    papers = sync_site.papers()
    for p in papers:
        files[f"cards/{p['key']}.svg"] = card(p["title"], p["venue"], p["blurb"], p["preview"])
    for o in ORGS:
        files[f"cards/{o['slug']}.svg"] = card(o["title"], o["venue"], o["blurb"], o["image"], round_img=True)
    for name, content in files.items():
        (DIST / name).write_text(content, encoding="utf-8")
    (ROOT / "README.md").write_text(readme(papers, sync_site.news()), encoding="utf-8")
    if "--site-out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--site-out") + 1])
        out.mkdir(parents=True, exist_ok=True)
        for f in ("site-strip.svg", "activity.svg"):
            shutil.copy(DIST / f, out / f)
    for name in sorted(files):
        print(f"{os.path.getsize(DIST / name) / 1024:7.1f} KB  {name}")


if __name__ == "__main__":
    main()
