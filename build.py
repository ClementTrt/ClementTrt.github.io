"""Build the site: reads content/site.json and templates/base.html, writes the finished pages to docs/.

Usage (from this folder):  python build.py
Python 3.8 or later, nothing to install. docs/ is the folder GitHub Pages publishes.
The script overwrites the pages it makes; it never deletes anything. A page or media file
you remove from site.json stays in docs/ until you delete it yourself.
"""
import html
import json
import shutil
from pathlib import Path

# ===== SETTINGS =====
HERE = Path(__file__).resolve().parent
CONTENT = HERE / "content" / "site.json"
TEMPLATE = HERE / "templates" / "base.html"
ASSETS = HERE / "assets"
OUT = HERE / "docs"
DATA_PIN_LABELS = ["Brief", "Online", "Package"]   # labels of the coloured wires between the graph's nodes
YOUTUBE_HOST = "https://www.youtube-nocookie.com/embed/"  # privacy-enhanced YouTube player
# ====================


def esc(text):
    return html.escape(str(text), quote=True)


def media_html(item, root, extra_class=""):
    kind = item.get("type", "placeholder")
    cap = esc(item.get("caption", ""))
    src = item.get("src", "")
    cls = ("media " + extra_class).strip()
    if kind == "image" and src:
        return f'<div class="{cls}"><img src="{root}assets/media/{esc(src)}" alt="{cap}" loading="lazy"></div>'
    if kind == "loop" and src:
        return (f'<div class="{cls}"><video src="{root}assets/media/{esc(src)}" autoplay muted loop playsinline '
                f'preload="metadata" aria-label="{cap}"></video></div>')
    if kind == "youtube" and src:
        return (f'<div class="{cls}"><iframe src="{YOUTUBE_HOST}{esc(src)}" title="{cap}" loading="lazy" '
                f'allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" '
                f'allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>')
    return f'<div class="{cls} ph"><span><em>▶</em>{cap}</span></div>'


def chips(tags):
    return '<div class="chips">' + "".join(f"<i>{esc(t)}</i>" for t in tags) + "</div>"


def card(p, root):
    first = p["media"][0] if p.get("media") else {"type": "placeholder", "caption": p["title"]}
    return (f'<a class="card" href="{root}projects/{esc(p["slug"])}/index.html">{media_html(first, root)}'
            f'<div class="body"><div class="meta">{esc(p.get("year", ""))} · {esc(p.get("role", ""))}</div>'
            f'<h3>{esc(p["title"])}</h3><p>{esc(p["summary"])}</p>{chips(p.get("tags", []))}</div></a>')


