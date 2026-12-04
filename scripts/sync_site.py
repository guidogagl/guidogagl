"""Read the selected papers and the latest news from the website repo (guidogagl.github.io)."""

import os
import re
from pathlib import Path

SITE = Path(os.environ.get("SITE_DIR", Path(__file__).resolve().parents[2] / "guidogagl.github.io"))
SITE_URL = "https://guidogagl.github.io"

# One line per featured paper, in the order shown. Keys are BibTeX keys in papers.bib.
BLURB = {
    "gagliardi2026prototype": "Sleep staging that explains itself: each epoch is matched to a learned "
                              "micro-structural prototype, and the prototype is the explanation.",
    "kontras2026neuroatlas": "A benchmark of foundation models for clinical EEG and brain-computer "
                             "interfaces, across 42 datasets and 29 model variants.",
    "gagliardi2026spectral": "Attributions that separate a network's evidence in time from its evidence "
                             "in frequency: this rhythm, at this moment.",
}
PREVIEW = {
    "gagliardi2026prototype": "protosleepnet.jpg",
    "kontras2026neuroatlas": "neuroatlas.jpg",
    "gagliardi2026spectral": "spectralgradients.jpg",
}
VENUE = {
    "gagliardi2026prototype": "npj Digital Medicine · 2026",
    "kontras2026neuroatlas": "NeurIPS 2026 · Datasets and Benchmarks",
    "gagliardi2026spectral": "Preprint · submitted to Pattern Recognition",
}


def _entries(bib):
    for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", bib, re.S):
        kind, key, body = m.group(1), m.group(2).strip(), m.group(3)
        fields = {}
        for f in re.finditer(r"^\s*(\w+)\s*=\s*\{(.*?)\},?\s*$", body, re.M):
            fields[f.group(1)] = f.group(2)
        yield kind, key, fields


def _clean(s):
    s = re.sub(r"[{}]", "", s).replace("--", "–").replace("~", " ")
    return re.sub(r"\s+", " ", s).strip()


def papers():
    bib = (SITE / "_bibliography/papers.bib").read_text(encoding="utf-8")
    out = []
    for kind, key, f in _entries(bib):
        if f.get("selected") != "true" or key not in BLURB:
            continue
        link = f.get("url") or (f"https://doi.org/{f['doi']}" if "doi" in f else "")
        out.append(dict(key=key, title=_clean(f["title"]), venue=VENUE[key], blurb=BLURB[key],
                        url=link, code=f.get("code", ""), preview=SITE / "assets/img/publication_preview" / PREVIEW[key],
                        anchor=f"{SITE_URL}/publications/#{key}"))
    order = list(BLURB)
    return sorted(out, key=lambda p: order.index(p["key"]))


def bio():
    """The short bio, from the website (cached in data/ for runs where the site lacks it)."""
    cache = Path(__file__).resolve().parents[1] / "data/bio.md"
    src = SITE / "_includes/bio.md"
    if src.exists():
        text = " ".join(src.read_text(encoding="utf-8").split())
        cache.write_text(text + "\n", encoding="utf-8")
        return text
    return cache.read_text(encoding="utf-8").strip()


def news(n=None):
    items = []
    for p in (SITE / "_news").glob("*.md"):
        raw = p.read_text(encoding="utf-8")
        head, body = raw.split("---", 2)[1:]
        date = re.search(r"date:\s*(\d{4}-\d{2}-\d{2})", head).group(1)
        body = " ".join(body.split())
        body = re.sub(r"\]\(/", f"]({SITE_URL}/", body)  # site-relative links become absolute
        items.append((date, body))
    return sorted(items, reverse=True)[:n] if n else sorted(items, reverse=True)


if __name__ == "__main__":
    for p in papers():
        print(p["key"], "|", p["title"][:60], "|", p["url"])
    for d, b in news():
        print(d, b[:80])
