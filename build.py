"""Build the site: reads content/*.json and templates/base.html, writes the finished pages to docs/.

Usage (from this folder):  python build.py
Python 3.8 or later, nothing to install. GitHub runs this script and publishes docs/ after each change.
The script overwrites the pages it makes; it never deletes anything. A page or media file
you remove from the content stays in docs/ until you delete it yourself (the script lists them).
Mistakes in the content: an error stops the script before anything is written; a warning does not.
"""
import html
import http.client
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import cv_pdf

# ===== SETTINGS =====
HERE = Path(__file__).resolve().parent
CONTENT = HERE / "content"   # one file per part of the site
TEMPLATE = HERE / "templates" / "base.html"
ASSETS = HERE / "assets"
OUT = HERE / "docs"
EDITOR = HERE / "admin"   # the online editor, copied as it is
WIRE_COLORS = ["violet", "blue", "amber"]   # coloured wires between the graph's nodes (names of colours in site.css)
YOUTUBE_HOST = "https://www.youtube-nocookie.com/embed/"  # privacy-enhanced YouTube player
YOUTUBE_THUMBS = ["https://i.ytimg.com/vi/{id}/maxresdefault.jpg", "https://i.ytimg.com/vi/{id}/hqdefault.jpg"]   # tried in this order
THUMB_PREFIX = "youtube-"   # the thumbnails saved in docs/assets/media/ start with this
NODE_KINDS = ["event", "func", "tool", "return"]   # kinds of nodes (their colours are in site.css)
MEDIA_PATH = "/assets/media/"   # the online editor writes this before a media file's name
MAX_MEDIA_MB = 50   # a heavier image or loop gives a warning; the same limit is in admin/config.yml and admin/aide.js
SHARE = "assets/share/"   # JPEG pictures for links shared on LinkedIn, Discord...: default.jpg, and <name of a media file>.jpg
SHARE_SIZE = (1200, 630)   # size of the pictures in that folder
TO_FILL = "[to complete]"   # the legal page stays hidden while it contains this
# ====================


