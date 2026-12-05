"""Exercise the browser file picker/download flow across two independent decks."""
import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

REPO = Path(__file__).resolve().parents[1]


@contextmanager
def serve(root):
    server = subprocess.Popen([sys.executable, '-m', 'slidethreads', 'serve', str(root), '--port', '0'],
                              cwd=REPO, stdout=subprocess.PIPE, text=True)
    try:
        yield server.stdout.readline().strip().split()[-1]
    finally:
        server.terminate()
        server.wait()


def check(page, tmp):
    source, target = tmp/'source', tmp/'target'
    shutil.copytree(REPO/'examples/field-notes', source, ignore=shutil.ignore_patterns('.venv', '__pycache__', '.slidethreads-github.json'))
    subprocess.run([sys.executable, '-m', 'slidethreads', 'init', str(target)], cwd=REPO, check=True)
    doc = json.loads((source/'deck.json').read_text())
    doc['template'] = {'backgroundImage':'assets/field-paper.svg','elements':[]}
    doc['template']['elements'].append({'id':'logo', 'type':'image', 'x':10,'y':10,'w':60,'h':40,'src':'assets/ridge.svg'})
    (source/'deck.json').write_text(json.dumps(doc))
    package = tmp/'portable.sttemplate.json'
    with serve(source) as url:
        page.goto(url)
        page.click('#editTemplate')
        expect(page.locator('#canvas')).to_have_css('width', '1920px')
        page.select_option('#resolution', '768x1024')
        for label in ('Slide counter', 'Current date'):
            page.get_by_role('button',name='Add '+label.lower(),exact=True).click()
        expect(page.locator('#layout').get_by_text(f"1 / {len(doc['slides'])}", exact=True)).to_be_visible()
        with page.expect_download() as downloading:
            page.click('#exportTemplate')
        downloading.value.save_as(package)
        exported = json.loads(package.read_text())
        assert len(exported['images']) == 2
        assert all('content' not in e for e in exported['template']['elements'] if e['type'] in ('slideCounter','currentDate'))
    page.once('dialog', lambda d: d.accept())
    with serve(target) as url:
        page.goto(url)
        page.click('#editTemplate')
        expect(page.locator('#resolution')).to_have_value('1920x1080')
        assert page.locator('#layout .obj').count() == 0
        assert page.locator('#presets button svg').count() == 4
        page.get_by_role('button', name='Editorial', exact=True).click()
        expect(page.locator('#bgColor')).to_have_value('#fffaf0')
        page.get_by_role('button', name='Blank', exact=True).click()
        assert page.locator('#layout .obj').count() == 0
        page.select_option('#resolution', 'custom')
        page.fill('#pixelWidth','1600'); page.fill('#pixelHeight','1000')
        page.get_by_role('button',name='Apply size').click()
        expect(page.locator('#dimensions')).to_have_text('1600 × 1000')
        page.locator('#templateFile').set_input_files(str(package))
        expect(page.locator('#resolution')).to_have_value('768x1024')
        page.click('#save'); expect(page.locator('#status')).to_have_text('Saved')
        page.reload(); page.click('#present')
        date = page.locator('[data-current-date]')
        expect(date).to_have_text(page.evaluate("new Intl.DateTimeFormat(undefined,{dateStyle:'medium'}).format(new Date())"))
        expect(page.locator('#layout').get_by_text('1 / 1', exact=True)).to_be_visible()
        page.keyboard.press('Escape')
        page.click('#addSlide')
        expect(page.locator('#layout').get_by_text('2 / 2', exact=True)).to_be_visible()
        page.click('#present'); expect(page.locator('body.present')).to_be_visible(); page.keyboard.press('ArrowLeft')
        expect(page.locator('#layout').get_by_text('1 / 2', exact=True)).to_be_visible()
        frame = page.locator('#frame').bounding_box()
        assert abs(frame['width']/frame['height'] - .75) < .001
        expect(page.locator('.template-object img')).to_have_js_property('naturalWidth', 400)
        saved = json.loads((target/'deck.json').read_text())
        assert saved['slides'][0]['elements'][0]['id'] == 'heading'
        t = saved['template']
        assert (target/t['backgroundImage']).read_bytes() == (source/'assets/field-paper.svg').read_bytes()
        logo = next(e for e in t['elements'] if e['type']=='image')
        assert (target/logo['src']).read_bytes() == (source/'assets/ridge.svg').read_bytes()


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
        page = browser.new_page(viewport={'width':1400,'height':900})
        page.set_default_timeout(5000)
        check(page, Path(tmp))
        browser.close()
        print('Template browser round-trip passed')