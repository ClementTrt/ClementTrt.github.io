# ClementTrt.github.io

Personal portfolio site, published with GitHub Pages at https://clementtrt.github.io.

It is a static site: plain HTML, CSS and JavaScript, built by a small Python script. Nothing to install apart from Python 3.8 or later and Git.

## Contents

1. Change the site
2. Check it on your computer
3. Publish
4. Folders

## 1. Change the site

All the text, projects and links are in `content/site.json`.

1. Open `content/site.json` in a text editor.
2. Change the text you want. Keep the quotes and commas as they are.
3. Put images and short video loops in `assets/media/` (create the folder if it is not there).
4. Refer to them in a project's `media` list:
   - an image: `{"type": "image", "src": "my-image.jpg", "caption": "What it shows"}`
   - a short loop (MP4, a few MB): `{"type": "loop", "src": "my-loop.mp4", "caption": "What it shows"}`
   - a YouTube video: `{"type": "youtube", "src": "VIDEO_ID", "caption": "What it shows"}`, where `VIDEO_ID` is the part after `v=` in the YouTube link
5. Search engines and shared links use a short description of each page: `site.description` for the home page, `lead` for the projects list, `summary` for a project, `description` for the CV and About pages. If the address of the site changes, update `site.url`.
6. Rebuild the pages:

```
python build.py
```

The script checks `site.json` first. An **ERROR** stops it and nothing is written. A **WARNING** (missing image, unknown project, file too heavy, old page still published) does not stop it: read the list at the end before you publish.

The graphs on the home and About pages: `home.graph` and `about.graph` choose which one to show, `projects` or `path` (leave empty for none). Both are written in `graphs`, in the same file. The logo is `assets/logo.svg`, and the browser tab icon is `assets/favicon.svg`.

The look of the site (colours, fonts, sizes) is set at the top of `assets/css/site.css`. The animations are set at the top of `assets/js/site.js`.

> [!IMPORTANT]
> The repository is public. Anything you put in it, including its history, can be read by anyone. Never add a phone number, a home address or private documents.

## 2. Check it on your computer

1. Run `python build.py`.
2. Start a small local server from the `docs` folder:

```
cd docs
python -m http.server 8765 --bind 127.0.0.1
```

3. Open http://127.0.0.1:8765 in your browser.
4. Stop the server with Ctrl+C.

## 3. Publish

GitHub Pages publishes the `docs` folder of the `main` branch.

### First time only

1. On GitHub, open **Settings > Emails**, tick **Keep my email addresses private**, and copy the address that ends in `@users.noreply.github.com`.
2. In this folder, make Git use it for this repository, so your real address never appears in the public history:

```
git config user.email "PASTE_THE_NOREPLY_ADDRESS"
```

3. On GitHub, create an empty public repository named exactly `ClementTrt.github.io` (no README, no licence).
4. Make the first commit and send it:

```
git add -A
git commit -m "First version of the site"
git remote add origin https://github.com/ClementTrt/ClementTrt.github.io.git
git push -u origin main
```

5. On GitHub, in the repository, open **Settings > Pages**. Under **Build and deployment**, choose **Deploy from a branch**, then the branch `main` and the folder `/docs`, and save.
6. After a minute or two, the site is at https://clementtrt.github.io.

### Every change after that

```
python build.py
git add -A
git commit -m "Describe the change"
git push
```

The site updates a minute or two after the push.

On another computer, get the site with `git clone https://github.com/ClementTrt/ClementTrt.github.io.git`, then run the `git config user.email` line of step 2 there too. Before working, run `git pull` to get the latest version.

## 4. Folders

- `content/site.json`: all the content.
- `templates/base.html`: the page layout shared by every page.
- `assets/`: CSS, JavaScript, fonts and media. Copied into `docs/` by the build.
- `build.py`: builds the pages into `docs/`. It overwrites its own pages and never deletes anything: remove an old page or media file from `docs/` yourself.
- `docs/`: the finished site, published by GitHub Pages. Do not edit it by hand: run `python build.py` instead.

Fonts: the site uses Space Grotesk and JetBrains Mono, served from `assets/fonts/` (`SpaceGrotesk.woff2`, `JetBrainsMono.woff2`). Until those files are there (create the `assets/fonts/` folder), the system fonts are used.
