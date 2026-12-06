# SlideThreads Demo

A hands-on introduction built around a reading-group poll. From the repository root:

```sh
python3 -m slidethreads check examples/slidethreads-demo
python3 -m slidethreads serve examples/slidethreads-demo
```

Open the printed address. The bar chart on slide 5 is made of editable shapes and text, not an image. Slide 7 includes rendered Markdown and LaTeX. Slide 9 is a code-only listing; on slide 10, run the live cell with **Shift+Enter** or **▶**. Change `fiction` from 8 to 10 to compare 50% and 56%. The helper is initialized automatically; no other cell needs to run first. To include a result in an export, run the cell before exporting.

The five interface screenshots were captured from the local editor. Both supplied logo variants are copied into `assets/`, so the deck can be moved as a folder. No network embeds or third-party Python packages are needed. Use a copy for practice if you want to keep the original unchanged.