# ===== CHECKS (before any page is written) =====
REQUIRED = {   # fields the pages cannot do without
    "site": ["name", "logo", "role", "description", "url", "contact"],
    "home": ["tag", "title_before", "title_highlight", "title_after", "lead", "cta_main", "cta_alt",
             "services_title", "services", "featured_title", "featured"],
    "projects_page": ["title", "lead"],
    "cv": ["title", "lead", "sections"],
    "about": ["title", "body"],
    "interface": ["menu", "skip", "nav_home", "nav_projects", "nav_cv", "nav_about", "all_projects", "open_project",
                  "year", "role", "download_pdf", "no_media", "show", "enlarge", "previous", "next", "close",
                  "context", "training_project", "process", "not_found_title", "not_found_text", "home"],
    "legal": ["title", "sections"],
}
LISTS = {"services": dict, "featured": str, "nodes": dict, "projects": dict, "tags": str, "body": str, "media": dict,
         "sections": dict, "items": dict, "points": str}   # these fields must be lists, and of what
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
USED_MEDIA = set()   # the files of assets/media/ that a page shows, filled by media_url(): only these are published
PAGES = []   # the finished pages, kept in memory until every one of them is ready
ADDRESSES = []   # the public address of each page, for sitemap.xml
UI = {}   # the words of the menu and buttons (content/interface.json), filled by main()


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
    check_shape(data, "content", errors)
    if errors:
        return errors, warnings, placeholders
    for part, fields in REQUIRED.items():
        need(data[part], fields, part)
    for i, s in enumerate(data["home"].get("services", []), 1):
        need(s, ["title", "text"], f"home, service {i}")
    for i, s in enumerate(data["cv"].get("sections", []), 1):
        need(s, ["title", "items"], f"cv, section {i}")
        for j, item in enumerate(s.get("items", []), 1):
            need(item, ["when"], f"cv, section {i}, line {j}")
            if not any(item.get(k) for k in ("title", "project", "what", "points")):
                warnings.append(f"cv, section {i}, line {j}: nothing is written next to \"{item.get('when', '')}\".")

    fix_contact(data["site"].get("contact", {}), warnings)
    for i, s in enumerate(data["legal"].get("sections", []), 1):
        need(s, ["title", "body"], f"legal, section {i}")
    if is_on(data["legal"], "show") and TO_FILL in json.dumps(data["legal"]):
        warnings.append(f'legal: the page still contains "{TO_FILL}", so it stays hidden.')
        data["legal"]["show"] = "False"
    code = data["site"].get("google_verification", "")
    if code:   # the code alone, or the whole tag that Google gives
        found = re.search(r'content=["\']([\w-]+)["\']', code) or re.fullmatch(r"\s*([\w-]{20,})\s*", code)
        data["site"]["google_verification"] = found.group(1) if found else ""
        if not found:
            warnings.append("site: the verification code for Google is not understood, so it is left out.")

    slugs, shown = [], []   # shown: the projects that visitors can see
    for i, p in enumerate(data["projects"], 1):
        where = f'project {i} ("{p.get("title", "no title")}")'
        need(p, ["slug", "title", "summary"], where)
        slug = p.get("slug")
        if slug is None:
            continue
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(slug)):
            errors.append(f'{where}: the slug "{slug}" may only have small letters, digits and single hyphens (my-game).')
        if slug in slugs:   # a copied project: give it its own address rather than block the whole site
            n = 2
            while f"{slug}-{n}" in slugs or any(q.get("slug") == f"{slug}-{n}" for q in data["projects"]):
                n += 1
            warnings.append(f'{where}: the slug "{slug}" is already used by another project, so this one becomes "{slug}-{n}".')
            p["slug"] = slug = f"{slug}-{n}"
        slugs.append(slug)
        if not is_on(p, "show"):
            continue   # hidden: nothing is missing on the site
        shown.append(slug)
        if p.get("training", "False") not in ("True", "False"):
            warnings.append(f'{where}: "training" must be true or false, so the project is not put with the training projects.')
        for j, m in enumerate(p.get("media", []), 1):
            check_media(m, f"{where}, media {j}", warnings, placeholders)

    for slug in data["home"].get("featured", []):
        if slug not in shown:
            warnings.append(f'home, featured: {missing(slug, slugs)}, so its card is not shown.')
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
            if n.get("project") and n["project"] not in shown:
                warnings.append(f'{where}: {missing(n["project"], slugs)}, so the node has no link.')
    for part in ("home", "about"):
        name = data[part].get("graph")
        if name and (name.startswith("_") or name not in data["graphs"]):
            warnings.append(f'{part}: there is no graph called "{name}", so none is shown.')
    for i, s in enumerate(data["cv"].get("sections", []), 1):
        for j, item in enumerate(s.get("items", []), 1):
            if item.get("project") and item["project"] not in shown:
                warnings.append(f'cv, section {i}, line {j}: {missing(item["project"], slugs)}, so the line has no link.')
    options = data.setdefault("cv_pdf", {})
    if options.get("file") and not has_file(options["file"]):
        warnings.append(f'cv_pdf: the file assets/media/{options["file"]} does not exist, so the PDF is made from the CV.')
        options["file"] = ""
    if options.get("color") and not re.fullmatch(r"#[0-9a-fA-F]{6}", options["color"]):
        warnings.append(f'cv_pdf: the colour "{options["color"]}" is not understood (example: #5fe39a), so it is left out.')
        options["color"] = ""
    if not data["site"].get("contact", {}).get("email") and not data["site"].get("contact", {}).get("linkedin"):
        warnings.append("site, contact: no email and no LinkedIn, so the contact button leads nowhere.")

    # Files still in docs/ on this computer although nothing makes them any more (GitHub starts from an empty docs/)
    if (OUT / "projects").is_dir():
        for d in sorted((OUT / "projects").iterdir()):
            if d.is_dir() and d.name not in shown and (d / "index.html").exists():
                warnings.append(f"docs/projects/{d.name}: this page is no longer in the content. The old copy stays in docs/ on this computer only, until you delete it.")
    if (OUT / "assets").is_dir():
        for f in sorted((OUT / "assets").rglob("*")):
            rel = f.relative_to(OUT / "assets")
            if f.is_file() and not (ASSETS / rel).exists() and not f.name.startswith(THUMB_PREFIX) and rel.as_posix() != "media/" + pdf_name(data["site"]):
                warnings.append(f"docs/assets/{rel.as_posix()}: this file is no longer in assets/. The old copy stays in docs/ on this computer only, until you delete it.")
    return errors, warnings, placeholders


def pdf_name(site):
    """cv-first-last.pdf, from the name on the site."""
    plain = unicodedata.normalize("NFKD", site["name"]).encode("ascii", "ignore").decode().lower()
    return "-".join(["cv"] + re.findall(r"[a-z0-9]+", plain)) + ".pdf"


def is_on(item, field):
    """A switch of the editor (true or false, turned into a text by clean()). Without it: on."""
    return str(item.get(field, "True")).strip().capitalize() != "False"


def missing(slug, slugs):
    return f'the project "{slug}" is hidden' if slug in slugs else f'no project has the slug "{slug}"'


