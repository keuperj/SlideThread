---
name: slidethreads-deck-authoring
description: Create, revise, validate, and manage folder-backed SlideThreads presentations, including templates, media, Python cells, and GitHub-backed decks.
---

# Author a SlideThreads deck

Use this skill when the deliverable is a presentation, not a change to the editor. Follow [AGENTS.md](AGENTS.md) when sharing files with a human editor. Commands below run from the SlideThreads repository root; the deck itself can live elsewhere.

## Create or open

Set `DECK` to a new or empty directory for `init`; skip initialization for an existing deck.

```sh
DECK="$PWD/my-talk"
python3 -m slidethreads init "$DECK"
python3 -m slidethreads check "$DECK"
python3 -m slidethreads serve "$DECK"
```

`init` creates `deck.json`, `assets/`, `code/`, and a deck-local `pyproject.toml`. `serve` prints a loopback address and stays running until stopped. Use Python 3.10+; Markdown and LaTeX rendering need `pandoc`, and executable cells need `uv`.

## A complete first slide

`code/init.py` runs in the shared Python namespace at editor and presentation startup, not on slide navigation. Put repeatable imports and helper definitions there; edit it on disk and use **Rerun code/init.py** to apply changes. Do not reference the startup file as a slide cell. Review the setup and dependencies before opening an unfamiliar deck; `check` remains non-executing.

For a **new deck only**, the following can replace the starter `deck.json`. It has no external files or runtime dependencies. For an existing presentation, insert or modify only the requested objects instead.

```json
{
  "version": 1,
  "title": "Pilot results",
  "template": {
    "backgroundColor": "#faf9f5",
    "elements": [
      {"id":"page","type":"slideCounter","x":850,"y":492,"w":80,"h":32,"size":18}
    ]
  },
  "slides": [
    {"id":"result","title":"Completion time","elements":[
      {"id":"finding","type":"text","x":56,"y":56,"w":848,"h":122,"size":46,"content":"The pilot cut completion time by 25%"},
      {"id":"evidence","type":"markdown","x":56,"y":210,"w":848,"h":180,"content":"**Illustrative data:** median time fell from 12 to 9 minutes.\n\nNext step: repeat the measurement with a larger group."}
    ]}
  ]
}
```

## Layout and object reference

- The root has `version: 1`, a string `title`, and a nonempty `slides` array. Each slide has an `id`, `title`, and `elements` array. A slide may have no elements. Every slide and element ID, including template element IDs, must be unique across the deck. Use stable IDs made of letters, digits, `_`, or `-`.
- Every element needs `id`, `type`, and finite numeric `x`, `y`, `w`, `h`; width and height must be positive. Position is the **top-left** in logical units. Width is always **960**, not the output pixel width. Height is `960 × pixelHeight / pixelWidth`: 540 at default Full HD, 1280 at 3:4 portrait. Later elements cover earlier ones.

| `type` | What to write |
| --- | --- |
| `text` | Plain string `content`; optional numeric `size` and text `color`. |
| `markdown` | Markdown string in `content`; give the rendered block enough height. |
| `latex` | A math expression in `content`, without delimiters. Escape backslashes in JSON: `"content":"\\frac{a}{b}"`. |
| `rectangle`, `ellipse`, `arrow` | Optional fill `color`, `borderWidth` (0–64, default 0), `borderColor`, `borderStyle` (`solid`, `dashed`, `dotted`). Rectangles also accept `cornerRadius` (0–8192 logical units, default 0); the rendered radius is limited to half the shorter side of the border path. Add a separate text object for a label. |
| `line` | Stroke `color`, `strokeWidth` (1–64, default 3), `lineStyle` (`solid`, `dashed`, `dotted`), `direction` (`horizontal`, `vertical`, `up`, `down`), and `heads` (`none`, `start`, `end`, `both`). Diagonals span the bounding box; their start is on the left. |
| `web` | Slide-only sandboxed iframe. Use `url` for an absolute HTTP(S) address without credentials; prefer an embed URL. |
| `image`, `video` | Deck-relative `src`, e.g. `assets/ridge.svg` or `assets/transect.webm`. Copy the actual media into the deck. |
| `leftBrace`, `rightBrace` | Resize using `w`, `h`; optional `rotation` in clockwise degrees about the center. `color` sets the brace fill. |
| `emoji` | Set `symbol` to a Unicode emoji, e.g. `"🚀"`. The icon fits inside `w` × `h` without stretching. |
| `python` | `src` such as `code/summary.py`; `presentation` is `"output"` (default), `"live"`, or `"code"` (highlighted source only, no execution or output). |
| `slideCounter`, `currentDate` | **Template only.** Optional `size` and `color`; omit `content`. Values are computed when displayed. |

