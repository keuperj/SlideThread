"""Offline browser check for the GitHub dialog; outbound requests are simulated."""
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from template_smoke import REPO, serve


def check(page, url):
    info={'ready':True,'repo':'','account':'tester','repos':[{'nameWithOwner':'tester/existing','isPrivate':True}], 'files':['deck.json','pyproject.toml']}
    sent=[]
    def publish(route):
        sent.append(route.request.post_data_json)
        route.fulfill(json={'changed':True,'repo':sent[-1]['repo'],'branch':'main'})
    page.route('**/api/github/status',lambda r:r.fulfill(json=info));page.route('**/api/github/sync',publish)
    page.goto(url);expect(page.locator('#status')).to_have_text('Loaded from disk')
    assert page.locator('header button').evaluate_all("bs=>bs.length===5 && bs.every(b=>b.title && b.getAttribute('aria-label') && b.querySelector('svg') && !b.textContent.trim())")
    for mode,name in [('existing','tester/existing'),('create','tester/new')]:
        page.click('#githubSync');expect(page.locator('#githubRepos option')).to_have_count(1)
        page.select_option('#githubMode',mode);page.fill('#githubRepo',name);page.click('#githubPublish')
        expect(page.locator('#status')).to_contain_text(name)
        assert sent[-1]['create']==(mode=='create') and sent[-1]['repo']==name
    info['repo']='tester/new';page.click('#githubSync');expect(page.locator('#githubRepo')).to_have_value('tester/new')
    expect(page.locator('#githubRepo')).to_be_disabled();page.click('#githubClose')
    page.fill('#title','Unsaved title');page.click('#githubSync');expect(page.locator('#githubMessage')).to_contain_text('Save your edits');expect(page.locator('#githubPublish')).to_be_disabled()
    assert page.locator('#githubDialog input[type=password]').count()==0


if __name__=='__main__':
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        root=Path(tmp)/'deck';subprocess.run([sys.executable,'-m','slidethreads','init',str(root)],cwd=REPO,check=True)
        with serve(root) as url:
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or pw.chromium.executable_path)
            check(browser.new_page(),url);browser.close()
        print('Banner smoke test passed')