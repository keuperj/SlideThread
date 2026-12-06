# Project website

From the repository root, run `python3 site/build.py`, then `python3 -m http.server 8000 --bind 127.0.0.1 --directory _site`. Open `http://127.0.0.1:8000/`. Building uses only the Python standard library and does not execute deck code. The screenshots and logos come directly from the demo deck; its editable download is assembled from the referenced files.

To publish, select **Settings → Pages → Build and deployment → Source: GitHub Actions** in the repository. Push the site changes to `main` or run **Publish project website** from the Actions tab. Only `_site` is deployed. The default project URL is `https://keuperj.github.io/SlideThread/`.