def check_shape(value, where, errors):
    """Every part must be a group of fields, and every list a list: anything else would stop the script halfway."""
    for key, v in value.items():
        if key.startswith("_"):
            continue
        spot = f"{where}, {key}"
        if where == "content" and key == "projects" or where != "content" and key in LISTS and not (key == "projects" and isinstance(v, dict)):
            if not isinstance(v, list):
                errors.append(f"{spot}: this must be a list.")
                continue
            for i, item in enumerate(v, 1):
                if not isinstance(item, LISTS[key]):
                    errors.append(f"{spot}, item {i}: this must be {'a text' if LISTS[key] is str else 'a group of fields'}.")
                elif isinstance(item, dict):
                    check_shape(item, f"{spot}, item {i}", errors)
        elif isinstance(v, dict):
            check_shape(v, spot, errors)
        elif where in ("content", "content, graphs") or key == "contact" or isinstance(v, list):
            errors.append(f"{spot}: this must be {'a text' if isinstance(v, list) else 'a group of fields'}.")


def fix_contact(contact, warnings):
    """A link typed without https:// is completed; anything that is not a web address is left out."""
    link = contact.get("linkedin", "").strip()
    if link and not re.match(r"https?://", link):
        if re.match(r"([a-z0-9-]+\.)+[a-z]{2,}/", link):
            contact["linkedin"] = "https://" + link
        else:
            warnings.append(f'site, contact: "{link}" is not a web address (https://...), so the LinkedIn link is not shown.')
            contact["linkedin"] = ""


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
        if not VIDEO_ID.fullmatch(src):
            warnings.append(f'{where}: "{src}" is not the link of a YouTube video, so a placeholder is shown.')
    elif not has_file(src):
        warnings.append(f"{where}: the file assets/media/{src} does not exist (check the spelling and the capitals), so a placeholder is shown.")
        m["type"] = "placeholder"
    else:
        size = (ASSETS / "media" / src).stat().st_size / 1e6
        if size > MAX_MEDIA_MB:
            warnings.append(f"{where}: {src} weighs {size:.0f} MB (advised: {MAX_MEDIA_MB} MB at most). Shrink it, or put long videos on YouTube.")
    if m.get("framing") and frame_style(m["framing"]) is None:
        warnings.append(f'{where}: the framing "{m["framing"]}" is not understood, so the picture is centred.')
    if m.get("poster") and not has_file(m["poster"]):
        warnings.append(f'{where}: the poster assets/media/{m["poster"]} does not exist (check the spelling and the capitals).')
        del m["poster"]
    if kind in ("image", "loop", "youtube") and not m.get("caption"):
        warnings.append(f'{where}: no "caption" (it is also what screen readers say).')


def load():
    """Read every file of content/ into one dictionary."""
    data, origin = {}, {}
    for f in sorted(CONTENT.glob("*.json")):
        try:
            parts = json.loads(f.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as e:
            sys.exit(f"ERROR in content/{f.name}, line {e.lineno}, column {e.colno}: {e.msg}.\n"
                     "Often a comma or a quote is missing or left over, on this line or the one before.\nNothing was written.")
        if not isinstance(parts, dict):
            sys.exit(f"ERROR in content/{f.name}: the file must start with {{ and end with }}.\nNothing was written.")
        for part, value in parts.items():
            if part in data:
                sys.exit(f'ERROR: the part "{part}" is both in content/{origin[part]} and in content/{f.name}.\nNothing was written.')
            data[part], origin[part] = clean(value), f.name
    return data


def clean(value):
    """Accept what the online editor writes: /assets/media/name.jpg for a file, a whole link for a YouTube video.
    An empty value (null) counts as a missing field, and a number as a text."""
    if isinstance(value, list):
        return [clean(v) for v in value if v is not None]
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dict):
        value = {k: clean(v) for k, v in value.items() if v is not None}
        for field in ("body", "points"):   # one paragraph or bullet per line; a dash typed at the start of a bullet is not needed
            if isinstance(value.get(field), str):
                lines = [t.strip() for t in value[field].splitlines()]
                value[field] = [t for t in (re.sub(r"^[-•*]\s+", "", t) if field == "points" else t for t in lines) if t]
        if "training" in value:
            value["training"] = str(value["training"]).strip().capitalize()   # true, "true" and "True" all count
        if value.get("type") == "youtube":
            found = re.search(r"(?:youtu\.be/|[?&]v=|/(?:shorts|embed|live)/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])", str(value.get("src", "")))
            if found:
                value["src"] = found.group(1)
        return value
    if isinstance(value, str) and value.startswith(MEDIA_PATH):
        return value[len(MEDIA_PATH):]
    return value


def esc(text):
    return html.escape(str(text), quote=True)


def media_url(name, root):
    """The address of a file of assets/media/ in a page. The file is then published with the site."""
    USED_MEDIA.add(name)
    return f"{root}assets/media/{esc(urllib.parse.quote(name))}"


def frame_style(framing, zoom=True):
    """What stays visible when a picture is cut: "30 60 140" = 30 % across, 60 % down, zoom 140 % (written by admin/cadrage.js).
    None if it is not understood."""
    if not re.fullmatch(r"\d{1,3} \d{1,3} \d{3}", framing):
        return None
    x, y, z = map(int, framing.split())
    if x > 100 or y > 100 or not 100 <= z <= 300:
        return None
    style = "" if (x, y) == (50, 50) else f"object-position:{x}% {y}%"
    if zoom and z > 100:
        style += (";" if style else "") + f"transform:scale({z / 100:g});transform-origin:{x}% {y}%"
    return style


def framed(item):
    """The style attribute of a picture. No zoom on a video: it would push its buttons out of the frame."""
    style = frame_style(item.get("framing", ""), item.get("type") != "loop")
    return f' style="{style}"' if style else ""


def media_html(item, root, extra_class=""):
    kind = item.get("type", "placeholder")
    cap = esc(item.get("caption", ""))
    src = item.get("src", "")
    cls = ("media " + extra_class).strip()
    if kind == "image" and src:
        return f'<div class="{cls}"><img src="{media_url(src, root)}" alt="{cap}"{framed(item)} loading="lazy"></div>'
    if kind == "loop" and src:
        # Never loaded nor played on its own: site.js starts it when it can be seen (project page) or pointed at (card)
        poster = f'poster="{media_url(item["poster"], root)}" preload="none"' if item.get("poster") else 'preload="metadata"'
        return (f'<div class="{cls}"><video src="{media_url(src, root)}" {poster} muted loop playsinline '
                f'aria-label="{cap}"{framed(item)}></video></div>')
    if kind == "youtube" and VIDEO_ID.fullmatch(src):
        return (f'<div class="{cls}"><iframe src="{YOUTUBE_HOST}{esc(src)}" title="{cap}" loading="lazy" '
                f'allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" '
                f'allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>')
    return f'<div class="{cls} ph"><span>{esc(UI["no_media"])}</span></div>'


def still(item):
    """The media as shown inside a link (project card, graph node): never a player, which would catch the click.
    A YouTube video shows its "poster" image, or a placeholder if it has none (see add_thumbnails)."""
    if item.get("type") != "youtube":
        return item
    if item.get("poster"):
        return {"type": "image", "src": item["poster"], "caption": item.get("caption", "")}
    return {"type": "placeholder", "caption": item.get("caption", "")}


def add_thumbnails(projects, warnings):
    """Give a "poster" to each YouTube video that has none: the video's own thumbnail, for the card and the small pictures.
    It is saved with the site, so visitors do not contact YouTube before they open the video. No connection: a warning, never an error."""
    for p, m in [(p, m) for p in projects for m in p.get("media", [])]:
        video = str(m.get("src", ""))
        if m.get("type") != "youtube" or m.get("poster") or not VIDEO_ID.fullmatch(video):
            continue
        name = f"{THUMB_PREFIX}{video}.jpg"
        target = OUT / "assets" / "media" / name
        for url in ([] if target.exists() else YOUTUBE_THUMBS):
            try:
                with urllib.request.urlopen(url.format(id=video), timeout=10) as answer:
                    image = answer.read(3_000_000)
            except (OSError, ValueError, http.client.HTTPException):
                continue
            if image.startswith(b"\xff\xd8"):   # really a JPEG image
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(image)
                break
        if target.exists():
            m["poster"] = name
        else:
            warnings.append(f'project "{p["title"]}": the thumbnail of its YouTube video could not be fetched, so a placeholder is shown instead.')


