"""Small SVG toolkit shared by every graphic: palette, fonts, light/dark styles, paths."""

from xml.sax.saxutils import escape

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# Light and dark palettes. Accent = the website purple, plus XMAI navy and teal.
LIGHT = dict(bg="#ffffff", ink="#1f2328", soft="#59636e", faint="#d8dee4",
             accent="#b509ac", navy="#14273d", teal="#0f9488", card="#f6f8fa")
DARK = dict(bg="#0d1117", ink="#e6edf3", soft="#9198a1", faint="#30363d",
            accent="#e879f9", navy="#9fb6d1", teal="#2dd4bf", card="#151b23")

# Stage colours (same in both themes, readable on either background).
STAGE_COLOR = {"W": "#f2a541", "R": "#e05d8c", "N1": "#8fb8de", "N2": "#5b8ec9", "N3": "#2f4f8f"}


def style(extra=""):
    """CSS with classes for the two themes; SVGs follow the viewer's colour scheme."""
    def block(p):
        return (f".bg{{fill:{p['bg']}}} .ink{{fill:{p['ink']}}} .soft{{fill:{p['soft']}}}"
                f" .faint{{stroke:{p['faint']}}} .accent{{fill:{p['accent']}}}"
                f" .s-accent{{stroke:{p['accent']}}} .s-ink{{stroke:{p['ink']}}}"
                f" .s-soft{{stroke:{p['soft']}}} .s-teal{{stroke:{p['teal']}}}"
                f" .teal{{fill:{p['teal']}}} .navy{{fill:{p['navy']}}} .card{{fill:{p['card']}}}"
                f" .s-faint{{stroke:{p['faint']}}}")
    return (f"<style>text{{font-family:{FONT}}} .mono{{font-family:{MONO}}} {block(LIGHT)}"
            f" @media (prefers-color-scheme: dark){{ {block(DARK)} }} {extra}</style>")


def svg(w, h, body, title, extra_css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">'
            f"<title>{escape(title)}</title>{style(extra_css)}{body}</svg>")


def path(points, precision=1):
    """Polyline as an SVG path string."""
    f = f"{{:.{precision}f}}"
    it = iter(points)
    x, y = next(it)
    parts = [f"M{f.format(x)} {f.format(y)}"]
    parts += [f"L{f.format(x)} {f.format(y)}" for x, y in it]
    return "".join(parts)


def text(x, y, s, size=14, cls="ink", weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" class="{cls}" {extra}>{escape(s)}</text>')


def wrap(s, width):
    """Greedy word wrap by character count (good enough for short card text)."""
    lines, cur = [], ""
    for word in s.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines
