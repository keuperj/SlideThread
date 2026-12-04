"""Run from the repo root with Playwright, Chromium, uv and pandoc installed."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright


def check(page, root):
    code = page.locator('.code-pane textarea')
    file = root / 'code/prepare.py'
    original = file.read_text()
    code.fill('n = 31\nprint(n)')
    code.press('Shift+Enter')
    expect(page.locator('.output pre')).to_have_text('31')
    expect(code).to_be_focused()
    code.fill('print(n+2)')
    page.locator('.play').click()
    expect(page.locator('.output pre')).to_have_text('33')
    assert file.read_text() == original

    for ident, value in [('headline', 'New title'), ('intro', '**Inline** preview'), ('stripe', '#778899')]:
        obj = page.locator(f'[data-id={ident}]')
        obj.dblclick()
        edit = obj.locator('.inline-edit')
        edit.fill(value)
        edit.press('Shift+Enter')
        expect(edit).to_have_count(0)
    expect(page.frame_locator('[data-id=intro] iframe').locator('strong')).to_have_text('Inline')
    box = page.locator('[data-id=headline]')
    box.click()
    for name in ['move', 'resize']:
        h = box.locator('.'+name).bounding_box()
        x, y = h['x'] + 4, h['y'] + 4
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x+24, y+12, steps=4)
        page.mouse.up()
    page.click('#save')
    expect(page.locator('#status')).to_have_text('Saved')
    assert file.read_text() == 'print(n+2)'
    heading = json.loads((root/'deck.json').read_text())['slides'][0]['elements'][2]
    assert heading['x'] > 60 and heading['w'] > 850
    page.locator('#slides button').nth(1).click()
    formula = page.locator('[data-id=formula]')
    formula.dblclick()
    formula.locator('.inline-edit').fill('x^2')
    formula.locator('.inline-edit').press('Shift+Enter')
    expect(page.frame_locator('[data-id=formula] iframe').locator('msup')).to_be_visible()
    code.fill('print(n+3)')
    code.press('Shift+Enter')
    expect(page.locator('.output pre')).to_have_text('34')
    page.click('#present')
    assert not page.locator('.code-pane,.handle').count()
    expect(page.locator('.output pre')).to_have_text('34')
    page.keyboard.press('Escape')
    code.click()
    page.get_by_label('During presentation').select_option('live')
    page.click('#save')
    expect(page.locator('#status')).to_have_text('Saved')
    assert json.loads((root/'deck.json').read_text())['slides'][1]['elements'][-1]['presentation'] == 'live'
    runs = []
    page.on('request', lambda req: runs.append(req) if req.url.endswith('/api/run') else None)
    page.click('#present')
    expect(code).to_have_value('print(n+3)')
    expect(code).to_be_editable()
    code.fill('print(n+9)')
    code.press('End')
    code.press('ArrowLeft')
    assert code.evaluate('el => el.selectionStart') == len('print(n+9')
    code.press('ArrowRight')
    code.press('Shift+Enter')
    draft = 'print(n+9)\n'
    expect(code).to_have_value(draft)
    expect(page.locator('.output')).to_be_hidden()
    page.locator('.play').click()
    expect(page.locator('.output pre')).to_have_text('40')
    page.keyboard.press('ArrowLeft')
    expect(page.locator('.output pre')).to_have_text('33')
    page.keyboard.press('ArrowRight')
    expect(code).to_have_value(draft)
    expect(page.locator('.output pre')).to_have_text('40')
    page.keyboard.press('Escape')
    page.click('#present')
    expect(page.locator('.output')).to_be_hidden()
    assert len(runs) == 1
    code.press('Escape')
    expect(code).to_have_value(draft)
    source = root / 'code/figure.py'
    assert source.read_text() == 'print(n+3)'
    page.click('#save')
    expect(page.locator('#status')).to_have_text('Saved')
    assert source.read_text() == draft
    page.locator('#slides button').first.click()
    expect(code).to_have_value('print(n+2)')
    file.write_text('# agent')
    code.fill('# draft')
    page.click('#save')
    expect(page.locator('#status')).to_contain_text('changed on disk')
    assert file.read_text() == '# agent'


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        root = Path(tmp)/'deck'
        shutil.copytree('examples/field-notes', root, ignore=shutil.ignore_patterns('.venv', '__pycache__'))
        server = subprocess.Popen([sys.executable, '-m', 'slidethreads', 'serve', str(root), '--port', '0'], stdout=subprocess.PIPE, text=True)
        try:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
            page = browser.new_page(viewport={'width':1400, 'height':900})
            page.set_default_timeout(5000)
            page.goto(server.stdout.readline().strip().split()[-1])
            check(page, root)
            browser.close()
            print('Inline editing smoke test passed')
        finally:
            server.terminate()
            server.wait()