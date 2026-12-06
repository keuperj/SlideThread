"""Exercise presentation tools and sidecar persistence across server restarts."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from template_smoke import REPO, serve


def start(page, url):
    page.goto(url);expect(page.locator('#status')).to_have_text('Loaded from disk')
    page.click('#present');expect(page.locator('#toolPen')).to_be_enabled();expect(page.locator('#inkStatus')).to_have_text('')
    expect(page.locator('#controls')).to_be_hidden()
    expect(page.locator('#controls img')).to_be_hidden()
    page.keyboard.press('ArrowRight');expect(page.locator('#position')).to_contain_text('Slide 2')
    page.keyboard.press('ArrowLeft');expect(page.locator('#controls')).to_be_hidden()
    reveal(page)


def reveal(page):
    stage=page.locator('#stage').bounding_box()
    page.mouse.move(stage['x']+8,stage['y']+stage['height']-1)
    expect(page.locator('#controls')).to_be_visible()
    logo=page.locator('#controls img');expect(logo).to_be_visible();expect(logo).to_have_js_property('naturalWidth',1254)


def draw(page):
    r=page.locator('#inkLayer').bounding_box();x=r['x']+r['width']*.3;y=r['y']+r['height']*.3
    page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+50,y+30,steps=6);page.mouse.up()
    expect(page.locator('#controls')).to_be_hidden();reveal(page)


if __name__=='__main__':
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        root=Path(tmp)/'deck';subprocess.run([sys.executable,'-m','slidethreads','init',str(root)],cwd=REPO,check=True)
        layout=root/'deck.json';data=json.loads(layout.read_bytes());data['slides'].append({'id':'second','title':'Second','elements':[]});layout.write_text(json.dumps(data));original=layout.read_bytes()
        file=root/'annotations.json';browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path);page=browser.new_page()
        with serve(root) as url:
            start(page,url);paths=page.locator('#inkLayer path');page.click('#toolLaser');draw(page);expect(paths).to_have_count(0);assert not file.exists()
            assert 'data:image/svg+xml' in page.locator('#inkLayer').evaluate('el=>getComputedStyle(el).cursor')
            page.click('#toolPen');page.locator('#inkColor').fill('#106399');page.select_option('#inkWidth','9');draw(page)
            expect(paths).to_have_attribute('stroke','#106399');expect(paths).to_have_attribute('stroke-width','9')
            page.click('#next');expect(paths).to_have_count(0);page.locator('#inkColor').fill('#990000');draw(page);expect(paths).to_have_count(1)
            page.click('#prev');expect(paths).to_have_attribute('stroke','#106399');page.click('#toolPointer');expect(page.locator('#inkLayer')).to_have_css('pointer-events','none')
            expect(page.locator('#inkStatus')).to_have_text('');assert len(json.loads(file.read_bytes())['slides'])==2
            page.click('#exit');expect(page.locator('#inkLayer')).to_be_hidden();expect(page.locator('#initSplash')).to_be_hidden();assert layout.read_bytes()==original
        with serve(root) as url:
            start(page,url);expect(paths).to_have_attribute('stroke','#106399');page.click('#next');expect(paths).to_have_attribute('stroke','#990000')
            page.click('#inkClear');expect(paths).to_have_count(0);expect(page.locator('#inkStatus')).to_have_text('');assert not file.exists()
            page.click('#prev');expect(paths).to_have_count(0);assert layout.read_bytes()==original
        browser.close();print('Presentation annotation smoke test passed')