def viewer(media, root, title):
    """The media of a project page: one large at a time, and a strip of small pictures to choose from (see site.js).
    Without JavaScript, they are all shown one below the other."""
    figures, thumbs = "", ""
    for i, m in enumerate(media):
        kind = m.get("type", "placeholder")
        cap = "" if kind == "placeholder" else esc(m.get("caption", ""))   # the note of a placeholder is never published
        name = cap or f"{esc(title)}, {i + 1}"
        shown = media_html(m, root).replace("<video ", "<video controls ")
        zoom = (f'<button type="button" class="zoom" aria-label="{esc(UI["enlarge"])}: {name}">⤢</button>'
                if kind in ("image", "loop") and m.get("src") else "")
        text = f"<figcaption>{cap}</figcaption>" if cap else ""
        figures += f'<figure{" class=on" if i == 0 else ""} data-name="{name}"><div class="frame">{shown}{zoom}</div>{text}</figure>'
        small = still(m)
        if small.get("type") == "image" and small.get("src"):
            picture = f'<img src="{media_url(small["src"], root)}" alt=""{framed(small)}>'
        elif small.get("type") == "loop" and small.get("poster"):
            picture = f'<img src="{media_url(small["poster"], root)}" alt=""{framed(small)}>'
        elif small.get("type") == "loop" and small.get("src"):
            picture = f'<video src="{media_url(small["src"], root)}" muted playsinline preload="metadata"{framed(small)}></video>'
        else:
            picture = ""
        play = '<b aria-hidden="true">▶</b>' if kind in ("loop", "youtube") else ""
        thumbs += (f'<button type="button" aria-pressed="{"true" if i == 0 else "false"}" aria-label="{esc(UI["show"])}: {name}">'
                   f'<span class="media{"" if picture else " ph"}">{picture}{play}</span></button>')
    strip = f'<div class="strip">{thumbs}</div>' if len(media) > 1 else ""
    words = " ".join(f'data-{w}="{esc(UI[w])}"' for w in ("previous", "next", "close"))
    return (f'<div class="gallery" {words}>{figures}{strip}</div>'
            '<noscript><style>.gallery figure{display:block}.strip,.zoom{display:none}</style></noscript>')


def chips(tags):
    return '<div class="chips">' + "".join(f"<i>{esc(t)}</i>" for t in tags) + "</div>"


def card(p, root, level=3):
    first = p["media"][0] if p.get("media") else {"type": "placeholder", "caption": p["title"]}
    return (f'<a class="card" href="{root}projects/{esc(p["slug"])}/index.html">{media_html(still(first), root)}'
            f'<div class="body"><div class="meta">{esc(p.get("year", ""))} · {esc(p.get("role", ""))}</div>'
            f'<h{level}>{esc(p["title"])}</h{level}><p>{esc(p["summary"])}</p>{chips(p.get("tags", []))}</div></a>')


def is_training(p):
    return p.get("training") == "True"   # the tick box of the editor (true), turned into a text by clean()


def project_group(title, lead, projects, root):
    """One group of cards on the Projects page. An empty group is not shown."""
    if not projects:
        return ""
    head = (f'<h2 class="group">{esc(title)}</h2>' if title else "") + (f'<p class="sub">{esc(lead)}</p>' if lead else "")
    return (f'<section class="wrap project-group">{head}'
            f'<div class="cards">{"".join(card(p, root, 3 if title else 2) for p in projects)}</div></section>')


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
                prev = f'<div class="prev"><div class="media"><img src="{media_url(m["src"], root)}" alt=""{framed(m)}></div></div>'
            elif m.get("type") == "loop" and m.get("src"):
                prev = f'<div class="prev">{media_html(m, root)}</div>'
        link = f'<a class="open" href="{href}" aria-label="{esc(UI["open_project"])}: {esc(project["title"])}">{esc(UI["open_project"])} →</a>' if project else ""
        parts.append(
            f'<div class="node pos{i} {esc(n["kind"])}"' + (f' data-href="{href}"' if href else "") + '>'
            f'<header>{esc(n["icon"])} {esc(n["title"])}<small>{esc(n["badge"])}</small></header>'
            f'<div class="row"><span>{exec_in}</span><span>{exec_out}</span></div>'
            f'<div class="row"><span>{data_in}</span><span>{data_out}</span></div>'
            f'<div class="desc">{esc(n["text"])}</div>{link}{prev}</div>')
    return '<div class="graph" id="graph">' + "".join(parts) + "</div>"


def share_html(site, media):
    """The picture shown when a link to the page is shared. JPEG first: not every network reads WebP."""
    base = site["url"].rstrip("/") + "/"
    m = still(media[0]) if media else {}
    name = m.get("src") if m.get("type") == "image" else m.get("poster")
    ready = f"{SHARE}{Path(name).stem}.jpg" if name else ""
    if name and not (HERE / ready).exists():
        return f'<meta property="og:image" content="{media_url(name, base)}">'
    width, height = SHARE_SIZE
    return (f'<meta property="og:image" content="{esc(base + (ready or SHARE + "default.jpg"))}">\n'
            f'<meta property="og:image:width" content="{width}">\n<meta property="og:image:height" content="{height}">')


