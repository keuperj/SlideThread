"""Run from the repo root with Playwright, Chromium, uv and pandoc installed."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright


def check_template(page, root):
    slides = page.locator('#slides button')
    slides.nth(3).click()
    page.click('#present')
    image = page.locator('[data-id=ridge-image] img')
    expect(image).to_have_js_property('naturalWidth', 400)
    video = page.locator('video')
    video.evaluate('v => v.play()')
    page.wait_for_function("document.querySelector('video').currentTime > 0.1")
    page.keyboard.press('Escape')
    slides.first.click()
    page.click('#editTemplate')
    page.select_option('#bgImage', 'assets/ridge.svg')
    page.select_option('#bgFit', 'contain')
    page.fill('#bgColor', '#aabbcc')
    footer = page.locator('[data-id=master-footer]')
    footer.dblclick()
    footer.locator('textarea').fill('Shared footer')
    footer.locator('textarea').press('Shift+Enter')
    page.click('#editTemplate')
    page.click('#addSlide')
    expect(footer).to_have_text('Shared footer')
    assert footer.evaluate('el => el.inert')
    page.click('#present')
    expect(page.locator('#canvas')).to_have_css('background-size', 'contain')
    assert 'ridge.svg' in page.locator('#canvas').evaluate('el => el.style.backgroundImage')
    page.keyboard.press('Escape')
    page.once('dialog', lambda d: d.accept())
    page.click('#removeSlide')
    page.click('#save')
    expect(page.locator('#status')).to_have_text('Saved')
    assert json.loads((root/'deck.json').read_text())['template']['backgroundColor'] == '#aabbcc'
    page.click('#reload')
    expect(page.locator('#status')).to_have_text('Loaded from disk')
    expect(footer).to_have_text('Shared footer')
    page.click('#editTemplate')
    page.select_option('#bgImage', '')
    expect(page.locator('#canvas')).to_have_css('background-image', 'none')
    slides.first.click()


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

    for ident, value in [('headline', 'New title'), ('intro', '**Inline** preview'), ('test-stripe', '#778899')]:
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
    heading = next(e for e in json.loads((root/'deck.json').read_text())['slides'][0]['elements'] if e['id']=='headline')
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
    expect(page.locator('body.present')).to_be_visible()
    assert not page.locator('.code-pane,.handle').count()
    expect(page.locator('.output pre')).to_have_text('34')
    for key, slide_number in [('ArrowUp', 1), ('Space', 2), ('ArrowDown', 3), ('ArrowUp', 2)]:
        page.keyboard.press(key)
        expect(page.locator('#position')).to_have_text(f'Slide {slide_number} of {page.locator("#slides button").count()}')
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
    code.press('Enter')
    code.press('Space')
    code.press('ArrowUp')
    code.press('ArrowDown')
    draft = 'print(n+9)\n '
    expect(code).to_have_value(draft)
    expect(page.locator('.output')).to_be_hidden()
    code.press('Shift+Enter')
    expect(page.locator('.output pre')).to_have_text('40')
    expect(code).to_have_value(draft)
    expect(code).to_be_focused()
    assert len(runs) == 1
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
    assert len(runs) == 2
    code.press('Escape')
    expect(code).to_have_value(draft)
    source = root / 'code/figure.py'
    assert source.read_text() == 'print(n+3)'
    page.click('#save')
    expect(page.locator('#status')).to_have_text('Saved')
    assert source.read_text() == draft
    code.click();page.get_by_label('During presentation').select_option('code')
    listing='def example(n=42):\n    # literal markup\n    return "<img src=x>"\n'
    code.fill(listing);code.press('Shift+Enter');expect(code).to_have_value(listing)
    expect(page.locator('.code-highlight [data-token=keyword]')).to_have_count(2)
    expect(page.locator('.code-highlight img,.play,.output')).to_have_count(0)
    expect(page.get_by_role('button',name='Run Python',exact=True)).to_have_count(0)
    page.click('#save');expect(page.locator('#status')).to_have_text('Saved');assert source.read_text()==listing
    page.click('#reload');expect(code).to_have_value(listing);page.click('#present')
    pre=page.locator('.code-listing');expect(pre).to_be_visible();assert pre.text_content()==listing
    expect(pre.locator('[data-token=number]')).to_have_text('42');expect(page.locator('.play,.code-pane textarea,.output')).to_have_count(0)
    page.keyboard.press('Shift+Enter');page.keyboard.press('Escape');expect(code).to_have_value(listing)
    for pdf in (False,True):
        assert page.evaluate('''async ([pdf,src])=>{const d=new DOMParser().parseFromString(await exportDocument(pdf),'text/html'),p=[...d.querySelectorAll('.cell .source')].find(p=>p.textContent===src);return !!p?.querySelector('[data-token=string]') && p.parentNode.childElementCount===1 && !p.querySelector('img');}''',[pdf,listing])
    assert len(runs)==2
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
        shutil.copytree('examples/field-notes', root, ignore=shutil.ignore_patterns('.venv', '__pycache__', '.slidethreads-github.json'))
        layout = root/'deck.json'
        fixture = json.loads(layout.read_text())
        fixture['slides'][0]['elements'].append({'id':'test-stripe','type':'rectangle','x':0,'y':0,'w':18,'h':540})
        fixture['template'] = {'elements':[{'id':'master-footer','type':'text','content':'Footer',
                                            'x':60,'y':490,'w':500,'h':40,'size':20}]}
        layout.write_text(json.dumps(fixture))
        server = subprocess.Popen([sys.executable, '-m', 'slidethreads', 'serve', str(root), '--port', '0'], stdout=subprocess.PIPE, text=True)
        try:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
            page = browser.new_page(viewport={'width':1400, 'height':900})
            page.set_default_timeout(5000)
            page.goto(server.stdout.readline().strip().split()[-1])
            check_template(page, root)
            check(page, root)
            browser.close()
            print('Inline editing smoke test passed')
        finally:
            server.terminate()
            server.wait()