All object types accept `opacity` (0–1, default 1), `shadow` (boolean, default false), `shadowColor`, `shadowX` and `shadowY` (−128 to 128), and `shadowBlur` (0–64). Colors from the picker use `#rrggbb`. Markdown and LaTeX use `color` for text. Set `backdrop` on image, video, or Python objects for a colored background; omit it for transparency.

`template` is optional and paints behind every slide. Put repeated logos, rules, and footers in `template.elements` rather than copying them per slide. It accepts all static object types, not `python`, `video`, or `web`. Set `backgroundColor` to `#rrggbb`, `backgroundImage` to an `assets/` path, and `backgroundFit` to `cover` or `contain`. Set `resolution` with integer `width` and `height` (160–8192 each); the default is 1920 × 1080. Changing aspect ratio does not reflow content. To transfer a template with its images, use **Edit template → Export / Import**; a `.sttemplate.json` package is not a deck.

## Modify and manage

For `text`, `slideCounter`, and `currentDate`, optional `fontFamily` is `Liberation Sans`, `Liberation Serif`, or `Liberation Mono`. Omit it for the original system font. Use `size` for the font size in logical units.

For a free-angle line, set `endpoints` to `[[startX,startY],[endX,endY]]` as fractions (0–1) of its own bounding box. These take precedence over `direction`; omit them to use a preset. Leave space around the stroke and arrowheads inside the box. Stacking order is the order of `elements` from back to front within each layer, not a separate z-index.

- **Revise:** locate the slide and object by ID, not by a possibly duplicated title. Change its `content`, geometry, style, or `src`. Retain other fields. Prefer a takeaway title and one readable visual or evidence block per slide.
- **Insert or move:** insert a slide in `slides` at the desired position, or move the existing slide object. No renumbering is required. Move an element within `elements` only to change its stacking order.
- **Clone:** copy the slide, assign a fresh slide ID and fresh IDs to every copied element. Share media paths. For independent Python edits, copy each distinct script to a fresh `code/` path and update its cloned references; referencing the original intentionally shares source edits.
- **Delete:** remove only the requested object or slide; keep at least one slide. Check all remaining references before removing any media or script.
- **Interactive data:** put executable source in `code/`, not in a JSON `content` field. Cells run on demand in invocation order, in one shared namespace with the deck root as working directory. Print text or leave a Plotly figure or an object implementing `_repr_html_()` as the final expression. Declare needed packages in the deck’s `pyproject.toml`. A live cell that depends on a setup cell should name that prerequisite on the slide.
- **Present Python:** run trusted `output` cells in the editor before presenting; only their session output is shown. `live` shows editable source during presentation and runs on **▶** or **Shift+Enter**, not slide entry. Running a draft does not save it, and cell output is not stored in `deck.json`.

## Validate and hand off

1. Run `python3 -m slidethreads check "$DECK"`. Fix duplicate IDs, missing fields, invalid geometry, or out-of-deck paths before handing off.
2. Verify each `src` and template `backgroundImage` exists, including capitalization. Preview changed slides at the target aspect ratio, checking clipping, text contrast, and stacking. If you did not render or execute something, say so.
3. Review the changed files. For an existing browser session, coordinate **Save** before external edits and **Reload files** afterward. Report required dependencies and cell run order.

**GitHub, only when requested:** `python3 -m slidethreads serve ./my-talk --github OWNER/REPO` fetches the default branch and requires `deck.json` at its root. Use a new directory or a matching linked deck without local modifications. Omit `--github` to open locally without fetching. To publish, use **Save → Sync to GitHub**, review the destination and file list, and confirm. Publishing is one-way, not a pull or merge. It includes the layout, environment metadata, nonhidden assets, and `.py` sources, not arbitrary top-level files. Never bypass a conflict by deleting sync state or force-pushing.

For real layouts and cross-slide Python, inspect [the Field notes deck](examples/field-notes/deck.json) and its sibling `code/` directory. For an ambiguous format detail, check [the validator](slidethreads/deck.py) and [the renderer](slidethreads/editor.js).