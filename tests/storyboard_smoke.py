"""Run from the repository root with the same environment as template_smoke.py."""
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from template_smoke import REPO, serve


def check(page, root):
    thumbs = page.locator('#slides button')
    title = page.locator('#slideTitle')
    code = page.locator('#layout .code-pane textarea')
    original = json.loads((root/'deck.json').read_text())['slides']
    expect(thumbs).to_have_count(len(original))
    expect(thumbs.first.locator('svg[role=img]')).to_be_visible()
    expect(page.get_by_role('button', name='Move slide up', exact=True)).to_be_disabled()
    code.fill('print("source draft")')
    page.get_by_role('button', name='Clone slide', exact=True).click()
    expect(code).to_have_value('print("source draft")')
    expect(title).to_have_value(original[0]['title']+' (copy)')
    code.fill('print("independent copy")')
    title.fill('Working copy')
    expect(thumbs.nth(1)).to_have_accessible_name('Slide 2: Working copy')
    page.click('#moveDown'); expect(thumbs.nth(2)).to_have_attribute('aria-current','page')
    page.click('#moveUp'); expect(thumbs.nth(1)).to_have_attribute('aria-current','page')
    page.click('#insertBefore'); title.fill('Before copy')
    thumbs.nth(2).click(); page.click('#addSlide'); title.fill('After copy')
    page.click('#save'); expect(page.locator('#status')).to_have_text('Saved')
    page.reload(); thumbs.first.click()
    expect(code).to_have_value('print("source draft")')
    doc=json.loads((root/'deck.json').read_text());slides=doc['slides']
    assert [s['title'] for s in slides[:5]]==[original[0]['title'],'Before copy','Working copy','After copy',original[1]['title']]
    clone=slides[2]; assert clone['id']!=slides[0]['id']
    for a,b in zip(slides[0]['elements'],clone['elements']):
        assert a['id']!=b['id'] and a['type']==b['type']
        if a['type']=='python':
            assert a['src']!=b['src'] and (root/b['src']).read_text()=='print("independent copy")'
    thumbs.last.click();expect(page.locator('#moveDown')).to_be_disabled()
    page.click('#editTemplate');expect(page.locator('#cloneSlide')).to_be_disabled()


if __name__=='__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        root=Path(tmp)/'deck';shutil.copytree(REPO/'examples/field-notes',root,ignore=shutil.ignore_patterns('.venv','__pycache__','.slidethreads-github.json'))
        with serve(root) as url:
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
            page=browser.new_page(viewport={'width':1400,'height':900});page.set_default_timeout(5000)
            page.goto(url);check(page,root);browser.close()
        print('Storyboard browser smoke test passed')