def page(tpl, site, root, title, content, current, body_class="", path="", description="", media=()):
    nav_items = [("home", UI["nav_home"], "index.html"), ("projects", UI["nav_projects"], "projects/index.html"),
                 ("cv", UI["nav_cv"], "cv/index.html"), ("about", UI["nav_about"], "about/index.html")]
    on = ' class="on" aria-current="page"'
    nav = "".join(f'<a{on if key == current else ""} href="{root}{href}">{esc(label)}</a>'
                  for key, label, href in nav_items)
    contact = []
    if site["contact"].get("email"):
        contact.append(f'<a href="mailto:{esc(site["contact"]["email"])}">{esc(site["contact"]["email"])}</a>')
    if site["contact"].get("linkedin"):
        contact.append(f'<a href="{esc(site["contact"]["linkedin"])}" rel="me noopener">LinkedIn</a>')
    if is_on(site, "legal_shown"):
        contact.append(f'<a href="{root}legal/index.html">{esc(site["legal_title"])}</a>')
    head = share_html(site, media)
    if current == "home" and site.get("google_verification"):
        head += f'\n<meta name="google-site-verification" content="{esc(site["google_verification"])}">'
    ADDRESSES.append(site["url"].rstrip("/") + "/" + path)
    values = {"head": head, "lang": site.get("language", "en"), "title": esc(title), "description": esc(description or site["description"]),
              "url": esc(site["url"].rstrip("/") + "/" + path),
              "root": root, "body_class": body_class, "logo": esc(site["logo"]), "nav": nav, "content": content,
              "name": esc(site["name"]), "role": esc(site["role"]), "contact": "".join(contact),
              "menu": esc(UI["menu"]), "skip": esc(UI["skip"])}
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), m.group(0)), tpl)   # one pass: the content is never replaced


def write(path, text):
    """Keep a finished page: publish() writes them all, once every page is ready."""
    PAGES.append((path, text))


