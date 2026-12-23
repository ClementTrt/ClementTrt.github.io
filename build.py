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
WIRE_COLORS = ["violet", "blue", "amber"]   # coloured wires between the graph's nodes (names of colours in site.css)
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


def card(p, root, level=3):
    first = p["media"][0] if p.get("media") else {"type": "placeholder", "caption": p["title"]}
    return (f'<a class="card" href="{root}projects/{esc(p["slug"])}/index.html">{media_html(first, root)}'
            f'<div class="body"><div class="meta">{esc(p.get("year", ""))} · {esc(p.get("role", ""))}</div>'
            f'<h{level}>{esc(p["title"])}</h{level}><p>{esc(p["summary"])}</p>{chips(p.get("tags", []))}</div></a>')


def graph_html(graph, projects, root):
    if not graph:
        return ""
    by_slug = {p["slug"]: p for p in projects}
    nodes = graph["nodes"][:len(WIRE_COLORS) + 1]
    title = f'<span>{esc(graph["comment"])}</span>' if graph.get("comment") else ""
    parts = [f'<div class="comment">{title}</div>',
             '<svg id="wires" aria-hidden="true"><defs><filter id="gl" x="-200%" y="-200%" width="500%" height="500%">'
             '<feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/>'
             '</feMerge></filter></defs><g id="paths"></g><circle id="pulse" class="pulse" r="5"/></svg>']
    for i, n in enumerate(nodes):
        last = i == len(nodes) - 1
        exec_in = f'<span class="p e" data-i="e{i}"></span>' if i > 0 else ""
        exec_out = "" if last else f'<span class="p e" data-o="e{i + 1}"></span>'
        data_in = data_out = ""
        if i > 0:
            data_in = (f'<span class="p" data-i="d{i}" style="color:var(--{WIRE_COLORS[i - 1]})"></span>'
                       f'{esc(nodes[i - 1].get("out", ""))}')
        if not last:
            data_out = f'{esc(n.get("out", ""))}<span class="p" data-o="d{i + 1}" style="color:var(--{WIRE_COLORS[i]})"></span>'
        project = by_slug.get(n.get("project"))
        href = f'{root}projects/{esc(project["slug"])}/index.html' if project else ""
        prev = ""
        if project and project.get("media"):
            m = project["media"][0]
            if m.get("type") == "image" and m.get("src"):
                prev = f'<div class="prev"><img src="{root}assets/media/{esc(m["src"])}" alt=""></div>'
            elif m.get("type") == "loop" and m.get("src"):
                prev = f'<div class="prev"><video src="{root}assets/media/{esc(m["src"])}" autoplay muted loop playsinline></video></div>'
        link = f'<a class="open" href="{href}" aria-label="Open project: {esc(project["title"])}">Open project →</a>' if project else ""
        parts.append(
            f'<div class="node pos{i} {esc(n["kind"])}"' + (f' data-href="{href}"' if href else "") + '>'
            f'<header>{esc(n["icon"])} {esc(n["title"])}<small>{esc(n["badge"])}</small></header>'
            f'<div class="row"><span>{exec_in}</span><span>{exec_out}</span></div>'
            f'<div class="row"><span>{data_in}</span><span>{data_out}</span></div>'
            f'<div class="desc">{esc(n["text"])}</div>{link}{prev}</div>')
    return '<div class="graph" id="graph">' + "".join(parts) + "</div>"


def page(tpl, site, root, title, content, current, body_class="", path="", description=""):
    nav_items = [("home", "Services", "index.html"), ("projects", "Projects", "projects/index.html"),
                 ("cv", "CV", "cv/index.html"), ("about", "About", "about/index.html")]
    on = ' class="on" aria-current="page"'
    nav = "".join(f'<a{on if key == current else ""} href="{root}{href}">{label}</a>'
                  for key, label, href in nav_items)
    contact = []
    if site["contact"].get("email"):
        contact.append(f'<a href="mailto:{esc(site["contact"]["email"])}">{esc(site["contact"]["email"])}</a>')
    if site["contact"].get("linkedin"):
        contact.append(f'<a href="{esc(site["contact"]["linkedin"])}" rel="me noopener">LinkedIn</a>')
    values = {"lang": site.get("language", "en"), "title": esc(title), "description": esc(description or site["description"]),
              "url": esc(site["url"].rstrip("/") + "/" + path),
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
        f'{graph_html(data["graphs"].get(home.get("graph")), projects, root)}</div>'
        f'<section class="wrap"><h2>{esc(home["services_title"])}</h2><p class="sub"></p><div class="services">{services}</div></section>'
        f'<section class="wrap" id="work"><h2>{esc(home["featured_title"])}</h2><p class="sub"></p>'
        f'<div class="cards two">{featured}</div><p class="sub"><a class="cta alt" href="projects/index.html">All projects</a></p></section>')
    write(OUT / "index.html", page(tpl, site, root, f'{site["name"]} · {site["role"]}', content, "home", "home"))

    # Projects list
    root = "../"
    pp = data["projects_page"]
    content = (f'<div class="wrap page-head"><h1>{esc(pp["title"])}</h1><p class="lead">{esc(pp["lead"])}</p></div>'
               f'<section class="wrap" style="padding-top:0"><div class="cards">{"".join(card(p, root, 2) for p in projects)}</div></section>')
    write(OUT / "projects" / "index.html", page(tpl, site, root, f'{pp["title"]} · {site["name"]}', content, "projects",
                                               path="projects/", description=pp["lead"]))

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
        write(OUT / "projects" / p["slug"] / "index.html", page(tpl, site, root, f'{p["title"]} · {site["name"]}', content, "projects",
                                                              path=f'projects/{p["slug"]}/', description=p["summary"]))

    # CV
    root = "../"
    cv = data["cv"]
    secs = "".join(f'<div class="cv-section"><h2>{esc(s["title"])}</h2>' +
                   "".join(f'<div class="cv-row"><span>{esc(i["when"])}</span><span>{esc(i["what"])}</span></div>' for i in s["items"]) +
                   "</div>" for s in cv["sections"])
    pdf = f'<p style="margin-top:20px"><a class="cta alt" href="{root}assets/media/{esc(cv["pdf"])}">Download the PDF</a></p>' if cv.get("pdf") else ""
    content = (f'<div class="wrap page-head"><h1>{esc(cv["title"])}</h1><p class="lead">{esc(cv["lead"])}</p></div>'
               f'<section class="wrap" style="padding-top:0">{secs}{pdf}</section>')
    write(OUT / "cv" / "index.html", page(tpl, site, root, f'{cv["title"]} · {site["name"]}', content, "cv",
                                         path="cv/", description=cv.get("description", "")))

    # About
    ab = data["about"]
    content = (f'<div class="wrap page-head"><h1>{esc(ab["title"])}</h1></div>'
               f'<section class="wrap about-grid" style="padding-top:0"><div class="prose">{"".join(f"<p>{esc(t)}</p>" for t in ab["body"])}</div>'
               f'{graph_html(data["graphs"].get(ab.get("graph")), projects, root)}</section>')
    write(OUT / "about" / "index.html", page(tpl, site, root, f'{ab["title"]} · {site["name"]}', content, "about",
                                            path="about/", description=ab.get("description", "")))

    # Assets (copied over, never deleted) and the file that tells GitHub Pages not to run Jekyll
    shutil.copytree(ASSETS, OUT / "assets", dirs_exist_ok=True)
    write(OUT / ".nojekyll", "")
    print("Done.")


if __name__ == "__main__":
    main()
