"""Capture the bundled, trusted demo and export its Pages viewer in Chromium."""
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from refresh_site_assets import DEMO, OUT, ROOT, build

sys.path.insert(0, str(ROOT / 'tests'))
from template_smoke import serve


def capture(page, deck):
    assets = deck / 'assets'
    with serve(deck) as url:
        page.goto(url)
        expect(page.locator('#status')).to_have_text('Loaded from disk')
        thumbs = page.locator('#slides .thumb')
        thumbs.nth(4).click()
        page.locator('#objects').select_option('tally-5')
        expect(page.locator('.editor-logo')).to_have_js_property('naturalWidth', 2172)
        page.screenshot(path=assets / 'studio.png')

        page.set_viewport_size({'width': 860, 'height': 550})
        page.locator('#properties fieldset').filter(has_text='Appearance').scroll_into_view_if_needed()
        page.mouse.move(0, 0)
        page.screenshot(path=assets / 'inspector.png')
        page.click('#exportSlides')
        page.screenshot(path=assets / 'export.png')
        page.click('#exportClose')

        page.set_viewport_size({'width': 1360, 'height': 768})
        page.click('#present')
        expect(page.locator('body.present')).to_be_visible()
        stage = page.locator('#stage').bounding_box()
        page.mouse.move(stage['x'] + 8, stage['y'] + stage['height'] - 1)
        page.click('#toolPen')
        expect(page.locator('.presenter-logo')).to_be_visible()
        expect(page.locator('.presenter-logo')).to_have_js_property('naturalWidth', 1254)
        page.locator('#controls').screenshot(path=assets / 'presenter.png')
        page.keyboard.press('Escape')
        expect(page.locator('#initSplash')).to_be_hidden()

        thumbs.nth(9).click()
        page.click('.play')
        expect(page.locator('.output pre')).to_have_text('Fiction: 50%')
        page.click('#exportSlides')
        with page.expect_download() as exported:
            page.click('#htmlExport')
        exported.value.save_as(deck.parent / 'demo.html')


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        deck = Path(tmp) / 'deck'
        shutil.copytree(DEMO, deck, ignore=shutil.ignore_patterns('.venv', '__pycache__', '.slidethreads-github.json'))
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
        capture(browser.new_page(viewport={'width': 1360, 'height': 768}), deck)
        browser.close()
        for name in ('studio.png', 'inspector.png', 'export.png', 'presenter.png'):
            shutil.copyfile(deck / 'assets' / name, DEMO / 'assets' / name)
        shutil.copyfile(deck.parent / 'demo.html', OUT / 'demo.html')
        build()