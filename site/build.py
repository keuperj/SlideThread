"""Stage the static Pages artifact; never publish a working deck or its environment."""
import json
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
DEMO = ROOT / 'examples' / 'slidethreads-demo'
OUT = ROOT / '_site'


def build():
    (OUT / 'assets').mkdir(parents=True, exist_ok=True)
    for name in ('index.html', 'style.css'):
        shutil.copyfile(SITE / name, OUT / name)
    for name in ('SlideThreads_wide.png', 'SlideThreads.png', 'studio.png', 'inspector.png', 'presenter.png', 'export.png'):
        shutil.copyfile(DEMO / 'assets' / name, OUT / 'assets' / name)

    # Package the demo's referenced media and cells, not every file in its folder.
    deck = json.loads((DEMO / 'deck.json').read_text())
    names = {'deck.json', 'README.md', 'pyproject.toml', 'code/init.py'}
    for layer in [deck['template'], *deck['slides']]:
        if layer.get('backgroundImage'):
            names.add(layer['backgroundImage'])
        names.update(e['src'] for e in layer['elements'] if 'src' in e)
    with ZipFile(OUT / 'slidethreads-demo.zip', 'w', compression=ZIP_DEFLATED) as archive:
        for name in sorted(names):
            path = (DEMO / name).resolve()
            path.relative_to(DEMO)
            archive.write(path, 'slidethreads-demo/' + name)


if __name__ == '__main__':
    build()