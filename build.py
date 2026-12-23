"""Build the site: reads content/site.json and templates/base.html, writes the finished pages to docs/.

Usage (from this folder):  python build.py
Python 3.8 or later, nothing to install. docs/ is the folder GitHub Pages publishes.
The script overwrites the pages it makes; it never deletes anything. A page or media file
you remove from site.json stays in docs/ until you delete it yourself (the script lists them).
Mistakes in site.json: an error stops the script before anything is written; a warning does not.
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

# ===== SETTINGS =====
HERE = Path(__file__).resolve().parent
CONTENT = HERE / "content" / "site.json"
TEMPLATE = HERE / "templates" / "base.html"
ASSETS = HERE / "assets"
OUT = HERE / "docs"
WIRE_COLORS = ["violet", "blue", "amber"]   # coloured wires between the graph's nodes (names of colours in site.css)
YOUTUBE_HOST = "https://www.youtube-nocookie.com/embed/"  # privacy-enhanced YouTube player
NODE_KINDS = ["event", "func", "tool", "return"]   # kinds of nodes (their colours are in site.css)
PLACEHOLDER_TEXT = "Footage coming soon"   # shown where a project has no image yet (its caption is only a note for you)
MAX_MEDIA_MB = 10   # a heavier image or loop gives a warning
# ====================


# ===== CHECKS (before any page is written) =====
REQUIRED = {   # fields the pages cannot do without
    "site": ["name", "logo", "role", "description", "url", "contact"],
    "home": ["tag", "title_before", "title_highlight", "title_after", "lead", "cta_main", "cta_alt",
             "services_title", "services", "featured_title", "featured"],
    "projects_page": ["title", "lead"],
    "cv": ["title", "lead", "sections"],
    "about": ["title", "body"],
}


def check(data):
    """Return (errors, warnings, placeholders). An error stops the build; a warning does not."""
    errors, warnings, placeholders = [], [], []

    def need(item, fields, where):
        for f in fields:
            if f not in item:
                errors.append(f'{where}: the field "{f}" is missing.')

    for part in list(REQUIRED) + ["graphs", "projects"]:
        if part not in data:
            errors.append(f'the part "{part}" is missing.')
    if errors:
        return errors, warnings, placeholders
    for part, fields in REQUIRED.items():
        need(data[part], fields, part)
    for i, s in enumerate(data["home"].get("services", []), 1):
        need(s, ["title", "text"], f"home, service {i}")
    for i, s in enumerate(data["cv"].get("sections", []), 1):
        need(s, ["title", "items"], f"cv, section {i}")
        for j, item in enumerate(s.get("items", []), 1):
            need(item, ["when", "what"], f"cv, section {i}, line {j}")

    slugs = []
    for i, p in enumerate(data["projects"], 1):
        where = f'project {i} ("{p.get("title", "no title")}")'
        need(p, ["slug", "title", "summary"], where)
        slug = p.get("slug")
        if slug is None:
            continue
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(slug)):
            errors.append(f'{where}: the slug "{slug}" may only have small letters, digits and single hyphens (my-game).')
        if slug in slugs:
            errors.append(f'{where}: the slug "{slug}" is already used by another project.')
        slugs.append(slug)
        for j, m in enumerate(p.get("media", []), 1):
            check_media(m, f"{where}, media {j}", warnings, placeholders)
            if j == 1 and m.get("type") == "youtube" and not m.get("poster"):
                warnings.append(f'{where}, media 1: a YouTube video needs a "poster" image, shown on the project card.')

    for slug in data["home"].get("featured", []):
        if slug not in slugs:
            warnings.append(f'home, featured: no project has the slug "{slug}", so its card is not shown.')
    for name, graph in data["graphs"].items():
        if name.startswith("_"):
            continue
        need(graph, ["nodes"], f'graph "{name}"')
        nodes = graph.get("nodes", [])
        if len(nodes) > len(WIRE_COLORS) + 1:
            warnings.append(f'graph "{name}": only the first {len(WIRE_COLORS) + 1} nodes are shown.')
        for i, n in enumerate(nodes, 1):
            where = f'graph "{name}", node {i}'
            need(n, ["kind", "icon", "title", "badge", "text"], where)
            if n.get("kind") not in NODE_KINDS:
                warnings.append(f'{where}: unknown kind "{n.get("kind")}" (use {", ".join(NODE_KINDS)}).')
            if n.get("project") and n["project"] not in slugs:
                warnings.append(f'{where}: no project has the slug "{n["project"]}", so the node has no link.')
    for part in ("home", "about"):
        name = data[part].get("graph")
        if name and (name.startswith("_") or name not in data["graphs"]):
            warnings.append(f'{part}: there is no graph called "{name}", so none is shown.')
    pdf = data["cv"].get("pdf")
    if pdf and not has_file(pdf):
        warnings.append(f'cv: the file assets/media/{pdf} does not exist.')
    if not data["site"].get("contact", {}).get("email") and not data["site"].get("contact", {}).get("linkedin"):
        warnings.append("site, contact: no email and no LinkedIn, so the contact button leads nowhere.")

    # Files that are still in docs/ although nothing makes them any more
    if (OUT / "projects").is_dir():
        for d in sorted((OUT / "projects").iterdir()):
            if d.is_dir() and d.name not in slugs:
                warnings.append(f"docs/projects/{d.name}: this page is no longer in site.json but is still published. Delete the folder yourself if you no longer want it.")
    if (OUT / "assets").is_dir():
        for f in sorted((OUT / "assets").rglob("*")):
            rel = f.relative_to(OUT / "assets")
            if f.is_file() and not (ASSETS / rel).exists():
                warnings.append(f"docs/assets/{rel.as_posix()}: this file is no longer in assets/ but is still published. Delete it yourself if you no longer want it.")
    return errors, warnings, placeholders


def has_file(name):
    """True if assets/media/ has this file, with the same capitals (GitHub Pages tells them apart, Windows does not)."""
    folder = (ASSETS / "media" / name).parent
    return folder.is_dir() and Path(name).name in [f.name for f in folder.iterdir()]


def check_media(m, where, warnings, placeholders):
    kind, src = m.get("type", "placeholder"), m.get("src", "")
    if kind == "placeholder":
        placeholders.append(where)
    elif kind not in ("image", "loop", "youtube"):
        warnings.append(f'{where}: unknown type "{kind}" (use image, loop, youtube or placeholder).')
    elif not src:
        warnings.append(f'{where}: "src" is empty, so a placeholder is shown.')
    elif kind == "youtube":
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", src):
            warnings.append(f'{where}: "{src}" does not look like a YouTube video id (the 11 characters after v= in the link).')
    elif not has_file(src):
        warnings.append(f"{where}: the file assets/media/{src} does not exist (check the spelling and the capitals).")
    else:
        size = (ASSETS / "media" / src).stat().st_size / 1e6
        if size > MAX_MEDIA_MB:
            warnings.append(f"{where}: {src} weighs {size:.0f} MB (advised: {MAX_MEDIA_MB} MB at most). Shrink it, or put long videos on YouTube.")
    if m.get("poster") and not has_file(m["poster"]):
        warnings.append(f'{where}: the poster assets/media/{m["poster"]} does not exist (check the spelling and the capitals).')
    if kind in ("image", "loop", "youtube") and not m.get("caption"):
        warnings.append(f'{where}: no "caption" (it is also what screen readers say).')


def load():
    try:
        return json.loads(CONTENT.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"ERROR in content/site.json, line {e.lineno}, column {e.colno}: {e.msg}.\n"
                 "Often a comma or a quote is missing or left over, on this line or the one before.\nNothing was written.")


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
    return f'<div class="{cls} ph"><span>{esc(PLACEHOLDER_TEXT)}</span></div>'


def still(item):
    """The media as shown inside a link (project card, graph node): never a player, which would catch the click.
    A YouTube video shows its "poster" image, or a placeholder if it has none."""
    if item.get("type") != "youtube":
        return item
    if item.get("poster"):
        return {"type": "image", "src": item["poster"], "caption": item.get("caption", "")}
    return {"type": "placeholder", "caption": item.get("caption", "")}


def chips(tags):
    return '<div class="chips">' + "".join(f"<i>{esc(t)}</i>" for t in tags) + "</div>"


def card(p, root, level=3):
    first = p["media"][0] if p.get("media") else {"type": "placeholder", "caption": p["title"]}
    return (f'<a class="card" href="{root}projects/{esc(p["slug"])}/index.html">{media_html(still(first), root)}'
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
            m = still(project["media"][0])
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
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), m.group(0)), tpl)   # one pass: the content is never replaced


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("  wrote", path.relative_to(HERE))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")   # a title with a rare character must not stop the script
    data = load()
    errors, warnings, placeholders = check(data)
    if errors:
        sys.exit("ERROR in content/site.json:\n" + "\n".join("  - " + e for e in errors) + "\nNothing was written.")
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
    if placeholders:
        print(f"\nStill a placeholder ({len(placeholders)}):\n" + "\n".join("  - " + p for p in placeholders))
    if warnings:
        print(f"\nWARNING, to check before publishing ({len(warnings)}):\n" + "\n".join("  - " + w for w in warnings))


if __name__ == "__main__":
    main()
