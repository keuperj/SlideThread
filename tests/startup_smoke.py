"""Exercise real uv/worker initialization in a disposable deck, including retry."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from template_smoke import REPO, serve


def check(page, root):
    hook=root/'code/init.py';assert hook.is_file()
    setup='import time\ntime.sleep(0.35)\nstarts=globals().get("starts",0)+1\ndef helper(): return starts\nprint("PRIVATE SETUP OUTPUT")\n'
    hook.write_text(setup)
    (root/'code/cell.py').write_text('print(helper())')
    path=root/'deck.json';doc=json.loads(path.read_text());doc['slides'][0]['elements']=[{
        'id':'cell','type':'python','src':'code/cell.py','presentation':'live','x':40,'y':40,'w':600,'h':300}]
    doc['slides'].append({'id':'next','title':'Next','elements':[]});path.write_text(json.dumps(doc))
    (root/'.slidethreads-github.json').write_text('{"repo":"test/sample"}')
    with serve(root) as url:
        page.goto(url);expect(page.locator('#initRetry')).to_have_text('Trust and initialize')
        assert not (root/'.venv').exists()
        page.click('#initRetry');expect(page.locator('#initProgress')).to_be_visible()
        expect(page.locator('#status')).to_have_text('Loaded from disk')
        brand=page.get_by_role('img',name='SlideThreads Studio',exact=True)
        expect(brand).to_be_visible();expect(brand).to_have_js_property('naturalWidth',2172)
        assert page.request.get(url+'/api/code-files').json()==['code/cell.py']
        page.click('.play');expect(page.locator('.output pre')).to_have_text('1')
        page.click('#rerunInit');expect(page.locator('#initSplash')).to_be_hidden()
        page.click('.play');expect(page.locator('.output pre')).to_have_text('2')
        hook.write_text('raise RuntimeError("bad helper")')
        page.click('#present');expect(page.locator('#initError')).to_contain_text('bad helper');assert not page.locator('body.present').count()
        splash_logo=page.locator('#initSplash img');expect(splash_logo).to_be_visible();expect(splash_logo).to_have_js_property('naturalWidth',2172)
        hook.write_text(setup);page.click('#initRetry');expect(page.locator('#initProgress')).to_be_visible()
        expect(page.locator('body.present')).to_be_visible();page.click('.play');expect(page.locator('.output pre')).to_have_text('3')
        page.keyboard.press('ArrowRight');page.keyboard.press('ArrowLeft');page.click('.play');expect(page.locator('.output pre')).to_have_text('3')
        assert 'PRIVATE SETUP OUTPUT' not in page.locator('#layout').inner_text()
        page.keyboard.press('Escape');expect(page.locator('#initSplash')).to_be_hidden()
        page.click('.play');expect(page.locator('.output pre')).to_have_text('4')
    hook.unlink()
    with serve(root):assert hook.is_file()


if __name__=='__main__':
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        root=Path(tmp)/'deck';subprocess.run([sys.executable,'-m','slidethreads','init',str(root)],cwd=REPO,check=True)
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
        check(browser.new_page(),root);browser.close();print('Startup lifecycle smoke test passed')