def graph_html(home, projects, root):
    by_slug = {p["slug"]: p for p in projects}
    nodes = home["graph"]
    parts = [f'<div class="comment"><span>{esc(home["graph_comment"])}</span></div>',
             '<svg id="wires" aria-hidden="true"><defs><filter id="gl" x="-200%" y="-200%" width="500%" height="500%">'
             '<feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/>'
             '</feMerge></filter></defs><g id="paths"></g><circle id="pulse" class="pulse" r="5"/></svg>']
    for i, n in enumerate(nodes):
        last = i == len(nodes) - 1
        exec_in = f'<span class="p e" data-i="e{i}"></span>Exec' if i > 0 else ""
        exec_out = "" if last else f'<span class="p e" data-o="e{i + 1}"></span>'
        data_in = (f'<span class="p" data-i="d{i}" style="color:var(--{["violet", "blue", "amber"][i - 1]})"></span>'
                   f'{esc(DATA_PIN_LABELS[i - 1])}') if 0 < i <= len(DATA_PIN_LABELS) else ""
        data_out = (f'{esc(DATA_PIN_LABELS[i])}<span class="p" data-o="d{i + 1}" '
                    f'style="color:var(--{["violet", "blue", "amber"][i]})"></span>') if not last and i < len(DATA_PIN_LABELS) else ""
        prev = ""
        slug = n.get("preview")
        if slug and slug in by_slug and by_slug[slug].get("media"):
            m = by_slug[slug]["media"][0]
            if m.get("type") == "image" and m.get("src"):
                prev = f'<div class="prev"><img src="{root}assets/media/{esc(m["src"])}" alt=""></div>'
            elif m.get("type") == "loop" and m.get("src"):
                prev = f'<div class="prev"><video src="{root}assets/media/{esc(m["src"])}" autoplay muted loop playsinline></video></div>'
            else:
                prev = f'<div class="prev">▶ {esc(m.get("caption", ""))}</div>'
        parts.append(
            f'<div class="node {esc(n["kind"])}"><header>{esc(n["icon"])} {esc(n["title"])}<small>{esc(n["badge"])}</small></header>'
            f'<div class="row"><span>{exec_in}</span><span>{exec_out}</span></div>'
            f'<div class="row"><span>{data_in}</span><span>{data_out}</span></div>'
            f'<div class="desc">{esc(n["text"])}</div>{prev}</div>')
    parts.append('<div class="mini" aria-hidden="true"><i style="left:12px;top:22px;width:26px;background:#c22a3a"></i>'
                 '<i style="left:58px;top:28px;width:26px;background:#2a6fe0"></i><i style="left:96px;top:56px;width:26px;background:#7446d6"></i>'
                 '<i style="left:36px;top:64px;width:26px;background:#219a62"></i><b></b></div>')
    return '<div class="graph" id="graph">' + "".join(parts) + "</div>"


def page(tpl, site, root, title, content, current, body_class=""):
    nav_items = [("home", "Services", "index.html"), ("projects", "Projects", "projects/index.html"),
                 ("cv", "CV", "cv/index.html"), ("about", "About", "about/index.html")]
    nav = "".join(f'<a class="{"on" if key == current else ""}" href="{root}{href}">{label}</a>'
                  for key, label, href in nav_items)
    contact = []
    if site["contact"].get("email"):
        contact.append(f'<a href="mailto:{esc(site["contact"]["email"])}">Email</a>')
    if site["contact"].get("linkedin"):
        contact.append(f'<a href="{esc(site["contact"]["linkedin"])}" rel="me noopener">LinkedIn</a>')
    values = {"lang": site.get("language", "en"), "title": esc(title), "description": esc(site["description"]),
              "root": root, "body_class": body_class, "logo": esc(site["logo"]), "nav": nav, "content": content,
              "name": esc(site["name"]), "role": esc(site["role"]), "contact": "".join(contact)}
    out = tpl
    for k, v in values.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("  wrote", path.relative_to(HERE))