def publish():
    """Write the pages, then copy the assets (over the old ones, nothing is deleted) and the editor.
    From assets/media/, only the files that a page shows are copied. Return the others."""
    for path, text in PAGES:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("  wrote", path.relative_to(HERE))
    media = ASSETS / "media"
    shutil.copytree(ASSETS, OUT / "assets", dirs_exist_ok=True,
                    ignore=lambda folder, names: ["media"] if Path(folder) == ASSETS else [])
    unused = []
    for f in sorted(media.rglob("*")) if media.is_dir() else []:
        name = f.relative_to(media).as_posix()
        if f.is_file() and name in USED_MEDIA:
            (OUT / "assets" / "media" / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, OUT / "assets" / "media" / name)
        elif f.is_file() and not f.name.startswith("."):
            unused.append(name)
    if EDITOR.is_dir():
        shutil.copytree(EDITOR, OUT / "admin", dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.map"))   # .map: only to debug the editor
    # The same icon at the address that search engines and old browsers ask for
    icon = (ASSETS / "icon" / "icon-192.png").read_bytes()
    (OUT / "favicon.ico").write_bytes(b"\0\0\1\0\1\0" + bytes([192, 192, 0, 0, 1, 0, 32, 0]) + len(icon).to_bytes(4, "little") + (22).to_bytes(4, "little") + icon)
    return unused


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")   # a title with a rare character must not stop the script
    data = load()
    errors, warnings, placeholders = check(data)
    if errors:
        sys.exit("ERROR in the content (folder content/):\n" + "\n".join("  - " + e for e in errors) + "\nNothing was written.")
    UI.update(data["interface"])
    tpl = TEMPLATE.read_text(encoding="utf-8")
    site, home, legal = data["site"], data["home"], data["legal"]
    projects = [p for p in data["projects"] if is_on(p, "show")]
    site["legal_shown"], site["legal_title"] = str(is_on(legal, "show")), legal["title"]
    by_slug = {p["slug"]: p for p in projects}
    print("Building into", OUT)
    add_thumbnails(projects, warnings)

    # Home
    root = ""
    featured = "".join(card(by_slug[s], root) for s in home["featured"] if s in by_slug)
    services = "".join(f'<div class="service"><h3>{esc(s["title"])}</h3><p>{esc(s["text"])}</p></div>' for s in home["services"])
    first_contact = "mailto:" + site["contact"]["email"] if site["contact"].get("email") else (site["contact"].get("linkedin") or "#")
    # The editor removes the spaces around a text, so they are put back here
    h1 = " ".join(t for t in (esc(home["title_before"].strip()), f'<span class="grad">{esc(home["title_highlight"].strip())}</span>',
                              esc(home["title_after"].strip())) if t)
    content = (
        f'<div class="hero"><div><div class="tag"><b></b>{esc(home["tag"])}</div>'
        f'<h1>{h1}</h1>'
        f'<p class="lead">{esc(home["lead"])}</p><div class="ctas">'
        f'<a class="cta main" href="{esc(first_contact)}"><span class="pin-x"></span>{esc(home["cta_main"])}</a>'
        f'<a class="cta alt" href="#work">{esc(home["cta_alt"])}</a></div></div>'
        f'{graph_html(data["graphs"].get(home.get("graph")), projects, root)}</div>'
        f'<section class="wrap"><h2>{esc(home["services_title"])}</h2><p class="sub"></p><div class="services">{services}</div></section>'
        f'<section class="wrap" id="work"><h2>{esc(home["featured_title"])}</h2><p class="sub"></p>'
        f'<div class="cards two">{featured}</div><p class="sub"><a class="cta alt" href="projects/index.html">{esc(UI["all_projects"])}</a></p></section>')
    write(OUT / "index.html", page(tpl, site, root, f'{site["name"]} · {site["role"]}', content, "home", "home"))

    # Projects list
    root = "../"
    pp = data["projects_page"]
    content = (f'<div class="wrap page-head"><h1>{esc(pp["title"])}</h1><p class="lead">{esc(pp["lead"])}</p></div>'
               + project_group(pp.get("main_title"), "", [p for p in projects if not is_training(p)], root)
               + project_group(pp.get("training_title"), pp.get("training_lead"), [p for p in projects if is_training(p)], root))
    write(OUT / "projects" / "index.html", page(tpl, site, root, f'{pp["title"]} · {site["name"]}', content, "projects",
                                               path="projects/", description=pp["lead"]))

    # One page per project
    root = "../../"
    for p in projects:
        body = "".join(f"<p>{esc(t)}</p>" for t in p.get("body", []))
        content = (f'<div class="wrap page-head"><a class="back" href="{root}projects/index.html">← {esc(UI["all_projects"])}</a>'
                   f'<h1>{esc(p["title"])}</h1><p class="lead">{esc(p["summary"])}</p></div>'
                   f'<section class="wrap" style="padding-top:0"><div class="project-grid"><div>{viewer(p.get("media", []), root, p["title"])}'
                   f'<div class="prose" style="margin-top:34px">{body}</div></div>'
                   f'<aside class="facts"><dl><dt>{esc(UI["year"])}</dt><dd>{esc(p.get("year", ""))}</dd><dt>{esc(UI["role"])}</dt><dd>{esc(p.get("role", ""))}</dd>'
                   + (f'<dt>{esc(UI["context"])}</dt><dd>{esc(UI["training_project"])}</dd>' if is_training(p) else "")
                   + (f'<dt>{esc(UI["process"])}</dt><dd>{esc(p["process"])}</dd>' if p.get("process") else "") + '</dl>'
                   f'{chips(p.get("tags", []))}</aside></div></section>')
        write(OUT / "projects" / p["slug"] / "index.html", page(tpl, site, root, f'{p["title"]} · {site["name"]}', content, "projects",
                                                              path=f'projects/{p["slug"]}/', description=p["summary"], media=p.get("media", [])))

    # CV
    root = "../"
    cv = data["cv"]

    def cv_text(item):   # title (a linked project gives its own, which opens its page), place, text, then the list; each one is optional
        p = by_slug.get(item.get("project"))
        title = f'<a href="{root}projects/{esc(p["slug"])}/index.html">{esc(item.get("title") or p["title"])}</a>' if p else esc(item.get("title", ""))
        points = "".join(f"<li>{esc(t)}</li>" for t in item.get("points", []))
        return ((f"<h3>{title}</h3>" if title else "") + (f'<p class="place">{esc(item["place"])}</p>' if item.get("place") else "")
                + (f'<p>{esc(item["what"])}</p>' if item.get("what") else "") + (f"<ul>{points}</ul>" if points else ""))

    secs = "".join(f'<div class="cv-section"><h2>{esc(s["title"])}</h2>' +
                   "".join(f'<div class="cv-row"><span>{esc(i["when"])}</span><div>{cv_text(i)}</div></div>' for i in s["items"]) +
                   "</div>" for s in cv["sections"])
    options, made, link = data["cv_pdf"], None, ""
    if options.get("file"):
        link = media_url(options["file"], root)
    elif os.environ.get("CV_PDF") != "off":   # "off" only makes the tests faster
        made, pages = cv_pdf.make(site, cv, options, by_slug, ASSETS / "fonts")
        if made:
            link = f"{root}assets/media/{pdf_name(site)}"
            if pages > 1:
                warnings.append(f"cv_pdf: the CV is too long for one page, so the PDF has {pages} pages.")
        else:
            warnings.append("cv_pdf: the PDF could not be made (is Chrome or Edge installed?), so its button is not shown.")
    pdf = f'<p><a class="cta main" href="{link}" download>{esc(UI["download_pdf"])}</a></p>' if link else ""
    content = (f'<div class="wrap page-head"><h1>{esc(cv["title"])}</h1><p class="lead">{esc(cv["lead"])}{"<br>" + esc(cv["location"]) if cv.get("location") else ""}</p>{pdf}</div>'
               f'<section class="wrap" style="padding-top:0">{secs}</section>')
    write(OUT / "cv" / "index.html", page(tpl, site, root, f'{cv["title"]} · {site["name"]}', content, "cv",
                                         path="cv/", description=cv.get("description", "")))

    # About
    ab = data["about"]
    content = (f'<div class="wrap page-head"><h1>{esc(ab["title"])}</h1></div>'
               f'<section class="wrap about-grid" style="padding-top:0"><div class="prose">{"".join(f"<p>{esc(t)}</p>" for t in ab["body"])}</div>'
               f'{graph_html(data["graphs"].get(ab.get("graph")), projects, root)}</section>')
    write(OUT / "about" / "index.html", page(tpl, site, root, f'{ab["title"]} · {site["name"]}', content, "about",
                                            path="about/", description=ab.get("description", "")))

    # Legal notice (hidden until its switch is on in the editor)
    if is_on(legal, "show"):
        parts = "".join(f'<h2>{esc(s["title"])}</h2>' + "".join(f"<p>{esc(t)}</p>" for t in s["body"]) for s in legal["sections"])
        content = (f'<div class="wrap page-head"><h1>{esc(legal["title"])}</h1></div>'
                   f'<section class="wrap" style="padding-top:0"><div class="prose legal">{parts}</div></section>')
        write(OUT / "legal" / "index.html", page(tpl, site, root, f'{legal["title"]} · {site["name"]}', content, "",
                                                path="legal/", description=legal.get("description", "")))
    elif (OUT / "legal" / "index.html").exists():
        warnings.append("docs/legal: this page is now hidden. The old copy stays in docs/ on this computer only, until you delete it.")

    # For search engines: the list of the pages, and where to find it
    base = site["url"].rstrip("/") + "/"
    write(OUT / "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"<url><loc>{esc(a)}</loc></url>\n" for a in ADDRESSES) + "</urlset>\n")
    write(OUT / "robots.txt", f"User-agent: *\nDisallow:\n\nSitemap: {base}sitemap.xml\n")

    # Page shown by GitHub Pages for an address that does not exist, at any depth: its links start from the site's own address
    root = urllib.parse.urlsplit(site["url"]).path.rstrip("/") + "/"
    content = (f'<div class="wrap page-head"><h1>{esc(UI["not_found_title"])}</h1><p class="lead">{esc(UI["not_found_text"])}</p>'
               f'<div class="ctas"><a class="cta main" href="{root}projects/index.html">{esc(UI["all_projects"])}</a>'
               f'<a class="cta alt" href="{root}index.html">{esc(UI["home"])}</a></div></div>')
    lost = page(tpl, site, root, f'{UI["not_found_title"]} · {site["name"]}', content, "")
    write(OUT / "404.html", re.sub(r'<link rel="canonical"[^>]*>', '<meta name="robots" content="noindex">', lost))

    write(OUT / ".nojekyll", "")   # tells GitHub Pages not to run Jekyll
    unused = publish()
    if made:
        (OUT / "assets" / "media").mkdir(parents=True, exist_ok=True)
        (OUT / "assets" / "media" / pdf_name(site)).write_bytes(made)
        print(f"  wrote the CV as a PDF, pages: {pages}")
    print("Done.")
    if placeholders:
        print(f"\nStill a placeholder ({len(placeholders)}):\n" + "\n".join("  - " + p for p in placeholders))
    if unused:
        print(f"\nIn assets/media/ but on no page, so not published ({len(unused)}):\n" + "\n".join("  - " + n for n in unused))
    if warnings:
        if os.environ.get("GITHUB_ACTIONS"):
            print("".join(f"::warning::{w}\n" for w in warnings if w.startswith("cv_pdf")))
        print(f"\nWARNING, to check before publishing ({len(warnings)}):\n" + "\n".join("  - " + w for w in warnings))


if __name__ == "__main__":
    main()
