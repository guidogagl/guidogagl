"""Small SVG toolkit shared by every graphic: one dark palette, fonts, window frame, paths."""

from xml.sax.saxutils import escape

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# Every graphic is a dark window, so it reads the same on GitHub light and dark.
P = dict(bg="#0d1117", bar="#161b22", line="#262c36", ink="#e6edf3", soft="#8b949e",
         dim="#5c6672", accent="#c297ff", teal="#2dd4bf", ok="#3fb950")

# Stage colours, also the heatmap ramp (night blues).
STAGE_COLOR = {"W": "#f2a541", "R": "#e05d8c", "N1": "#8fb8de", "N2": "#5b8ec9", "N3": "#3d6fd1"}
HEAT = ["#1a2029", "#1d2f4f", "#2a4f8f", "#5b8ec9", "#a8cdf5"]


def style(extra=""):
    p = P
    return (f"<style>text{{font-family:{FONT}}} .mono{{font-family:{MONO}}}"
            f" .ink{{fill:{p['ink']}}} .soft{{fill:{p['soft']}}} .dim{{fill:{p['dim']}}}"
            f" .accent{{fill:{p['accent']}}} .teal{{fill:{p['teal']}}} .ok{{fill:{p['ok']}}}"
            f" .s-line{{stroke:{p['line']}}} .s-soft{{stroke:{p['soft']}}} .s-ink{{stroke:{p['ink']}}}"
            f" .s-accent{{stroke:{p['accent']}}} {extra}</style>")


def svg(w, h, body, title, extra_css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(title)}"><title>{escape(title)}</title>{style(extra_css)}{body}</svg>')


def window(w, h, title, right="", bar=34):
    """Dark window frame with a title bar; content goes below y=bar."""
    dots = "".join(f'<circle cx="{18 + 16 * i}" cy="{bar / 2}" r="5" fill="none" stroke="{c}" stroke-width="1.5"/>'
                   for i, c in enumerate((STAGE_COLOR["R"], STAGE_COLOR["W"], STAGE_COLOR["N2"])))
    return (f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{P["bg"]}" stroke="{P["line"]}"/>'
            f'<path d="M0.5 {bar}V12.5a12 12 0 0 1 12-12h{w - 25}a12 12 0 0 1 12 12V{bar}z" fill="{P["bar"]}"/>'
            f'<line x1="0.5" x2="{w - 0.5}" y1="{bar}" y2="{bar}" stroke="{P["line"]}"/>' + dots
            + text(74, bar / 2 + 4.5, title, 12.5, "soft mono")
            + (text(w - 18, bar / 2 + 4.5, right, 12, "dim mono", anchor="end") if right else ""))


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
