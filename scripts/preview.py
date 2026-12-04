"""Local, offline preview of the profile README: light, dark and mobile side by side.

Usage: python3 scripts/preview.py OUT.html
Renders README.md with a tiny Markdown subset and GitHub-like styles. Every SVG is inlined as a
data URI with its theme forced, so both themes show regardless of the OS setting.
"""

import base64
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = "https://raw.githubusercontent.com/guidogagl/guidogagl/output/"
DARK_MQ = "@media (prefers-color-scheme: dark){"


def svg_uri(rel, theme):
    s = (ROOT / "dist" / rel).read_text(encoding="utf-8")
    if theme == "dark":
        s = s.replace(DARK_MQ, "@media all{")
    else:
        s = s.replace(DARK_MQ, "@media not all{")
    return "data:image/svg+xml;base64," + base64.b64encode(s.encode()).decode()


def inline(s):
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)\*(?!\w)", r"<em>\1</em>", s)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)


def render(md, theme, mobile=False):
    out, in_list = [], False
    for line in md.splitlines():
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{inline(line[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if line.startswith("### "):
            out.append(f"<h3>{html.escape(line[4:])}</h3>")
        elif line.strip().startswith("<") or not line.strip():
            out.append(line)
        else:
            out.append(f"<p>{inline(line)}</p>")
    body = "\n".join(out)
    body = re.sub(r"<sub>(.*?)</sub>", lambda m: f"<sub>{inline(m.group(1))}</sub>", body, flags=re.S)
    if mobile:  # GitHub serves the <source> for narrow screens
        body = re.sub(r'<source media="\(max-width: 600px\)" srcset="[^"]+" />\s*<img src="[^"]+hero.svg"',
                      f'<img src="{RAW}hero-mobile.svg"', body)
    return re.sub(re.escape(RAW) + r"([\w./-]+\.svg)", lambda m: svg_uri(m.group(1), theme), body)


CSS = """
body{margin:0;background:#e9ecef;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}
.wrap{display:flex;gap:24px;padding:24px;align-items:flex-start;flex-wrap:wrap}
.pane{border:1px solid #d0d7de;border-radius:6px;padding:24px 32px;width:860px;box-sizing:border-box}
.pane.mobile{width:400px;padding:16px}
.light{background:#fff;color:#1f2328}.dark{background:#0d1117;color:#e6edf3;border-color:#30363d}
.dark a{color:#4493f8}.light a{color:#0969da}
.label{font-size:12px;color:#59636e;margin-bottom:8px;font-family:ui-monospace,Menlo,monospace}
h3{font-size:1.25em;border-bottom:1px solid #d0d7de55;padding-bottom:.3em;margin-top:24px}
img{max-width:100%}p{line-height:1.5}li{margin:.25em 0;line-height:1.5}
"""


def main(out):
    md = (ROOT / "README.md").read_text(encoding="utf-8")
    panes = [("light", False, "GitHub · light"), ("dark", False, "GitHub · dark"),
             ("light", True, "GitHub · mobile 400 px")]
    body = "".join(f'<div><div class="label">{lab}</div><div class="pane {t}{" mobile" if m else ""}">'
                   f"{render(md, t, m)}</div></div>" for t, m, lab in panes)
    Path(out).write_text(f"<!doctype html><meta charset=utf-8><title>Profile preview</title>"
                         f"<style>{CSS}</style><div class=wrap>{body}</div>", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
