"""Exercise both banner exports in Chromium and inspect the resulting PDF and offline site."""
import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from template_smoke import REPO, serve


def check(browser, tmp):
    root=tmp/'deck'; shutil.copytree(REPO/'examples/field-notes', root,
        ignore=shutil.ignore_patterns('.venv','__pycache__','.slidethreads-github.json'))
    path=root/'deck.json'; doc=json.loads(path.read_text());doc['template']['resolution']={'width':768,'height':1024}
    doc['template']['backgroundImage']='assets/field-paper.svg'
    doc['template']['elements']=[{'type':'slideCounter','id':'page-num','x':10,'y':800,'w':300,'h':80}]
    path.write_text(json.dumps(doc));(root/'code/prepare.py').write_text('''class Widget:
    def _repr_html_(self):
        return '<button onclick="this.textContent=42">Try figure</button>'
Widget()''')
    ctx=browser.new_context();page=ctx.new_page();page.set_default_timeout(10000);html=tmp/'export.html'
    with serve(root) as url:
        page.goto(url);expect(page.locator('#status')).to_have_text('Loaded from disk')
        page.click('.play');expect(page.locator('.output iframe')).to_be_visible()
        page.fill('#title','Unsaved export');runs=[]
        page.on('request',lambda r:runs.append(r.url) if r.url.endswith(('/api/run','/api/initialize','/api/save')) else None)
        page.click('#exportSlides')
        with page.expect_download() as downloaded:page.click('#htmlExport')
        downloaded.value.save_as(html);expect(page.locator('#slidesExport')).to_be_hidden()
        page.click('#exportSlides')
        with page.expect_popup() as opened:page.click('#pdfExport')
        preview=opened.value;expect(preview.locator('section.sheet')).to_have_count(len(doc['slides']))
        expect(page.locator('#slidesExport')).to_be_hidden(timeout=20000)
        assert preview.locator('video').count()==0
        pdf=tmp/'deck.pdf';preview.pdf(path=pdf,prefer_css_page_size=True,print_background=True)
        info=subprocess.check_output(['pdfinfo',pdf],text=True)
        assert f"{len(doc['slides'])}" == next(l.split(':')[1].strip() for l in info.splitlines() if l.startswith('Pages:'))
        assert '576 x 768 pts' in info,info
        text=subprocess.check_output(['pdftotext','-layout',pdf,'-'],text=True).split('\f')
        for i in range(len(doc['slides'])):assert f"{i+1}/{len(doc['slides'])}" in ''.join(text[i].split()),text[i]
        assert not runs and json.loads(path.read_text())['title']!='Unsaved export'
    ctx.close()
    offline=browser.new_context(offline=True);site=offline.new_page();requests=[]
    site.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http:','https:')) else None)
    site.goto(html.as_uri());expect(site).to_have_title('Unsaved export')
    widget=site.frame_locator('.current .cell iframe').get_by_role('button',name='Try figure');widget.focus();site.keyboard.press('Enter')
    expect(site.frame_locator('.current .cell iframe').get_by_role('button',name='42')).to_be_visible()
    site.click('#next');expect(site.locator('#position')).to_have_text(f"2 / {len(doc['slides'])}")
    expect(site.frame_locator('.current iframe').first.locator('math')).to_be_visible()
    site.keyboard.press('ArrowDown');site.click('#next');video=site.locator('.current video');expect(video).to_be_visible()
    video.evaluate('v=>v.play()');site.wait_for_function("document.querySelector('.current video').currentTime>0.1")
    assert site.locator('.current img').first.evaluate('im=>im.naturalWidth')>0
    assert not requests,requests
    offline.close()


if __name__=='__main__':
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
        check(browser,Path(tmp));browser.close();print('PDF and offline HTML exports passed')