# SlideThreads

<img src="logo/SlideThreads_wide.png" alt="SlideThreads wordmark" width="480">

A local-first slide studio for people and coding agents. The deck folder is the document: no account, conversion step, or proprietary project database.

## Try it

[Project website](https://keuperj.github.io/SlideThread/) · [Play the 14-slide demo in your browser](https://keuperj.github.io/SlideThread/demo.html) · [Editable demo deck](examples/slidethreads-demo/README.md)

Navigate the browser demo with the arrow keys or the Previous and Next buttons. It shows captured Python output; use the local studio to edit slides or rerun a cell.

Start with [**SlideThreads Demo**](examples/slidethreads-demo/README.md), a 14-slide tour built around a reading-group poll. You can edit the chart, run the vote calculation, and present the results.

On Linux or macOS, install Python 3.10+, `uv` (Python cells), and `pandoc` (Markdown and LaTeX). From the repository root:

```sh
python3 -m slidethreads serve examples/slidethreads-demo
```

Open the local address printed in the terminal, then try these two slides:

1. **Slide 5 — Which book should we read next?** Select the teal Fiction bar and change **Appearance → Corner radius**. The chart is made of editable objects, not a screenshot.
2. **Slide 10 — Change a vote count live.** Click **Present**, then **▶** in the Python box. Change `fiction` from `8` to `10` and press **Shift+Enter**: its share rises from **50%** to **56%**. No earlier cell needs to run. Press **Escape** to return to the editor.

![SlideThreads Demo open in the editor: slide thumbnails on the left, the reading-group poll in the center, and object controls on the right.](examples/slidethreads-demo/assets/studio.png)

### Open a deck from GitHub at startup

```sh
python3 -m slidethreads serve --github OWNER/REPO
# Or specify a local destination and port:
python3 -m slidethreads serve ./my-talk --github https://github.com/OWNER/REPO --port 9000
```

Open the localhost address printed by the server. The first command uses `./REPO` by default. The repository’s default branch must contain `deck.json` at its root. Fetching files does not execute Python. Review the downloaded code and dependencies before selecting **Trust and initialize** in the editor. Public decks require Git; for a private deck, sign in with `gh auth login --hostname github.com --web` first. SlideThreads does not request or save a password.

Run the same command again to fetch updates. It refuses to overwrite a different deck or locally modified deck files. To keep editing without fetching, use `python3 -m slidethreads serve ./my-talk` with your local folder instead. The editor’s **Sync to GitHub** action can publish saved edits back to the linked repository.

## Edit on the slide

**Object palette.** Click an icon in the right panel’s **Add object** box to insert that object. Hover for its name. **New Python cell** creates an independent source file on save; **Add Python from file** (the folder icon) lists existing `.py` files in this deck’s `code/` directory, including subfolders. Choose a file and click the checkmark to link it without executing it. Cells linked to the same file share source edits. Template mode shows only template-compatible objects.

**Storyboard.** Select a numbered thumbnail to navigate. Hover over the left-panel icons for their labels: insert a blank slide before or after the selection, clone it, move it up or down, delete it, or edit the shared template. Clones get independent objects and Python source files (including unsaved code edits); media still reference the same assets. Use **Save** to persist the new order and cloned code. Thumbnails show a lightweight layout preview; they do not play video or execute Python.

For automatic footers, open **Edit template → Objects**, choose **Slide counter** or **Current date**, then click **Add**. The counter shows the current slide and total (for example, `2 / 5`). The date uses the viewer’s local date and locale and updates at midnight. Move, resize, or change the text size and color in the template editor. Both remain live when the template is exported or imported. In `template.elements`, use `type: "slideCounter"` or `type: "currentDate"` with the usual geometry; no `content` field is needed.

**Edit template** opens the shared layer behind every slide. Set a background color, select an image from the deck’s `assets/` folder, and choose **Fill (crop)** or **Fit (no crop)**. Select **None** to remove the image. To use your own image, copy it into `assets/` and reopen the template picker. Add and position static objects here just as on a slide—for example a logo, footer, or rule. Click **Back to slide** to resume normal editing and **Save** to persist changes. New slides inherit the template without copying its objects.

**Resolution and presets.** The default is Blank at Full HD (1920 × 1080, 16:9). Choose HD, 3:4 portrait, 4:3 landscape, or enter custom pixel dimensions (160–8192 per side). The preview cards apply Blank, Editorial, Blueprint, or Botanical at the selected resolution. Applying a card replaces the shared background and template objects, not individual slide content. Changing aspect ratio changes the available vertical space; existing objects are not automatically rearranged.

**Reuse a template.** Click **Export…** to download the current template (even before saving the deck) as a `.sttemplate.json` file. Your browser controls the download location. In another deck, choose **Edit template → Import…**, select that file, then **Save**. The file includes resolution, background, static objects, and the images referenced by the background and image objects. It contains no slides or Python workspace. Import copies embedded images into `assets/templates/` without overwriting existing assets; the package limit is 32 MiB. Links inside Markdown are not bundled.

For agents, the optional top-level `template` object accepts `resolution` (`{"width":1920,"height":1080}` by default), `backgroundColor` (`#rrggbb`), `backgroundImage` (an `assets/` path), `backgroundFit` (`cover` or `contain`), and `elements` (the usual layout objects, excluding Python and video). Template and slide IDs share one namespace. Decks without a template retain a plain white canvas.

The five-slide **Field notes** demo includes text and Markdown, LaTeX, a Python-generated interactive chart, a rectangle/ellipse/arrow diagram, a still image and playable video, and an editable live Python calculation. Its dotted background and footer belong to the shared template. All media are bundled locally.

- Double-click text, Markdown, or LaTeX to edit its source. Press **Shift+Enter** to render it in place; plain Enter still inserts a newline. The same shortcut applies a shape or arrow’s fill and an image or video’s `assets/` path. Clicking away still previews your edits.
- Select any object and drag its move or resize handle to adjust its layout. The inspector remains available for precise coordinates.
- In slide or template edit mode, **middle-click** the canvas and choose an object to place its top-left corner at that point. **Escape** or a click outside dismisses the popup. Press **Delete** to remove the selected object; while typing in a text, code, or property field, Delete edits the field instead. Removing a Python cell or media object does not delete its source file.
- Type directly in a Python box. **Shift+Enter** and **▶** both run the visible code in the shared workspace. Running does not write files. **Save** persists layout and code drafts; it checks edited Python files for external changes first.
- Select a Python box and choose **During presentation** in the inspector. **Output only** (the default) hides the source and shows the latest session output; run it in the editor before presenting. **Show code + Play** lets you edit code on the slide and starts each presentation with no output. Press **Shift+Enter** inside the code box or click **▶** to run the current draft. While typing, arrow keys move the cursor, Space inserts a space, and Enter inserts a newline. Your edits survive slide changes and remain in the editor after you exit; choose **Save** to write them to disk. **Code only (no execution)** displays highlighted, read-only source during presentation and in exports, with no output or Run control. You can edit and save its source in the editor, but neither Play nor Shift+Enter executes this box. Python source is syntax-highlighted locally as you type. None of the three modes executes a cell on slide entry. The optional JSON `presentation` field is `"output"`, `"live"`, or `"code"`.

```sh
python3 -m slidethreads init my-talk
python3 -m slidethreads check my-talk
python3 -m slidethreads serve my-talk
```

## Authoring with an agent

External agents: start with [AGENTS.md](AGENTS.md) for collaboration and handoff rules. Use [SKILL.md](SKILL.md) for a complete example deck, an object reference, and recipes for editing, cloning, validating, and sharing slides.

1. Save pending browser edits. Ask your filesystem-capable agent to edit `deck.json`, place media in `assets/`, and write cells in `code/`. For example: “Add a summary slide to field-notes that computes the mean from `samples`.”
2. Keep `version: 1`, a string `title`, and an ordered `slides` array. Every slide has a unique `id`, `title`, and ordered `elements`. Every element has a unique `id`, `type`, and numeric `x`, `y`, `w`, `h` in logical layout units. The canvas is always 960 logical units wide; height is `960 × pixelHeight / pixelWidth` (540 at 16:9), so existing decks keep their proportions. Later elements paint on top. See the example deck for working layouts.
3. Use `content` for text, Markdown, or delimiter-free LaTeX math. Use `src` for images, videos, and Python. Shapes are `rectangle`, `ellipse`, and `arrow`; `color` sets shape fill or text color, and `size` sets text size. Media must be in a browser-supported format.
4. Run `python3 -m slidethreads check my-talk` to validate the layout, review the file diff, then click **Reload files**. Saves compare the loaded layout revision with the file on disk. A stale save is rejected, not merged. The UI offers explicit saves, not autosave.

## Embed a web page

Choose **Add web content** (globe), paste an HTTP(S) URL, and select **Apply URL**. Move or resize the box like other slide objects; double-click it or use **Edit web URL** to change the address. In presentation mode the page is interactive. An **Open** link is available if the site blocks embedding or requires features unavailable in the sandbox. Prefer a provider’s embed URL. The browser contacts the site directly; nothing is downloaded into the deck. HTML exports require a connection to show the page, while PDFs include its link.

## Style an object

Select an object in slide or template edit mode and use **Duplicate object** in the inspector, or press **D**. The copy is selected, offset slightly, and placed one layer above the original. Media and Python objects keep their source-file links. **B** moves the selection back one layer, **F** moves it forward one layer, and **Delete** removes it. These shortcuts do not intercept typing in text, code, or property fields.

For text, slide counters, and date fields, use **Font family** to choose System default, Liberation Sans, Liberation Serif, or Liberation Mono. With the object selected, **+** and **−** (the minus key) change its font size by one logical unit. The Liberation fonts are bundled locally and selected families are embedded in exports; no font service or installation is required.

For rounded rectangles, select the rectangle and set **Appearance → Corner radius**. Set it to **0** for square corners or increase it for softer corners. The curve stops at the largest radius that fits the rectangle.

Use **Stacking order** in the inspector to send an object to the back, bring it to the front, or move it one layer at a time. Use **Selected object** to reach objects hidden behind others. Ordering applies within the current slide or shared template; template objects always sit behind slide objects.

Select a line and drag either round endpoint to aim it without moving the other end. Choosing a **Direction** preset resets the custom endpoints. Add a **left brace** or **right brace** to group content visually; resize it and set **Rotation (degrees)** in the inspector. **Add emoji** opens an offline icon picker, and **Change emoji** swaps the symbol without changing its size or layer. Emoji appearance depends on the viewer’s system fonts.

To style an object, select it on the canvas or in **Selected object**, then open its **Appearance** controls in the inspector. Use **Add line** for a horizontal, vertical, or diagonal stroke with optional arrowheads on either end. Lines and shape borders support solid, dashed, and dotted strokes. A border width of zero removes the outline. Color swatches change fill, stroke, text, or media/cell backdrop as labeled. All objects support transparency and an optional drop shadow with adjustable color, offset, and blur. A fully transparent object remains selectable through the object list.

## Export a presentation

### Presenter tools (local presentation mode)

![Presenter toolbar with Pointer, Laser, Pen, ink color and width, slide navigation, and Exit.](examples/slidethreads-demo/assets/presenter.png)

Move the mouse to the bottom edge of the presentation to reveal **Pointer / Laser / Pen** and the navigation buttons. The toolbar hides when you move back onto the slide. Keyboard users can Tab to the controls; slide navigation shortcuts also work while the toolbar is hidden. **Pointer** lets you interact with videos and live cells. **Laser** shows a red dot without leaving marks. **Pen** draws with a mouse, stylus, or touch; choose its color and line width beside the tool. Return to Pointer to interact with content again.

Completed strokes are saved automatically in `annotations.json` alongside `deck.json`, keyed by slide ID. Ink follows the slide when reordered and reappears the next time you present. It is not shown in the editor or included in PDF, standalone websites, or GitHub sync. **Clear all ink** immediately removes annotations from every slide and deletes the sidecar, without changing the slide layout. If a save fails, use **Retry ink** before closing.

In the edit banner choose **Export slides** (download icon). Exports use the current layout, including unsaved edits; they neither save the deck nor execute Python. Run cells whose results you want to share before exporting. Review live-cell source and captured output before distributing either format.

![Export slides dialog offering Static PDF and Standalone website.](examples/slidethreads-demo/assets/export.png)

- **Static PDF…** opens a print view. Choose **Save as PDF**, use the slide’s page size, and disable browser headers/footers if enabled. Each slide becomes one page in deck order. Videos use a still frame; HTML figures print their rendered appearance.
- **Standalone website** downloads one `.html` file. Open it locally or upload it to a static host. Arrow keys, Space, and Previous/Next navigate; deck images, background images, and videos are embedded. Self-contained HTML figures remain interactive in sandboxed frames. Python results are snapshots: live-cell source is read-only, and neither a Python runtime nor `code/init.py` is shipped. External services or libraries required by custom figure HTML are not bundled; use self-contained figures for offline viewing.

## Execution and trust

Every deck has a hidden startup script, `code/init.py`; older decks get a starter file when served. Put shared imports, functions, and data preparation there, not in slide objects. On opening or reloading the editor, starting a presentation, or returning to edit mode, SlideThreads runs the saved script in the same Python namespace as all slide cells. A splash screen with an indeterminate progress bar waits for completion. Navigation between slides never reruns it. Use the edit banner’s **Rerun code/init.py** icon after editing the file on disk. A failure shows a traceback and lets you retry or return to editing without Python.

Initialization reruns in place, not in a fresh namespace: make setup repeatable, and restart the server for a clean Python process. Normal setup output is not shown on slides. The first initialization syncs the deck’s uv environment; local decks run automatically when opened in the browser. Serve only trusted decks. `check` and GitHub download alone do not execute setup.

### Publish a saved deck to GitHub

The edit banner has icon buttons for **Reload files**, **Save**, **Export slides**, **Rerun code/init.py**, **Sync to GitHub** (cloud/upload), and **Present**. Hover or use a screen reader for labels. GitHub publishing is optional. On the machine running SlideThreads, install Git and GitHub CLI and sign in outside the editor:

```sh
gh auth login --hostname github.com --web
```

Save your edits, open **Sync to GitHub**, review the destination and file list, and confirm. If no repository is linked, select an existing one, enter `owner/name`, or choose **Create a private repository**. A GitHub `origin` in the deck’s **own** Git repository is recognized; a parent project’s remote is never used. SlideThreads does not ask for or store your GitHub password or token. It delegates authentication to the local GitHub CLI.

Sync publishes **one way**, to the root of the repository’s default branch. Included: `deck.json`, `pyproject.toml`, `uv.lock` when present, `.py` files under `code/`, and nonhidden assets. Hidden files/directories, symlinks, Python caches, `.venv`, and unrelated project files are excluded. Review your assets and source for sensitive content before publishing. Previously published deck files removed locally are removed remotely on sync. Unrelated repository files are preserved. Differing existing files on first attachment or conflicting remote edits stop the sync; no automatic pull, merge, or force push occurs. Protected branches may reject publishing. The deck-local `.slidethreads-github.json` remembers only the target and file hashes; it is not published. Remove that file to forget a manual association.

On first run the server calls `uv sync` in the deck, then starts its `.venv` Python interpreter. Add dependencies with `uv add` from the deck directory. Cells run on demand in invocation order, in one persistent namespace; their current directory is the deck folder. Standard output, exceptions, and the final expression are displayed. Return a Plotly figure or an object implementing `_repr_html_()` for interactive HTML. Output is session-only. Restart the server to reset Python or pick up changed dependencies.

**Open only trusted decks.** Python and dependency installation run with your OS permissions, not in a sandbox. HTML output runs in a sandboxed iframe; this does not isolate Python. Serve locally, not through a public proxy. This prototype does not include hosted model chat, PowerPoint import/export, or multi-user merging. External agents participate through the folder format.

## Project website maintenance

The static website lives in `docs/`. Preview it from the repository root with `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs`. No build is required. After changing the demo or studio UI, run `python3 scripts/capture_demo.py` with the studio prerequisites and Playwright Chromium installed (or set `CHROMIUM` to its executable). It opens a temporary copy of the bundled demo, captures the UI, runs the vote cell and uses the studio’s HTML export. Include the refreshed screenshots, `docs/demo.html`, and demo ZIP in your commit.

To publish, choose **Settings → Pages → Deploy from a branch → main → /docs**, then save.
