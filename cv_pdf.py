"""The CV as a one-page PDF, made from the content by build.py each time the site is built.
It is printed by Chrome or Edge, already installed on GitHub's machines and on Windows. Without them: no PDF, only a warning.
"""
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ===== SETTINGS =====
BROWSERS = ["google-chrome", "chromium", "chrome", "msedge",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Google/Chrome/Application/chrome.exe"]
SIZES = [1, .96, .92, .88, .84, .8]   # tried in this order until the CV fits on one page
COLOR = "#5fe39a"   # when none is chosen in the editor
# ====================

STYLE = """@font-face{font-family:G;src:url(FONTS/SpaceGrotesk.woff2);font-weight:300 700}
@font-face{font-family:M;src:url(FONTS/JetBrainsMono.woff2);font-weight:100 800}
@page{size:A4;margin:8mm 0}@page:first{margin-top:0}
*{box-sizing:border-box;margin:0;padding:0}
body{font:9.3pt/1.36 G;color:#1c2130;print-color-adjust:exact;-webkit-print-color-adjust:exact}
header{background:#090b12;color:#eef1f7;padding:9mm 14mm 7mm}
header h1{font-size:27pt;letter-spacing:-.8pt;line-height:1.1}
header p{font-size:11.5pt;color:COLOR;margin:1.5mm 0 4mm}
header div{display:flex;gap:8mm;font:8.5pt M}
header a{color:#eef1f7;text-decoration:none}
main{padding:5mm 14mm 0;zoom:SIZE}
section{margin-bottom:2.4mm}
h2{font-size:12.5pt;color:color-mix(in srgb,COLOR 42%,#000);border-bottom:.35mm solid COLOR;padding-bottom:.8mm;margin-bottom:1.6mm;break-after:avoid}
.row{display:grid;grid-template-columns:29mm 1fr;gap:4mm;padding:.6mm 0;break-inside:avoid}
.row>span{font:7.8pt/1.62 M;color:#5a6275}
.row a{color:#1c2130;text-decoration:underline;text-decoration-color:COLOR;text-underline-offset:2px}
i{font-style:normal;color:#5a6275}
ul{margin-left:4mm}
li::marker{color:color-mix(in srgb,COLOR 65%,#000)}"""


def esc(text):
    return html.escape(str(text), quote=True)


def line(item, projects, url):
    """One line of the CV, or nothing if it is kept out of the PDF."""
    if item.get("not_in_pdf") == "True":
        return ""
    p = projects.get(item.get("project"))
    title = esc(item.get("title") or (p["title"] if p else ""))
    if p:
        title = f'<a href="{esc(url)}projects/{esc(p["slug"])}/">{title}</a>'
    head = " · ".join(t for t in (f"<b>{title}</b>" if title else "", f'<i>{esc(item["place"])}</i>' if item.get("place") else "") if t)
    points = "".join(f"<li>{esc(t)}</li>" for t in item.get("points", []))
    return (f'<div class="row"><span>{esc(item["when"])}</span><div>' + (f"<p>{head}</p>" if head else "")
            + (f'<p>{esc(item["what"])}</p>' if item.get("what") else "") + (f"<ul>{points}</ul>" if points else "") + "</div></div>")


def document(site, cv, options, projects, fonts):
    url, contact = site["url"].rstrip("/") + "/", site["contact"]
    links = [("mailto:" + contact.get("email", ""), contact.get("email")), (url, re.sub("https?://|/$", "", url)),
             (contact.get("linkedin"), contact.get("linkedin") and "LinkedIn")]
    top = "".join(f'<a href="{esc(u)}">{esc(t)}</a>' for u, t in links if u and t) + (f'<span>{esc(cv["location"])}</span>' if cv.get("location") else "")
    body = ""
    for s in cv["sections"]:
        lines = "".join(line(i, projects, url) for i in s["items"])
        body += f'<section><h2>{esc(s["title"])}</h2>{lines}</section>' if lines else ""
    color = options.get("color") or COLOR
    style = STYLE.replace("FONTS", fonts.as_uri()).replace("COLOR", color)
    return (f'<!DOCTYPE html><html lang="{esc(site.get("language", "en"))}"><meta charset="utf-8"><title>CV - {esc(site["name"])}</title><style>{style}</style>'
            f'<header><h1>{esc(site["name"])}</h1><p>{esc(options.get("subtitle") or site["role"])}</p><div>{top}</div></header><main>{body}</main></html>')


def make(site, cv, options, projects, fonts):
    """Return (the PDF, its number of pages), or (None, 0) if it could not be made."""
    browser = next((b for b in map(shutil.which, BROWSERS) if b), None)
    if not browser:
        return None, 0
    page = document(site, cv, options, projects, fonts)
    first = (None, 0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory() as folder:
        source, target = Path(folder) / "cv.html", Path(folder) / "cv.pdf"
        for size in SIZES:
            source.write_text(page.replace("zoom:SIZE", f"zoom:{size}"), encoding="utf-8")
            target.unlink() if target.exists() else None
            try:
                subprocess.run([browser, "--headless", "--disable-gpu", "--allow-file-access-from-files", f"--user-data-dir={folder}/profile", "--no-first-run",
                                *(["--no-sandbox"] if sys.platform == "linux" else []), "--no-pdf-header-footer", f"--print-to-pdf={target}", source.as_uri()],
                               timeout=60, capture_output=True)
            except (OSError, subprocess.TimeoutExpired):
                break
            pdf = target.read_bytes() if target.exists() else b""
            if not pdf.startswith(b"%PDF"):
                break
            pages = len(re.findall(rb"/Type\s*/Page\b", pdf))
            if pages <= 1:
                return pdf, pages
            first = first if first[0] else (pdf, pages)   # too long at every size: normal size, on several pages
    return first
