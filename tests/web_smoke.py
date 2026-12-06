"""Exercise a real cross-origin web box using a loopback-only fixture."""
import json
import os
import subprocess
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from template_smoke import REPO, serve


def check(page, root, address):
    page.get_by_role('button',name='Add web content').click()
    field=page.get_by_label('Web URL',exact=True);apply=page.get_by_role('button',name='Apply URL')
    field.fill('data:text/plain,no');apply.click();expect(page.locator('#webDialog')).to_be_visible()
    field.fill(address);apply.click();box=page.locator('#layout .selected');expect(box.locator('iframe')).to_have_attribute('sandbox','allow-scripts')
    page.get_by_role('button',name='Edit web URL').click();field.fill(address+'?edited');apply.click()
    page.click('#save');expect(page.locator('#status')).to_have_text('Saved')
    obj=json.loads((root/'deck.json').read_text())['slides'][0]['elements'][-1];assert obj['type']=='web' and obj['url']==address+'?edited'
    page.click('#reload');expect(page.locator('#status')).to_have_text('Loaded from disk');page.click('#present')
    def interact(p):
        button=p.frame_locator('.web-box iframe').get_by_role('button');button.click();expect(button).to_have_text('Clicked')
    interact(page)
    pdf=page.evaluate("async()=>new DOMParser().parseFromString(await exportDocument(true),'text/html').querySelector('.web-box').innerHTML")
    assert address+'?edited' in pdf and '<iframe' not in pdf
    file=root.parent/'site.html';file.write_text(page.evaluate('exportDocument(false)'));page.goto(file.as_uri());interact(page)


if __name__=='__main__':
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        root=Path(tmp)/'deck';subprocess.run([sys.executable,'-m','slidethreads','init',str(root)],cwd=REPO,check=True)
        site=Path(tmp)/'remote';site.mkdir();(site/'widget.html').write_text('<button onclick="this.textContent=\'Clicked\'">Try widget</button>')
        with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=site)) as remote,serve(root) as url:
            Thread(target=remote.serve_forever,daemon=True).start()
            try:
                browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path);page=browser.new_page();page.goto(url)
                check(page,root,f'http://127.0.0.1:{remote.server_port}/widget.html');browser.close()
            finally:remote.shutdown()
        print('Web object smoke test passed')