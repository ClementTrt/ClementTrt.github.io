# ClementTrt.github.io

Personal portfolio site, published with GitHub Pages at https://clementtrt.github.io.

It is a static site: plain HTML, CSS and JavaScript, built by a small Python script. Nothing to install apart from Python 3.8 or later and Git.

## Contents

1. On another computer
2. Change the site
3. Check it on your computer
4. Publish a change
5. Folders
6. How the site was first put online
7. The online editor

## 1. On another computer

Do this once on each new computer, in PowerShell.

1. Go to the folder where you keep your sites, then get this one:

```
git clone https://ClementTrt@github.com/ClementTrt/ClementTrt.github.io.git
cd ClementTrt.github.io
```

`ClementTrt@` tells Git which GitHub account to use. Without it, sending is refused (error 403) if the computer already knows another account.

2. **Before your first commit**, make Git sign with the same public name and private address as before. These two lines copy them from the last commit:

```
git config user.name "$(git log -1 --format=%an)"
git config user.email "$(git log -1 --format=%ae)"
```

3. Check the result. The address must end in `@users.noreply.github.com`:

```
git config user.name
git config user.email
```

Without this step, Git may use your real address or your Windows name, and the public history keeps them.

After that, each time you start working, get the latest version first:

```
git pull
```

## 2. Change the site

The simplest way is the online editor, at https://clementtrt.github.io/admin/ (see part 7): no file to open, and saving publishes the change. What follows is for changes made directly in the files.

All the text, projects and links are in the `content/` folder, one file per part of the site:

- `home.json`: the home page.
- `projects.json`: the projects list and every project page.
- `cv.json` and `about.json`: these two pages.
- `graphs.json`: the node graphs of the home and About pages.
- `site.json`: name, job, contact, address of the site.
- `interface.json`: the words of the menu and the buttons.

1. Open the file you need in a text editor.
2. Change the text you want. Keep the quotes and commas as they are.
3. Put images and short video loops in `assets/media/` (create the folder if it is not there).
4. Refer to them in a project's `media` list, in `projects.json`:
   - an image: `{"type": "image", "src": "my-image.jpg", "caption": "What it shows"}`
   - a short loop (MP4, a few MB): `{"type": "loop", "src": "my-loop.mp4", "caption": "What it shows"}`
   - a YouTube video: `{"type": "youtube", "src": "LINK", "caption": "What it shows"}`, where `LINK` is the link of the video. If it is the first media of a project, add `"poster": "my-image.jpg"`: the project card shows that image, and the video plays on the project page
5. Search engines and shared links use a short description of each page: `site.description` for the home page, `lead` for the projects list, `summary` for a project, `description` for the CV and About pages. If the address of the site changes, update `site.url`.
6. Rebuild the pages:

```
python build.py
```

The script checks these files first. An **ERROR** stops it and nothing is written. A **WARNING** (missing image, unknown project, file too heavy, old page still published) does not stop it: read the list at the end before you publish.

The graphs on the home and About pages: `home.graph` and `about.graph` choose which one to show, `projects` or `path` (leave empty for none). Both are written in `graphs.json`. The logo is `assets/logo.svg`, and the browser tab icon is `assets/favicon.svg`.

The main colours, the fonts and the page width are set at the top of `assets/css/site.css`; the colours of the graph nodes are further down, in the `.node` lines. The animations are set at the top of `assets/js/site.js`.

> [!IMPORTANT]
> The repository is public. Anything you put in it, including its history, can be read by anyone. Never add a phone number, a home address or private documents.

## 3. Check it on your computer

1. Run `python build.py`.
2. Start a small local server:

```
python -m http.server 8765 --bind 127.0.0.1 --directory docs
```

3. Open http://127.0.0.1:8765 in your browser.
4. Stop the server with Ctrl+C.

## 4. Publish a change

GitHub builds the pages itself and publishes them after each change on the `main` branch (`.github/workflows/publish.yml`). You do not have to run `build.py` first, but it shows mistakes earlier.

```
git pull
git add -A
git commit -m "Describe the change"
git push
```

The site updates a minute or two after the push. The **Actions** tab of the repository on GitHub shows how it went: if the build stops on an error, nothing is published and the site stays as it was.

## 5. Folders

- `content/`: all the content, one file per part of the site.
- `templates/base.html`: the page layout shared by every page.
- `assets/`: CSS, JavaScript, fonts and media. Copied into `docs/` by the build.
- `build.py`: builds the pages into `docs/`. It overwrites its own pages and never deletes anything: an old page may stay in your own `docs/`, but it is not published.
- `docs/`: the finished site, made on your computer by `python build.py` to check it. It is not in the repository: GitHub makes its own.
- `admin/`: the online editor. `config.yml` lists its fields; `cms/` is the editor itself, kept as published.
- `.github/workflows/publish.yml`: tells GitHub how to build and publish the site.

Fonts: the site uses Space Grotesk and JetBrains Mono, served from `assets/fonts/` (`SpaceGrotesk.woff2`, `JetBrainsMono.woff2`). Their licences (OFL) are next to them and must stay there. If a font file is missing, the system fonts are used.

## 6. How the site was first put online

Already done for this site. Useful as a model for another one.

1. On GitHub, open **Settings > Emails**, tick **Keep my email addresses private**, and copy the address that ends in `@users.noreply.github.com`.
2. In this folder, make Git use it for this repository, with the name you want to show, so your real address never appears in the public history:

```
git config user.name "PUBLIC_NAME"
git config user.email "PASTE_THE_NOREPLY_ADDRESS"
```

3. On GitHub, create an empty public repository named exactly `ClementTrt.github.io` (no README, no licence).
4. Make the first commit and send it:

```
git add -A
git commit -m "First version of the site"
git remote add origin https://ClementTrt@github.com/ClementTrt/ClementTrt.github.io.git
git push -u origin main
```

5. On GitHub, in the repository, open **Settings > Pages**. Under **Build and deployment**, choose **GitHub Actions** as the source. If you change it after the first push, start the publication again from the **Actions** tab (**Publish the site**, then **Run workflow**).
6. After a minute or two, the site is at https://clementtrt.github.io.

## 7. The online editor

The editor is [Sveltia CMS](https://github.com/sveltia/sveltia-cms) 5.15.1 (MIT licence, in `admin/cms/LICENSE.txt`). It changes the files in `content/` and `assets/media/` through your GitHub account.

- **Saving publishes**: each save is a commit on `main`, and the site updates a minute or two later.
- **After a change online**, run `git pull` on your computer before you change anything there.
- **To undo a change**: on GitHub, open **Commits**, choose the change, and use the **git revert** command on your computer, or change the text back in the editor.
- **The access token** is a key to the repository. Never write it in a file or send it to anyone. Use a fine-grained token limited to this repository, with **Contents: Read and write** and an end date. The browser keeps it: sign out of the editor on a computer that is not yours.
- **Add a field**: add it to `build.py`, to the file in `content/`, and to `admin/config.yml` with the same name.

To update the editor: check its [security advisories](https://github.com/sveltia/sveltia-cms/security/advisories), download the `@sveltia/cms` package of the chosen version from npm, then replace `sveltia-cms.js`, `sveltia-cms-sw.js` and `chunks/` in `admin/cms/` with those of its `dist/` folder. Try it on your computer before you send it.