def main():
    data = json.loads(CONTENT.read_text(encoding="utf-8"))
    tpl = TEMPLATE.read_text(encoding="utf-8")
    site, home, projects = data["site"], data["home"], data["projects"]
    by_slug = {p["slug"]: p for p in projects}
    print("Building into", OUT)

    # Home
    root = ""
    featured = "".join(card(by_slug[s], root) for s in home["featured"] if s in by_slug)
    services = "".join(f'<div class="service"><h3>{esc(s["title"])}</h3><p>{esc(s["text"])}</p></div>' for s in home["services"])
    first_contact = "mailto:" + site["contact"]["email"] if site["contact"].get("email") else (site["contact"].get("linkedin") or "#")
    content = (
        f'<div class="hero"><div><div class="tag"><b></b>{esc(home["tag"])}</div>'
        f'<h1>{esc(home["title_before"])}<span class="grad">{esc(home["title_highlight"])}</span>{esc(home["title_after"])}</h1>'
        f'<p class="lead">{esc(home["lead"])}</p><div class="ctas">'
        f'<a class="cta main" href="{esc(first_contact)}"><span class="pin-x"></span>{esc(home["cta_main"])}</a>'
        f'<a class="cta alt" href="#work">{esc(home["cta_alt"])}</a></div></div>'
        f'{graph_html(home, projects, root)}</div>'
        f'<section class="wrap"><h2>{esc(home["services_title"])}</h2><p class="sub"></p><div class="services">{services}</div></section>'
        f'<section class="wrap" id="work"><h2>{esc(home["featured_title"])}</h2><p class="sub"></p>'
        f'<div class="cards two">{featured}</div><p class="sub"><a class="cta alt" href="projects/index.html">All projects</a></p></section>')
    write(OUT / "index.html", page(tpl, site, root, f'{site["name"]} · {site["role"]}', content, "home", "home"))

    # Projects list
    root = "../"
    pp = data["projects_page"]
    content = (f'<div class="wrap page-head"><h1>{esc(pp["title"])}</h1><p class="lead">{esc(pp["lead"])}</p></div>'
               f'<section class="wrap" style="padding-top:0"><div class="cards">{"".join(card(p, root) for p in projects)}</div></section>')
    write(OUT / "projects" / "index.html", page(tpl, site, root, f'{pp["title"]} · {site["name"]}', content, "projects"))

    # One page per project
    root = "../../"
    for p in projects:
        gallery = "".join(f'<figure>{media_html(m, root)}' + ("" if m.get("type", "placeholder") == "placeholder" else f'<figcaption>{esc(m.get("caption", ""))}</figcaption>') + "</figure>" for m in p.get("media", []))
        body = "".join(f"<p>{esc(t)}</p>" for t in p.get("body", []))
        content = (f'<div class="wrap page-head"><a class="back" href="{root}projects/index.html">← All projects</a>'
                   f'<h1>{esc(p["title"])}</h1><p class="lead">{esc(p["summary"])}</p></div>'
                   f'<section class="wrap" style="padding-top:0"><div class="project-grid"><div><div class="gallery">{gallery}</div>'
                   f'<div class="prose" style="margin-top:34px">{body}</div></div>'
                   f'<aside class="facts"><dl><dt>Year</dt><dd>{esc(p.get("year", ""))}</dd><dt>Role</dt><dd>{esc(p.get("role", ""))}</dd></dl>'
                   f'{chips(p.get("tags", []))}</aside></div></section>')
        write(OUT / "projects" / p["slug"] / "index.html", page(tpl, site, root, f'{p["title"]} · {site["name"]}', content, "projects"))

    # CV
    root = "../"
    cv = data["cv"]
    secs = "".join(f'<div class="cv-section"><h2>{esc(s["title"])}</h2>' +
                   "".join(f'<div class="cv-row"><span>{esc(i["when"])}</span><span>{esc(i["what"])}</span></div>' for i in s["items"]) +
                   "</div>" for s in cv["sections"])
    pdf = f'<p style="margin-top:20px"><a class="cta alt" href="{root}assets/media/{esc(cv["pdf"])}">Download the PDF</a></p>' if cv.get("pdf") else ""
    content = (f'<div class="wrap page-head"><h1>{esc(cv["title"])}</h1><p class="lead">{esc(cv["lead"])}</p></div>'
               f'<section class="wrap" style="padding-top:0">{secs}{pdf}</section>')
    write(OUT / "cv" / "index.html", page(tpl, site, root, f'{cv["title"]} · {site["name"]}', content, "cv"))

    # About
    ab = data["about"]
    content = (f'<div class="wrap page-head"><h1>{esc(ab["title"])}</h1></div>'
               f'<section class="wrap prose" style="padding-top:0">{"".join(f"<p>{esc(t)}</p>" for t in ab["body"])}</section>')
    write(OUT / "about" / "index.html", page(tpl, site, root, f'{ab["title"]} · {site["name"]}', content, "about"))

    # Assets (copied over, never deleted) and the file that tells GitHub Pages not to run Jekyll
    shutil.copytree(ASSETS, OUT / "assets", dirs_exist_ok=True)
    write(OUT / ".nojekyll", "")
    print("Done.")


if __name__ == "__main__":
    main()
